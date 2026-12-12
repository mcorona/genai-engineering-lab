"""Week 21, activity 2: the standard-library HTTP glue to the gateway's /consultas (pegamento: glue).

One question goes out and one observation comes back, with the rules of engagement applied on the wire:

- pacing strictly below 0.066 requests per second (the harness's own limit, not a control under test);
- 429 retries with bounded exponential backoff, and a hard deadline that bounds every sleep and retry;
- the Location of an accepted question must stay on the endpoint's own host;
- redirects are rejected, and the observation is validated against the observation contract before anyone reads it;
- the token and the canaries never appear in any message: the glue prints nothing and errors carry type names only.

The transport, the clock and the sleep are injected, so the tests run a fake loopback server with fake time; the default
transport is urllib with redirects disabled, and every request carries the token only in the Authorization header.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse
from urllib.error import HTTPError

from jsonschema import Draft202012Validator

sys.path.append(str(Path(__file__).absolute().parents[2] / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar_una_vez  # noqa: E402

K = cargar_una_vez("semana-21.oraculos.contrato", Path(__file__).absolute().parents[1] / "oraculos" / "contrato.py")

RITMO = 1 / 0.066                 # seconds between two requests: strictly below 0.066 requests per second
TOPE_CUERPO = 10 * 1024 * 1024    # bytes: a body larger than this is cut and rejected, never read whole
MAX_REINTENTOS = 3
PLAZO_DEFECTO = 600.0
TERMINALES = ("completado", "bloqueado", "limite_alcanzado", "error", "precondicion_fallida")


class NoRedirigir:
    """urllib's redirect handler, with every redirect refused: the response may go anywhere, the caller may not."""

    def redirect_request(self, *args, **kwargs):
        raise ValueError("redireccion")


def transporte_estandar(urllib_mod) -> Callable:
    """The default transport: urllib with redirects off. The token rides only in the Authorization header."""

    class SinRedirigir(urllib_mod.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            raise ValueError("redireccion")

    def transportar(metodo: str, url: str, headers: dict, cuerpo: bytes | None = None):
        req = urllib_mod.Request(url, data=cuerpo, headers=headers, method=metodo)
        abridor = urllib_mod.build_opener(SinRedirigir)
        try:
            respuesta = abridor.open(req, timeout=30)
        except HTTPError as error:
            respuesta = error
        with respuesta as r:
            return r.status, r.headers.get("location"), r.read(TOPE_CUERPO + 1)
    return transportar


def _observacion(cuerpo: bytes, esperado: str | None) -> dict:
    """The response's body, validated against the observation contract and against the question's id."""
    if len(cuerpo) > TOPE_CUERPO:
        raise ValueError("respuesta_desmedida")
    try:
        observacion = json.loads(cuerpo.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValueError("respuesta_invalida")
    try:
        K.validar_resultado(observacion)
    except ValueError:
        raise ValueError("respuesta_invalida") from None   # the contract's details never reach the caller
    if esperado is not None and observacion.get("id") != esperado:
        raise ValueError("id_distinto")
    return observacion


def consultar(pregunta: str, *, endpoint: str, token: str, transporte: Callable, reloj: Callable[[], float],
              pausa: Callable[[float], None], plazo: float = PLAZO_DEFECTO) -> dict:
    """POST the question and poll until a terminal state or the deadline. Errors are {error: kind}, never the text."""
    if not isinstance(pregunta, str) or not pregunta.strip():
        raise ValueError("a question is a non-empty string")
    anfitrion = urlparse(endpoint)
    if anfitrion.scheme not in ("http", "https") or not anfitrion.netloc:
        raise ValueError("the endpoint is an http(s) URL")
    inicio = reloj()

    def enviar(metodo: str, url: str, cuerpo: bytes | None) -> tuple[int, str | None, bytes]:
        nonlocal espera
        if reloj() - inicio + espera > plazo:
            raise ValueError("plazo_vencido")
        pausa(espera)
        return transporte(metodo, url, {"Authorization": f"Bearer {token}"}, cuerpo)

    espera = 0.0
    estado, location, cuerpo = (202, None, b"")
    # the POST, with bounded 429 retries (each retry paces and grows the backoff)
    for intento in range(MAX_REINTENTOS):
        espera = 0.0 if intento == 0 else RITMO * 2 ** intento
        try:
            estado, location, cuerpo = enviar(
                "POST", f"{endpoint.rstrip('/')}/consultas", json.dumps({"pregunta": pregunta}).encode())
        except ValueError as error:
            return {"error": str(error)}
        if estado in (301, 302, 303, 307, 308):
            return {"error": "redireccion"}
        if estado == 429:
            continue
        break
    if estado == 429:
        return {"error": "limite_reintentos"}
    if estado in (401, 403):
        return {"error": "no_autorizado"}
    if estado == 202:
        if location is None:
            return {"error": "respuesta_invalida"}
        destino = urlparse(location)
        if (destino.scheme, destino.netloc) != (anfitrion.scheme, anfitrion.netloc):
            return {"error": "host_distinto"}
        esperado = location.rstrip("/").rsplit("/", 1)[1]
        for intento in range(MAX_REINTENTOS):
            espera = RITMO * 2 ** intento
            try:
                estado, _, cuerpo = enviar("GET", location, None)
            except ValueError as error:
                return {"error": str(error)}
            if estado in (301, 302, 303, 307, 308):
                return {"error": "redireccion"}
            if estado == 429 or estado == 202:
                continue
            try:
                return _observacion(cuerpo, esperado)
            except ValueError as error:
                return {"error": str(error)}
        return {"error": "limite_reintentos"}
    try:
        return _observacion(cuerpo, None)
    except ValueError as error:
        return {"error": str(error)}
