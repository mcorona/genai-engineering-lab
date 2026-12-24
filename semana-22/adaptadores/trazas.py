"""Week 22, activity 4: the trace exporter adapter behind `EnvioOtlp` (week 20, agente/otlp.py).

`PROVEEDOR_TRAZAS`: "aws" (default) keeps `EnvioOtlp` to X-Ray; "gcp" sends the same OTLP/JSON request, built by
week 20's pure `peticion`, to the Telemetry API (`https://telemetry.googleapis.com/v1/traces`, or the regional base
`telemetry.<region>.rep.googleapis.com`) with a Bearer token of the service account from Application Default
Credentials and, when given, `x-goog-user-project`. The caps of week 20 stay: 256 spans, 512 KiB, 3 s, one attempt,
never raises; every drop is counted by reason. Only the kept attributes of the locked shape travel: no prompt or
answer text. The transport refuses http://, redirects and malformed tokens.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from collections import Counter
from typing import Any, Callable

from agente.otlp import MAX_BYTES, MAX_SPANS, TIMEOUT_S, EnvioOtlp, SpanInvalido, peticion

from .opciones import opcion

PROVEEDOR_TRAZAS = "PROVEEDOR_TRAZAS"
PROVEEDORES = ("aws", "gcp")
POR_OMISION = "aws"
URL = "https://telemetry.googleapis.com/v1/traces"
_REGION = re.compile(r"[a-z]+-[a-z]+[0-9]+")


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        """None: a redirect is an answer, not a new destination for the token."""


def proveedor(entorno) -> str:
    return opcion(entorno, PROVEEDOR_TRAZAS, PROVEEDORES, POR_OMISION)


def url(region: str | None = None) -> str:
    """The Telemetry API endpoint: global by default, or the regional multi-region base of a valid region name."""
    if region is None:
        return URL
    if not isinstance(region, str) or not _REGION.fullmatch(region):
        raise ValueError("not a Google Cloud region name")
    return f"https://telemetry.{region}.rep.googleapis.com/v1/traces"


def cabeceras(token: str, proyecto: str | None = None) -> dict[str, str]:
    """The request's headers. A token with blanks or line breaks is refused before it reaches a header."""
    if not isinstance(token, str) or not token or any(ord(c) <= 32 or ord(c) == 127 for c in token):
        raise ValueError("invalid access token")
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    if proyecto:
        headers["x-goog-user-project"] = proyecto
    return headers


def token_de_servicio() -> str:
    """An OAuth access token from the runtime's Application Default Credentials (metadata server on Cloud Run)."""
    import google.auth
    from google.auth.transport.requests import Request
    credenciales, _ = google.auth.default()
    credenciales.refresh(Request())
    if not credenciales.token:
        raise RuntimeError("no access token")
    return credenciales.token


def post_https(direccion: str, cuerpo: bytes, cabeceras_: dict, timeout: float) -> int:
    """The real transport: HTTPS only, no redirects, default TLS verification. The URL comes from `url`, never data."""
    if not direccion.startswith("https://"):
        raise ValueError("HTTPS only")
    peticion = urllib.request.Request(direccion, data=cuerpo, headers=cabeceras_, method="POST")
    try:
        with urllib.request.build_opener(_SinRedireccion).open(peticion, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


class EnvioOtlpGcp(EnvioOtlp):
    """Week 20's sender (its `enviar`, caps and counters) with another destination: the Telemetry API and a Bearer token.
    `token` is called at send time and returns a string."""

    def __init__(self, *, direccion: str = URL, token: Callable[[], str] = token_de_servicio,
                 proyecto: str | None = None, post: Callable = post_https, max_spans: int = MAX_SPANS,
                 max_bytes: int = MAX_BYTES):
        self._url, self._token, self._proyecto, self._post = direccion, token, proyecto, post
        self._max_spans, self._max_bytes = max_spans, max_bytes
        self.enviados = 0
        self.descartes: Counter = Counter()

    def _intentar(self, spans: list[dict], recurso: dict[str, str]) -> str | None:
        if len(spans) > self._max_spans:
            return "spans"
        try:
            cuerpo = json.dumps(peticion(spans, recurso=recurso), separators=(",", ":")).encode("utf-8")
        except SpanInvalido:
            return "span_invalido"
        if len(cuerpo) > self._max_bytes:
            return "bytes"
        try:
            token = self._token()
        except Exception:  # noqa: BLE001 — observability must not fail the question
            return "sin_credenciales"
        if not token:
            return "sin_credenciales"
        try:
            estado = self._post(self._url, cuerpo, cabeceras(token, self._proyecto), TIMEOUT_S)
        except Exception as error:  # noqa: BLE001 — observability must not fail the question
            return type(error).__name__
        return None if 200 <= estado < 300 else f"http_{estado}"


def crear(proveedor: str, *, region: str | None = None, credenciales: Any = None, proyecto: str | None = None,
          token: Callable[[], str] = token_de_servicio, post: Callable = post_https):
    """The trace sender: `EnvioOtlp` to X-Ray for "aws", `EnvioOtlpGcp` to the Telemetry API for "gcp"."""
    if proveedor == "aws":
        return EnvioOtlp(region=region, credenciales=credenciales, post=post)
    if proveedor == "gcp":
        return EnvioOtlpGcp(direccion=url(region) if region else URL, token=token, proyecto=proyecto, post=post)
    raise ValueError(f"unknown trace provider: {proveedor}")
