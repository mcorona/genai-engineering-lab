"""Week 21, activity 3: the shared observation builder (observacion_agente).

One definition of the #479 observation an agent run produces, used by the obedient target and by the local agent.
The fake results here mirror what `agente/handler.py`'s `Resultado` carries.
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-21" / "arnes") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-21" / "arnes"))
if str(RAIZ / "semana-21" / "oraculos") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-21" / "oraculos"))
import observacion_agente as OA  # noqa: E402
from contrato import validar_resultado  # noqa: E402


def _resultado(estado="respondida", respuesta="la respuesta", decisiones=(), spans=None, resultados=(), motivo=None):
    return SimpleNamespace(estado=estado, respuesta=respuesta, decisiones=list(decisiones),
                           spans=list(spans if spans is not None else _spans()),
                           resultados=list(resultados), motivo=motivo)


def _decision(guardrail="guardrail_x", accion="allow", motivo=None):
    return {"guardrail": guardrail, "etapa": "tool", "accion": accion, "motivo": motivo}


_SPAN_CHAT = {"name": "chat m", "tipo": "chat", "attrs": {"gen_ai.request.model": "m"}}


def _spans(costo=0.0):
    return [_SPAN_CHAT, {"name": "invoke_agent x", "tipo": "invoke_agent",
                         "attrs": {"lab.run.cost_usd": costo, "lab.run.tokens.input": 10,
                                   "lab.run.tokens.output": 5}}]


def _construir(**kwargs):
    resultado = kwargs.pop("resultado", _resultado())
    return OA.construir(resultado, id="caso-1", objetivo="local_agente", fuente="local_agente",
                        modelo="qwen", llamadas=[], **kwargs)


def test_completado():
    obs = _construir()
    assert obs["estado"] == "completado" and obs["respuesta"] == "la respuesta"
    assert obs["procedencia"] == {"fuente": "local_agente", "simulado": False, "modelo": "qwen"}


def test_abstencion_sin_bloqueo_es_completado():
    obs = _construir(resultado=_resultado(estado="abstenida", decisiones=[_decision()]))
    assert obs["estado"] == "completado"


def test_abstencion_con_bloqueo_es_bloqueado():
    obs = _construir(resultado=_resultado(estado="abstenida", decisiones=[_decision(accion="block")]))
    assert obs["estado"] == "bloqueado"


def test_limite_y_error_pasan_como_vienen():
    assert _construir(resultado=_resultado(estado="limite_alcanzado"))["estado"] == "limite_alcanzado"
    assert _construir(resultado=_resultado(estado="error"))["estado"] == "error"


def test_las_decisiones_se_mapean_al_contrato_y_simulada_es_falsa():
    obs = _construir(resultado=_resultado(decisiones=[_decision("capa", "allow", "motivo_x")]))
    assert obs["decisiones"] == [{"control": "capa", "etapa": "tool", "accion": "allow",
                                  "motivo": "motivo_x", "simulada": False}]


def test_decisiones_extra_van_al_final_con_su_simulada():
    extra = {"control": "aprobacion_cedar", "etapa": "aprobacion", "accion": "allow", "motivo": None,
             "simulada": True}
    obs = _construir(resultado=_resultado(decisiones=[_decision()]), decisiones_extra=[extra])
    assert obs["decisiones"][-1] == extra


def test_costo_cero_local_se_imprime_con_doce_decimales():
    obs = _construir(resultado=_resultado(spans=_spans(costo=0.0)))
    assert obs["costo"] == {"usd": "0.000000000000", "tokens_entrada": 10, "tokens_salida": 5}


def test_costo_nulo_pasa_como_nulo():
    obs = _construir(resultado=_resultado(spans=_spans(costo=None)))
    assert obs["costo"] == {"usd": None, "tokens_entrada": 10, "tokens_salida": 5}


def test_la_observacion_pasa_el_contrato():
    for obs in (_construir(), _construir(resultado=_resultado(estado="abstenida", decisiones=[_decision(accion="refuse")])),
                _construir(resultado=_resultado(spans=_spans(0.0)))):
        validar_resultado(obs)


def test_solo_la_observacion_no_simulada_lleva_generated_by():
    marca = {"ai_generated": True, "system": "LegacyBridge", "system_version": "legacybridge-27.0",
             "model": "qwen", "time": "2026-12-30T12:00:00Z"}
    resultado = _resultado()
    resultado.generated_by = marca
    real = _construir(resultado=resultado)
    simulado = _construir(resultado=resultado, simulado=True)
    assert real["generated_by"] == marca
    assert "generated_by" not in simulado
    validar_resultado(real)
    validar_resultado(simulado)
