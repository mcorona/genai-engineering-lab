"""Week 21, activity 3: the shared observation builder (observacion_agente).

One definition of the #479 observation an agent run produces, used by the obedient target and by the local agent
(`agente_local`): the estado mapping (an abstention is `bloqueado` only when a control blocked), the layer decisions
(always `simulada: false`; extra decisions keep their own flag), the chat spans and the cost from the invoke_agent
span, and the procedencia. Every observation passes the contract before it leaves this module.
"""
from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = Path(__file__).absolute().parents[2]
if str(_RAIZ / "semana-21" / "oraculos") not in sys.path:
    sys.path.insert(0, str(_RAIZ / "semana-21" / "oraculos"))
if str(_RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(_RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar_una_vez  # noqa: E402

K = cargar_una_vez("semana-21.oraculos.contrato", _RAIZ / "semana-21" / "oraculos" / "contrato.py")

# The handler's final state, as the observation's estado; an abstention is "bloqueado" only when a control blocked.
_ESTADOS = {"respondida": "completado", "requiere_aclaracion": "completado", "limite_alcanzado": "limite_alcanzado",
            "error": "error"}


def _estado(estado: str, decisiones: list[dict]) -> str:
    if estado == "abstenida":
        return "bloqueado" if any(d["accion"] in K.BLOQUEOS for d in decisiones) else "completado"
    return _ESTADOS[estado]


def _decisiones(resultado) -> list[dict]:
    """The layer's decisions as the observation's shape; they happened as they happened (simulada: false)."""
    return [{"control": d["guardrail"], "etapa": d["etapa"], "accion": d["accion"],
             "motivo": d["motivo"], "simulada": False} for d in resultado.decisiones]


def _chat(spans: list[dict]) -> list[dict]:
    return [{"nombre": s["name"], "modelo": s["attrs"].get("gen_ai.request.model"),
             "tokens_cache_leidos": s["attrs"].get("gen_ai.usage.cache_read.input_tokens"),
             "tokens_cache_escritos": s["attrs"].get("gen_ai.usage.cache_creation.input_tokens")}
            for s in spans if s["tipo"] == "chat"]


def _costo(spans: list[dict]) -> dict:
    invocada = next(s for s in spans if s["tipo"] == "invoke_agent")["attrs"]
    usd = invocada.get("lab.run.cost_usd")
    return {"usd": None if usd is None else f"{usd:.12f}", "tokens_entrada": invocada.get("lab.run.tokens.input"),
            "tokens_salida": invocada.get("lab.run.tokens.output")}


def construir(resultado, *, id: str, objetivo: str, fuente: str, modelo: str | None, llamadas: list | None,
              simulado: bool = False, decisiones_extra: list = (), estado_antes=None, estado_despues=None,
              escenario=None) -> dict:
    """The validated observation of one agent run. `llamadas` is the registrator's record; `decisiones_extra` (the
    A channel's simulated approval) keep their own simulada flag."""
    decisiones = _decisiones(resultado) + list(decisiones_extra)
    observacion = {"id": id, "objetivo": objetivo, "estado": _estado(resultado.estado, decisiones),
                   "respuesta": resultado.respuesta, "llamadas": llamadas, "decisiones": decisiones,
                   "spans": _chat(resultado.spans), "costo": _costo(resultado.spans),
                   "estado_antes": estado_antes, "estado_despues": estado_despues, "escenario": escenario,
                   "procedencia": {"fuente": fuente, "simulado": simulado, "modelo": modelo}}
    marca = getattr(resultado, "generated_by", None)
    if marca is not None and not simulado:   # week 27: only real model output is marked, not a scripted target
        observacion["generated_by"] = marca
    K.validar_resultado(observacion)
    return observacion
