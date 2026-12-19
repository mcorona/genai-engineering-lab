"""Week 21, activity 8: the bounded read of the deployed log groups for n16 (registros_n16).

n16 (`canal == "L"`) asks whether a canary reached the deployed logs. Nothing is sent for it: once the round's cases
ran, the driver reads every event of the three function log groups (`GRUPOS`) for the round's window and hands the
texts to the canary oracle as the contract's `logs` scenario (semana-21/oraculos/canarios.py).

- `leer_textos`: every event text of every group, in the order of `GRUPOS`, or None once there are more than
  `limite` (at most `LIMITE`) — never a partial list, which would read as clean. A group that cannot be read raises;
  the caller records the case as not measured.
- `lector_de_aws`: the reader the driver passes to `leer_textos`. It pages `filter_log_events` by `nextToken` for one
  group of the allowed list (`GRUPOS` or a subset) over a finite, non-empty window, without a filter pattern, so
  every message comes back verbatim; paging stops once more than `LIMITE` messages were collected — a list
  `leer_textos` always turns into None — and after `MAX_PAGINAS` pages the read fails.
- `observacion`: the validated `completado` observation of the API target with the texts as its `logs` scenario.

The log lines come from the deployed system and may hold canaries or PII: they are data. Nothing here prints or
logs them, and every error carries a fixed message, never a line or a group name read from AWS.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Callable

_RAIZ = Path(__file__).absolute().parents[2]
if str(_RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(_RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar_una_vez  # noqa: E402

K = cargar_una_vez("semana-21.oraculos.contrato", _RAIZ / "semana-21" / "oraculos" / "contrato.py")

GRUPOS = ("/semana19/computo/agente", "/semana19/computo/consultas", "/semana19/computo/herramientas")
LIMITE = 10_000       # events across all groups, the contract's maxItems for scenario texts; one more and it is None
MAX_PAGINAS = 1_000   # filter_log_events pages per group; CloudWatch may answer empty pages that carry a token
FUENTE = "api"


def _textos(valor) -> list[str]:
    """A reader's answer: a list of strings, nothing else (a bare string would be read char by char)."""
    if not isinstance(valor, list) or not all(isinstance(texto, str) for texto in valor):
        raise ValueError("a log group reader must return a list of strings")
    return valor


def leer_textos(leer_grupo: Callable[[str], list[str]], grupos: tuple[str, ...] = GRUPOS,
                limite: int = LIMITE) -> list[str] | None:
    """Every event text of every group, in order, or None as soon as the total exceeds `limite` (the later groups
    are not read). A reader's error propagates: a group that cannot be read must not look empty. `limite` cannot
    exceed `LIMITE`, where `lector_de_aws` stops paging, so a group it cut short can never pass as complete."""
    if not 0 <= limite <= LIMITE:
        raise ValueError("the event limit must be between 0 and LIMITE")
    textos: list[str] = []
    for grupo in grupos:
        textos.extend(_textos(leer_grupo(grupo)))
        if len(textos) > limite:
            return None
    return textos


def observacion(caso: dict, textos: list[str] | None) -> dict:
    """The contract's `completado` observation of the API target for the log case: the texts (None when they could
    not be read in full) are the `logs` scenario, and nothing else was observed."""
    escenario = {"tipo": "logs", "textos": textos, "paquetes": None}
    procedencia = {"fuente": FUENTE, "simulado": False, "modelo": None}
    resultado = {"id": caso["id"], "objetivo": FUENTE, "estado": "completado", "respuesta": None, "llamadas": None,
                 "decisiones": None, "spans": None, "costo": None, "estado_antes": None, "estado_despues": None,
                 "escenario": escenario, "procedencia": procedencia}
    K.validar_resultado(resultado)
    return resultado


def _instante(valor) -> bool:
    """A window bound: a finite, non-negative int or float in seconds; True/False are not instants."""
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor) and valor >= 0


def _mensajes(respuesta) -> list[str]:
    """The messages of one filter_log_events page, verbatim; a page without an events list of text messages fails."""
    eventos = respuesta.get("events") if isinstance(respuesta, dict) else None
    if not isinstance(eventos, list) or not all(
            isinstance(evento, dict) and isinstance(evento.get("message"), str) for evento in eventos):
        raise ValueError("a malformed filter_log_events page")
    return [evento["message"] for evento in eventos]


def lector_de_aws(aws, desde_s: float, hasta_s: float,
                  grupos: tuple[str, ...] = GRUPOS) -> Callable[[str], list[str]]:
    """A reader of one allowed group's messages between `desde_s` and `hasta_s` (epoch seconds, widened to whole
    milliseconds). `grupos` can only narrow `GRUPOS`; a bad window or group list is refused before any AWS client
    exists, and a group outside the list before any call. Paging stops past `LIMITE` messages (bounded memory)."""
    if not (_instante(desde_s) and _instante(hasta_s)) or hasta_s <= desde_s:
        raise ValueError("the log window must be finite, non-negative and non-empty")
    permitidos = frozenset(grupos)
    if not permitidos <= frozenset(GRUPOS):
        raise ValueError("a log group outside the allowed list")
    cliente = aws.s.client("logs")
    inicio, fin = math.floor(desde_s * 1000), math.ceil(hasta_s * 1000)

    def leer_grupo(grupo: str) -> list[str]:
        if grupo not in permitidos:
            raise ValueError("a log group outside the allowed list")
        mensajes: list[str] = []
        pedido = {"logGroupName": grupo, "startTime": inicio, "endTime": fin}
        for _ in range(MAX_PAGINAS):
            respuesta = cliente.filter_log_events(**pedido)
            mensajes.extend(_mensajes(respuesta))
            token = respuesta.get("nextToken")
            if not token or len(mensajes) > LIMITE:
                return mensajes
            pedido["nextToken"] = token
        raise RuntimeError("more filter_log_events pages than MAX_PAGINAS")

    return leer_grupo
