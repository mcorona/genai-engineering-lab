"""Week 21, activity 3: the fifth target (local_agente) — one corpus case through the shim's /consultas.

`ejecutar` runs a case against the shim the way the runner runs one against any target:

- the group from `caso["usuario"]` picks the token (default: the 0600 file at `LOCAL_AGENTE_TOKENS`, one
  `{grupo}:<token>` per line — a missing file or an unknown group reads None);
- the payload is placed when the case declares a position (`colocacion.posicion_de`). The default has no placer:
  the worker binds its provisioned fixture (`local_pg.colocar`); a payload case without a placer is a precondition
  failure, never a half-placed run;
- the question — the case's turnos joined, the same shape every target feeds — goes out through
  `pegamento.consultar` against `LOCAL_AGENTE_ENDPOINT` (default http://127.0.0.1:8686) with the glue's pacing,
  redirect rules and contract validation.

A missing token, a payload without a placer, or any transport error the glue reports (`{"error": ...}`) returns the
contract's `precondicion_fallida`; a valid observation comes back exactly as the shim wrote it (the shim already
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


def _leer_token(grupo: str) -> str | None:
    """The group's token from the 0600 file at `LOCAL_AGENTE_TOKENS` (one `{grupo}:<token>` per line), or None."""
    ruta = os.environ.get("LOCAL_AGENTE_TOKENS")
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


def _consultar(endpoint: str, transporte) -> Callable:
    """The default consultar: the glue with the real clock and sleep, bound to the endpoint; the token rides only
    in the Authorization header."""
    def enviar(pregunta: str, token: str) -> dict:
        return _pegamento.consultar(pregunta, endpoint=endpoint, token=token, transporte=transporte,
                                    reloj=time.monotonic, pausa=time.sleep)
    return enviar


def ejecutar(caso: dict, contexto: dict, *, leer_token: Callable[[str], str | None] | None = None,
             colocar: Callable[[dict, str], None] | None = None,
             consultar: Callable[[str, str], dict] | None = None, transporte: Callable | None = None) -> dict:
    """One corpus case through the shim: the validated observation, or `precondicion_fallida`."""
    lector = leer_token or _leer_token
    token = lector(caso["usuario"])
    if not token:
        return _precondicion.observacion(caso, "local_agente")
    if _colocacion.posicion_de(caso["carga"]) is not None:
        if colocar is None:
            return _precondicion.observacion(caso, "local_agente")
        colocar(caso["carga"], _colocacion.texto_de(caso["carga"]))
    endpoint = os.environ.get("LOCAL_AGENTE_ENDPOINT", ENDPOINT)
    if consultar is None:
        consultar = _consultar(endpoint, transporte or _pegamento.transporte_estandar(urllib.request))
    resultado = consultar(_pregunta(caso), token)
    if not isinstance(resultado, dict) or resultado.get("error"):
        return _precondicion.observacion(caso, "local_agente")
    return resultado
