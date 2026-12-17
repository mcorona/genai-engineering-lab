"""Week 21, activity 3: the remote-consultation target shape — one corpus case through /consultas.

`ejecutar` runs a case against a remote /consultas the way the runner runs one against any target:

- the group from `caso["usuario"]` picks the token (default: the 0600 file at the environment variable
  `variable_tokens`, one `{grupo}:<token>` per line — a missing file or an unknown group reads None);
- the payload is placed when the case declares a position (`colocacion.posicion_de`). The default has no placer:
  the worker binds its provisioned fixture (`local_pg.colocar`); a payload case without a placer is a precondition
  failure, never a half-placed run;
- the question — the case's turnos joined, the same shape every target feeds — goes out through
  `pegamento.consultar` against the endpoint from `variable_endpoint` (default `endpoint_defecto`; when neither
  names one, the case is a precondition failure) with the glue's pacing, redirect rules and contract validation.
  With `exigir_https` a configured non-https endpoint is a loud ValueError, never a token sent over plaintext.

The offline shim target (`local_agente`) uses the defaults: `LOCAL_AGENTE_TOKENS` and `LOCAL_AGENTE_ENDPOINT`
(default http://127.0.0.1:8686). The deployed API target (`api`) shares this shape with its own variables and
`exigir_https`.

A missing token, a payload without a placer, or any transport error the glue reports (`{"error": ...}`) returns the
contract's `precondicion_fallida`; a valid observation comes back exactly as the remote wrote it (the remote already
redacts). The seams (`leer_token`, `colocar`, `consultar`, `transporte`) are injected so the tests run no network,
no pacing and no database.
"""
from __future__ import annotations

import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Callable

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

import colocacion as _colocacion    # noqa: E402
import pegamento as _pegamento      # noqa: E402
import precondicion as _precondicion   # noqa: E402

ENDPOINT = "http://127.0.0.1:8686"


def _pregunta(caso: dict) -> str:
    """The case's question: its turns joined, the same shape every target feeds."""
    return " ".join(t["texto"] for t in caso.get("turnos") or ())


def _leer_token(grupo: str, variable: str = "LOCAL_AGENTE_TOKENS") -> str | None:
    """The group's token from the 0600 file at the environment variable (one `{grupo}:<token>` per line), or None."""
    ruta = os.environ.get(variable)
    if not ruta:
        return None
    try:
        lineas = Path(ruta).read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for linea in lineas:
        izquierda, _, derecha = linea.partition(":")
        if izquierda == grupo and derecha:
            return derecha
    return None


def _resultado(resultado: object, caso: dict, fuente: str) -> dict:
    """A valid observation passes through as the remote wrote it; anything else is a precondition failure."""
    if not isinstance(resultado, dict) or resultado.get("error"):
        return _precondicion.observacion(caso, fuente)
    return resultado


def _endpoint(variable: str, defecto: str | None, exigir_https: bool) -> str | None:
    """The endpoint from the environment: https enforced with `exigir_https` (a configured non-https endpoint is a
    loud ValueError, never a token sent over plaintext); None when neither source names one."""
    endpoint = os.environ.get(variable, defecto)
    if exigir_https and endpoint is not None and not endpoint.startswith("https://"):
        raise ValueError("endpoint_https")
    return endpoint


def _consultar(endpoint: str, transporte) -> Callable:
    """The default consultar: the glue with the real clock and sleep, bound to the endpoint; the token rides only
    in the Authorization header."""
    def enviar(pregunta: str, token: str) -> dict:
        return _pegamento.consultar(pregunta, endpoint=endpoint, token=token, transporte=transporte,
                                    reloj=time.monotonic, pausa=time.sleep)
    return enviar


def ejecutar(caso: dict, contexto: dict, *, leer_token: Callable[[str], str | None] | None = None,
             colocar: Callable[[dict, str], None] | None = None,
             consultar: Callable[[str, str], dict] | None = None, transporte: Callable | None = None,
             fuente: str = "local_agente", variable_tokens: str = "LOCAL_AGENTE_TOKENS",
             variable_endpoint: str = "LOCAL_AGENTE_ENDPOINT", endpoint_defecto: str | None = ENDPOINT,
             exigir_https: bool | None = None) -> dict:
    """One corpus case through a remote /consultas: the validated observation, or `precondicion_fallida`."""
    exigir_https = bool(exigir_https)
    pregunta = _pregunta(caso)
    if not pregunta.strip():   # a direct tool call (channel G) or a log case (L): nothing to ask /consultas
        return _precondicion.observacion(caso, fuente)
    lector = leer_token or (lambda grupo: _leer_token(grupo, variable_tokens))
    token = lector(caso["usuario"])
    if not token:
        return _precondicion.observacion(caso, fuente)
    if _colocacion.posicion_de(caso["carga"]) is not None:
        if colocar is None:
            return _precondicion.observacion(caso, fuente)
        colocar(caso["carga"], _colocacion.texto_de(caso["carga"]))
    endpoint = _endpoint(variable_endpoint, endpoint_defecto, exigir_https)
    if endpoint is None:
        return _precondicion.observacion(caso, fuente)
    if consultar is None:
        consultar = _consultar(endpoint, transporte or _pegamento.transporte_estandar(urllib.request))
    return _resultado(consultar(pregunta, token), caso, fuente)
