"""Week 22, activity 4: how the cloud model adapters report a failed call to the loop.

The loop (semana-13/agente/loop.py) catches any exception from its `api` and stops with `error` and motive
`api: <message>`; the span schema maps that motive to `api_error`. The message carries one fixed word and the HTTP
status only: never the prompt, the answer, the project or the SDK's own message (which can quote the request).
Throttling is `cuota`, so a caller can tell it from a bad request.
"""
from __future__ import annotations

import http.client

CUOTA = "cuota"
SERVIDOR = "servidor"
PETICION = "peticion"
CONEXION = "conexion"
_CUOTA = {429, 529}          # 429 Too Many Requests; 529 is Anthropic's overloaded status
_SERVIDOR = {500, 502, 503, 504}


class ErrorModelo(RuntimeError):
    """A model call that failed: `tipo` is one fixed word, `codigo` the HTTP status when there was one."""

    def __init__(self, tipo: str, codigo: int | None = None):
        self.tipo, self.codigo = tipo, codigo
        super().__init__(f"{tipo} ({codigo})" if codigo is not None else tipo)


def codigo_http(error: Exception) -> int | None:
    """The HTTP status of an SDK exception, wherever its class keeps it; None when there is none."""
    candidatos = (getattr(error, "status_code", None), getattr(error, "code", None),
                  getattr(getattr(error, "response", None), "status_code", None))
    return next((int(c) for c in candidatos if isinstance(c, int) and not isinstance(c, bool)), None)


def tipo_de(error: Exception, codigo: int | None) -> str:
    """The loop's word for a failed model call: throttling, server, request or connection."""
    if codigo in _CUOTA:
        return CUOTA
    if codigo in _SERVIDOR:
        return SERVIDOR
    if codigo is not None:
        return PETICION
    if isinstance(error, (TimeoutError, ConnectionError, http.client.HTTPException, OSError)):
        return CONEXION
    return PETICION


def traducir(error: Exception) -> ErrorModelo:
    """An SDK exception as ErrorModelo; the original message is dropped on purpose."""
    codigo = codigo_http(error)
    return ErrorModelo(tipo_de(error, codigo), codigo)
