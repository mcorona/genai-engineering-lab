"""Week 20, activity 7 (ADR 0019): the agent's spans to X-Ray, as one OTLP/JSON request signed with SigV4.

The spans come in AFTER week 17's locked shape (agente/exportador.py): only their kept attributes are sent, so this
module adds ids, parents and times, never content. The endpoint is X-Ray's OTLP endpoint for traces
(`https://xray.<region>.amazonaws.com/v1/traces`; HTTP only, JSON or protobuf; D, CloudWatch-OTLPEndpoint), which
needs Transaction Search (on in the account) and `xray:PutTraceSegments`.

Fail closed, never loud:
- a span with a bad id, time or value is refused (SpanInvalido) and nothing is sent;
- over MAX_SPANS or MAX_BYTES nothing is sent;
- one attempt, TIMEOUT_S, no retry;
- `EnvioOtlp.enviar` never raises: every drop is counted in `descartes` by reason, and the question's answer does not
  depend on it.

`peticion`, `url` and `firmar` are pure. The transport (`post`) is the only I/O, and tests replace it.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from typing import Callable

from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.httpsession import URLLib3Session

MAX_SPANS = 256                 # a question has 1 + 2 x steps spans; the endpoint allows 10,000 (D)
MAX_BYTES = 512 * 1024          # the endpoint allows 5 MB uncompressed (D)
TIMEOUT_S = 3
SERVICIO_FIRMA = "xray"         # ADR 0019: the signing name is not stated by the docs; the live run confirms it

KIND_INTERNAL, KIND_CLIENT = 1, 3       # OTLP SpanKind
STATUS_UNSET, STATUS_ERROR = 0, 2       # OTLP StatusCode
_KIND = {"invoke_agent": KIND_INTERNAL, "chat": KIND_CLIENT, "execute_tool": KIND_CLIENT}

_REGION = re.compile(r"[a-z]{2}(-[a-z]+)+-\d{1,2}")
_TRACE = re.compile(r"[0-9a-f]{32}")
_SPAN = re.compile(r"[0-9a-f]{16}")


class SpanInvalido(ValueError):
    pass


def _id(patron: re.Pattern, valor, campo: str) -> str:
    if not (isinstance(valor, str) and patron.fullmatch(valor) and set(valor) != {"0"}):
        raise SpanInvalido(f"{campo} is not a valid id")
    return valor


def _valor(v) -> dict:
    if isinstance(v, bool):
        return {"boolValue": v}
    if isinstance(v, int):
        return {"intValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    if isinstance(v, str):
        return {"stringValue": v}
    raise SpanInvalido(f"attribute value of type {type(v).__name__} is not allowed")


def _atributos(attrs: dict) -> list[dict]:
    return [{"key": str(k), "value": _valor(v)} for k, v in attrs.items()]


def _tiempos(s: dict) -> tuple[int, int]:
    inicio, fin = s.get("inicio_ns"), s.get("fin_ns")
    if not all(isinstance(t, int) and not isinstance(t, bool) and t >= 0 for t in (inicio, fin)) or fin < inicio:
        raise SpanInvalido("start and end must be non-negative integers, end not before start")
    return inicio, fin


def _span(s: dict) -> dict:
    if s.get("tipo") not in _KIND:
        raise SpanInvalido("unknown span kind")
    inicio, fin = _tiempos(s)
    salida = {"traceId": _id(_TRACE, s.get("trace"), "trace"), "spanId": _id(_SPAN, s.get("span"), "span"),
              "name": str(s["name"]), "kind": _KIND[s["tipo"]],
              "startTimeUnixNano": str(inicio), "endTimeUnixNano": str(fin),
              "attributes": _atributos(s.get("attrs") or {}),
              "status": {"code": STATUS_ERROR if (s.get("attrs") or {}).get("error.type") else STATUS_UNSET}}
    if s.get("padre") is not None:
        salida["parentSpanId"] = _id(_SPAN, s["padre"], "padre")
    return salida


def peticion(spans: list[dict], *, recurso: dict[str, str]) -> dict:
    """One ExportTraceServiceRequest (OTLP/JSON: ids in hex, 64-bit integers as strings)."""
    return {"resourceSpans": [{"resource": {"attributes": _atributos(recurso)},
                               "scopeSpans": [{"scope": {"name": "legacybridge.agente"},
                                               "spans": [_span(s) for s in spans]}]}]}


def url(region: str) -> str:
    if not isinstance(region, str) or not _REGION.fullmatch(region):
        raise ValueError("not an AWS region name")
    return f"https://xray.{region}.amazonaws.com/v1/traces"


def firmar(cuerpo: bytes, *, region: str, credenciales) -> dict[str, str]:
    """The request's headers, signed with SigV4 by botocore (no crypto of our own)."""
    req = AWSRequest(method="POST", url=url(region), data=cuerpo, headers={"Content-Type": "application/json"})
    SigV4Auth(credenciales, SERVICIO_FIRMA, region).add_auth(req)
    return dict(req.headers.items())


def post_https(direccion: str, cuerpo: bytes, cabeceras: dict, timeout: float) -> int:
    """The real transport: botocore's own HTTP session (the Lambda runtime's), HTTPS only, the default TLS
    verification. The URL comes from `url`, never from data."""
    if not direccion.startswith("https://"):
        raise ValueError("HTTPS only")
    req = AWSRequest(method="POST", url=direccion, data=cuerpo, headers=cabeceras).prepare()
    return URLLib3Session(timeout=timeout).send(req).status_code


class EnvioOtlp:
    """Sends one question's spans once. `credenciales` is called at send time (the Lambda's role, refreshed by botocore)."""

    def __init__(self, *, region: str, credenciales: Callable[[], object], post: Callable = post_https,
                 max_spans: int = MAX_SPANS, max_bytes: int = MAX_BYTES):
        self._url = url(region)
        self._region, self._credenciales, self._post = region, credenciales, post
        self._max_spans, self._max_bytes = max_spans, max_bytes
        self.enviados = 0
        self.descartes: Counter = Counter()

    def enviar(self, spans: list[dict], *, recurso: dict[str, str]) -> bool:
        if not spans:
            return True
        motivo = self._intentar(spans, recurso)
        if motivo is None:
            self.enviados += len(spans)
            return True
        self.descartes[motivo] += 1
        return False

    def _intentar(self, spans, recurso) -> str | None:
        if len(spans) > self._max_spans:
            return "spans"
        try:
            cuerpo = json.dumps(peticion(spans, recurso=recurso), separators=(",", ":")).encode("utf-8")
        except SpanInvalido:
            return "span_invalido"
        if len(cuerpo) > self._max_bytes:
            return "bytes"
        credenciales = self._credenciales()
        if credenciales is None:
            return "sin_credenciales"
        try:
            estado = self._post(self._url, cuerpo, firmar(cuerpo, region=self._region, credenciales=credenciales),
                                TIMEOUT_S)
        except Exception as error:  # noqa: BLE001 — observability must not fail the question
            return type(error).__name__
        return None if 200 <= estado < 300 else f"http_{estado}"
