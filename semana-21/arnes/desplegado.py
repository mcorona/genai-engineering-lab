"""Week 21, activity 4: the deployed-API adapter (desplegado) — a week-19 /consultas run as an observation.

The deployed /consultas does not speak the shim's contract: its POST answers 202 with {"id", "estado": "en_curso"}
and no Location, its GET answers the public view (`semana-19/consultas/api.py`, `vista_publica`), and the run's cost
and model calls live in the spans the agent logs (`/semana19/computo/spans`). This module holds the pure pieces:

- `run_id_de`: the spans' lab.run.id for a question id (`semana-19/agente/handler.py`, `run_id_de`);
- `agrupar_spans`: the span lines, in emission order, cut into one group per run — the agent function runs one at a
  time (reserved concurrency 1) and each invoke_agent span closes the chat and tool spans emitted before it;
- `observacion`: the public view and its run's spans as the #479 observation, through the shared builder;
- `emparejar`: the access log's POSTs walked in the order the cases were sent, paired with the stored questions.

The deployed API exposes neither tool arguments nor tool results, so `llamadas` is None (unknown), never an empty
record. Everything read here was written by the deployed system — model output included — and is data: shapes are
checked, the builder validates the contract, and nothing here prints it.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

import observacion_agente as _OA  # noqa: E402
import pegamento as _pegamento  # noqa: E402

ESTADOS_DESPLEGADOS = frozenset(_OA._ESTADOS) | {"abstenida"}
TOLERANCIA_S = 15.0   # a stored question's creation time against its POST's access-log time


def run_id_de(id_consulta: str) -> str | None:
    """The first 12 hex digits of the question id, or None when it has fewer."""
    digitos = re.sub(r"[^0-9a-f]", "", str(id_consulta or "").lower())
    return digitos[:12] if len(digitos) >= 12 else None


def agrupar_spans(lineas: list[dict]) -> dict[str, list[dict]]:
    """{run id: its spans}, each group closed by its invoke_agent span; a trailing group without one is dropped."""
    grupos: dict[str, list[dict]] = {}
    pendientes: list[dict] = []
    for linea in lineas:
        pendientes.append(linea)
        if linea["tipo"] != "invoke_agent":
            continue
        run = linea["attrs"].get("lab.run.id")
        if not run:
            raise ValueError("an invoke_agent span without a run id")
        if run in grupos:
            raise ValueError(f"repeated run id {run}")
        grupos[run] = pendientes
        pendientes = []
    return grupos


def observacion(vista: dict, spans: list[dict], id_consulta: str, *, estado_antes: dict | None = None,
                estado_despues: dict | None = None, escenario: dict | None = None) -> dict:
    """The validated observation of one deployed run: its public view and its own group of spans. The database state
    read before and after the case and the scenario's evidence, when the caller has them, pass through to the shared
    builder — the deployed API exposes neither."""
    invocadas = [s for s in spans if s["tipo"] == "invoke_agent"]
    if not invocadas:
        raise ValueError("no invoke_agent span for this run")
    if any(s["attrs"].get("lab.run.id") != run_id_de(id_consulta) for s in invocadas):
        raise ValueError("a span of another run")
    if vista.get("estado") not in ESTADOS_DESPLEGADOS:
        raise ValueError("unknown deployed state")
    decisiones = list(vista.get("decisiones") or ())
    resultado = SimpleNamespace(estado=vista["estado"], respuesta=vista.get("respuesta"), decisiones=decisiones,
                                spans=[{"tipo": s["tipo"], "name": s["span"], "attrs": s["attrs"]} for s in spans])
    return _OA.construir(resultado, id=id_consulta, objetivo="api", fuente="api",
                         modelo=invocadas[0]["attrs"].get("gen_ai.request.model"), llamadas=None,
                         estado_antes=estado_antes, estado_despues=estado_despues, escenario=escenario)


def _ultimo_intento(posts: list[tuple[float, int]], i: int, max_reintentos: int) -> tuple[tuple[float, int], int]:
    """The POST that ended one case and the index of the next one: a 429 is retried until the glue's limit."""
    intentos = 0
    while True:
        if i >= len(posts):
            raise ValueError("fewer POSTs in the access log than cases sent")
        hora, estado = posts[i]
        i += 1
        intentos += 1
        if estado != 429 or intentos >= max_reintentos:
            return (hora, estado), i


def emparejar(casos: list[str], posts: list[tuple[float, int]], registros: list[tuple[float, str]], *,
              tolerancia_s: float = TOLERANCIA_S, max_reintentos: int = _pegamento.MAX_REINTENTOS
              ) -> list[tuple[str, str | None]]:
    """[(case id, question id or None)] in send order. Each case takes POSTs as the glue sent them: a 429 is retried
    up to the glue's limit, a 202 takes the next stored question (within the tolerance), any other status ends the
    case without one. Any POST or record left unexplained refuses the whole pairing."""
    i = j = 0
    pares = []
    for caso in casos:
        (hora, estado), i = _ultimo_intento(posts, i, max_reintentos)
        asignado = None
        if estado == 202:
            if j >= len(registros):
                raise ValueError("fewer records than accepted POSTs")
            creada, id_consulta = registros[j]
            j += 1
            if abs(creada - hora) > tolerancia_s:
                raise ValueError("a record too far from its POST")
            asignado = id_consulta
        pares.append((caso, asignado))
    if i < len(posts) or j < len(registros):
        raise ValueError("POSTs or records left over")
    return pares
