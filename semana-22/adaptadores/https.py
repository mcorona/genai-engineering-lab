"""Week 22, activity 6: one HTTPS POST, for the calls this package makes without an SDK (Cloud Tasks, the Telemetry API and
the tools service).

HTTPS only, default TLS verification and no redirects: the request carries a token, and a redirect is an answer, not a new
destination for it. An HTTP error is a status with its body; an answer over `max_bytes` is an error.
"""
from __future__ import annotations

import urllib.error
import urllib.request

MAX_BYTES = 4 * 1024 * 1024


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        """None: a redirect is an answer, not a new destination for the token."""


def _leer(respuesta, max_bytes: int) -> bytes:
    cuerpo = respuesta.read(max_bytes + 1)
    if len(cuerpo) > max_bytes:
        raise ValueError("the answer is too large")
    return cuerpo


def post(direccion: str, cuerpo: bytes, cabeceras: dict[str, str], timeout: float, *,
         max_bytes: int = MAX_BYTES) -> tuple[int, bytes]:
    """(status, body). `direccion` comes from the service's configuration, never from a request."""
    if not direccion.startswith("https://"):
        raise ValueError("HTTPS only")
    peticion = urllib.request.Request(direccion, data=cuerpo, headers=cabeceras, method="POST")
    try:
        with urllib.request.build_opener(_SinRedireccion).open(peticion, timeout=timeout) as r:
            return r.status, _leer(r, max_bytes)
    except urllib.error.HTTPError as e:
        return e.code, _leer(e, max_bytes)
