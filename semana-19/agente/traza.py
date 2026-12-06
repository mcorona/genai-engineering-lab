"""Week 20, activity 7 (ADR 0019): the question's trace context, the one place that reads and writes it.

The questions Lambda starts the trace (the HTTP API cannot: it has no X-Ray tracing). Its X-Ray header
(`_X_AMZN_TRACE_ID`) is parsed here, travels to the agent inside the asynchronous event as `traza`, and is checked
again where it enters. Anything malformed is dropped (None), never repaired: the caller starts a new trace instead.
A valid context cannot be built with a bad value, so a header written from it cannot carry anything but hex digits.

Pure: no AWS, no environment. Ids come from `secrets`.
"""
from __future__ import annotations

import re
import secrets
import time
from dataclasses import dataclass

_ROOT = re.compile(r"[0-9a-f]{32}")
_SPAN = re.compile(r"[0-9a-f]{16}")
_ROOT_XRAY = re.compile(r"1-([0-9a-f]{8})-([0-9a-f]{24})")
_MAX_CABECERA = 256          # a real header is under 100 characters; anything longer is not one
_CLAVES_EVENTO = {"root", "padre", "muestreada"}


def _hex_valido(patron: re.Pattern, valor) -> bool:
    return isinstance(valor, str) and bool(patron.fullmatch(valor)) and set(valor) != {"0"}


@dataclass(frozen=True)
class ContextoTraza:
    """root: the trace id (32 hex). padre: the caller's span id (16 hex) or None. muestreada: X-Ray sampled it."""
    root: str
    padre: str | None
    muestreada: bool

    def __post_init__(self):
        if not _hex_valido(_ROOT, self.root):
            raise ValueError("root must be 32 lower-case hex digits, not all zero")
        if self.padre is not None and not _hex_valido(_SPAN, self.padre):
            raise ValueError("padre must be 16 lower-case hex digits, not all zero")
        if not isinstance(self.muestreada, bool):
            raise ValueError("muestreada must be a boolean")


def desde_cabecera_xray(valor) -> ContextoTraza | None:
    """`Root=1-<8 hex>-<24 hex>;Parent=<16 hex>;Sampled=<0|1|?>`, in any order, other keys ignored. None if malformed."""
    if not isinstance(valor, str) or len(valor) > _MAX_CABECERA:
        return None
    campos: dict[str, str] = {}
    for parte in valor.split(";"):
        clave, signo, dato = parte.partition("=")
        if not signo or clave in campos:
            return None
        campos[clave] = dato
    raiz = _ROOT_XRAY.fullmatch(campos.get("Root", ""))
    if raiz is None:
        return None
    try:
        return ContextoTraza(root=raiz.group(1) + raiz.group(2), padre=campos.get("Parent"),
                             muestreada=campos.get("Sampled") == "1")
    except ValueError:
        return None


def a_evento(ctx: ContextoTraza) -> dict:
    return {"root": ctx.root, "padre": ctx.padre, "muestreada": ctx.muestreada}


def desde_evento(evento) -> ContextoTraza | None:
    """The `traza` of the asynchronous event, checked where it enters. None if it is not exactly the three fields."""
    if not isinstance(evento, dict) or set(evento) != _CLAVES_EVENTO:
        return None
    try:
        return ContextoTraza(root=evento["root"], padre=evento["padre"], muestreada=evento["muestreada"])
    except ValueError:
        return None


def id_span() -> str:
    while True:
        valor = secrets.token_hex(8)
        if set(valor) != {"0"}:
            return valor


def nueva(ahora_s: float | None = None) -> ContextoTraza:
    """A trace of its own, for a question that arrived without a valid one, in X-Ray's documented form: the epoch
    seconds in 8 hex digits, then 24 random hex digits (D, xray-api-sendingdata, "Generating trace IDs")."""
    segundos = int(time.time() if ahora_s is None else ahora_s)
    return ContextoTraza(root=f"{segundos:08x}"[-8:] + secrets.token_hex(12), padre=None, muestreada=True)


def _span_valido(span: str) -> str:
    if not _hex_valido(_SPAN, span):
        raise ValueError("span id must be 16 lower-case hex digits, not all zero")
    return span


def cabecera_xray(ctx: ContextoTraza, span: str) -> str:
    """The X-Amzn-Trace-Id a downstream call carries: the question's root, `span` as its parent."""
    return f"Root=1-{ctx.root[:8]}-{ctx.root[8:]};Parent={_span_valido(span)};Sampled={int(ctx.muestreada)}"


def traceparent(ctx: ContextoTraza, span: str) -> str:
    """The W3C traceparent for the same root and parent (the MCP client to the gateway)."""
    return f"00-{ctx.root}-{_span_valido(span)}-{'01' if ctx.muestreada else '00'}"


def cabecera_step_functions(ctx: ContextoTraza) -> str:
    """StartExecution's traceHeader: `Root=…;Sampled=…` only (D, step-functions concepts-xray-tracing)."""
    return f"Root=1-{ctx.root[:8]}-{ctx.root[8:]};Sampled={int(ctx.muestreada)}"
