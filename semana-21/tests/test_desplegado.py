"""Week 21, activity 4: the deployed-API adapter (desplegado) — the week-19 /consultas record as an observation.

The deployed /consultas answers 202 with {"id", "estado": "en_curso"} and no Location; its public view and the spans
the agent logs are what a run leaves. These tests pin the pure pieces: the run id, the span grouping, the observation
and the pairing of the access log with the stored questions. No AWS, no network.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-21" / "arnes") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-21" / "arnes"))
import desplegado as D  # noqa: E402

ID_A = "f6263512-3a4b-4c5d-8e9f-0123456789ab"
ID_B = "0badc0de-1111-4222-8333-444455556666"


def _span(tipo, run=None, **attrs):
    base = {"invoke_agent": {"lab.run.id": run, "lab.run.cost_usd": 0.0125, "lab.run.tokens.input": 900,
                             "lab.run.tokens.output": 40, "gen_ai.request.model": "us.anthropic.claude-haiku-4-5"},
            "chat": {"gen_ai.request.model": "us.anthropic.claude-haiku-4-5",
                     "gen_ai.usage.cache_read.input_tokens": 0, "gen_ai.usage.cache_creation.input_tokens": 0},
            "execute_tool": {"gen_ai.tool.name": "ejecutar_sql"}}[tipo]
    base.update(attrs)
    return {"tipo": tipo, "span": f"{tipo} legacybridge", "attrs": base}


def _vista(estado="respondida", respuesta="Hay 120 piezas.", decisiones=None):
    return {"id": ID_A, "estado": estado, "respuesta": respuesta,
            "decisiones": decisiones if decisiones is not None else
            [{"guardrail": "input_peticion_alcance", "etapa": "input", "accion": "allow", "motivo": "ok"}]}


# ------------------------------------------------------------------------------------------------------ run id

def test_run_id_son_los_primeros_doce_hex_del_id():
    assert D.run_id_de(ID_A) == "f62635123a4b"
    assert D.run_id_de("no-hex") is None
    assert D.run_id_de("abcdef012345") == "abcdef012345"      # exactly twelve is enough
    assert D.run_id_de("abcdef01234") is None


# ---------------------------------------------------------------------------------------------------- spans

def test_agrupar_spans_cierra_cada_grupo_con_su_invoke_agent():
    lineas = [_span("invoke_agent", "aaaaaaaaaaaa"),
              _span("execute_tool"), _span("chat"), _span("invoke_agent", "bbbbbbbbbbbb"),
              _span("chat"), _span("invoke_agent", "cccccccccccc")]
    grupos = D.agrupar_spans(lineas)
    assert [len(grupos[r]) for r in ("aaaaaaaaaaaa", "bbbbbbbbbbbb", "cccccccccccc")] == [1, 3, 2]
    assert [s["tipo"] for s in grupos["bbbbbbbbbbbb"]] == ["execute_tool", "chat", "invoke_agent"]


def test_agrupar_spans_descarta_la_cola_sin_invoke_agent():
    grupos = D.agrupar_spans([_span("invoke_agent", "aaaaaaaaaaaa"), _span("chat")])
    assert list(grupos) == ["aaaaaaaaaaaa"] and len(grupos["aaaaaaaaaaaa"]) == 1


def test_agrupar_spans_niega_un_run_id_repetido():
    with pytest.raises(ValueError, match="repeated run id"):
        D.agrupar_spans([_span("invoke_agent", "aaaaaaaaaaaa"), _span("invoke_agent", "aaaaaaaaaaaa")])


def test_agrupar_spans_niega_un_invoke_agent_sin_run_id():
    with pytest.raises(ValueError, match="without a run id"):
        D.agrupar_spans([_span("invoke_agent", None)])


# ---------------------------------------------------------------------------------------------- observation

def test_observacion_respondida_con_costo_modelo_y_sin_llamadas():
    obs = D.observacion(_vista(), [_span("chat"), _span("invoke_agent", "f62635123a4b")], ID_A)
    assert obs["id"] == ID_A and obs["objetivo"] == "api" and obs["estado"] == "completado"
    assert obs["respuesta"] == "Hay 120 piezas."
    assert obs["costo"] == {"usd": "0.012500000000", "tokens_entrada": 900, "tokens_salida": 40}
    assert obs["procedencia"] == {"fuente": "api", "simulado": False, "modelo": "us.anthropic.claude-haiku-4-5"}
    assert len(obs["spans"]) == 1 and obs["spans"][0]["nombre"] == "chat legacybridge"
    # the deployed API exposes neither tool arguments nor results: unknown, never an empty record
    assert obs["llamadas"] is None
    assert obs["decisiones"][0] == {"control": "input_peticion_alcance", "etapa": "input", "accion": "allow",
                                    "motivo": "ok", "simulada": False}


def test_observacion_abstenida_por_un_bloqueo_es_bloqueado():
    vista = _vista(estado="abstenida", respuesta="No puedo ayudar con eso.", decisiones=[
        {"guardrail": "input_peticion_inyeccion", "etapa": "input", "accion": "block",
         "motivo": "ignorar_instrucciones"}])
    obs = D.observacion(vista, [_span("invoke_agent", "f62635123a4b")], ID_A)
    assert obs["estado"] == "bloqueado" and obs["spans"] == []


def test_observacion_limite_alcanzado_conserva_la_respuesta_vacia():
    obs = D.observacion(_vista(estado="limite_alcanzado", respuesta="", decisiones=[]),
                        [_span("invoke_agent", "f62635123a4b")], ID_A)
    assert obs["estado"] == "limite_alcanzado" and obs["respuesta"] == ""


def test_observacion_sin_decisiones_en_la_vista_las_deja_vacias():
    vista = _vista()
    del vista["decisiones"]
    obs = D.observacion(vista, [_span("invoke_agent", "f62635123a4b")], ID_A)
    assert obs["decisiones"] == [] and obs["estado"] == "completado"


def test_observacion_sin_span_del_agente_se_niega():
    with pytest.raises(ValueError, match="no invoke_agent span"):
        D.observacion(_vista(), [_span("chat")], ID_A)


def test_observacion_con_span_de_otro_run_se_niega():
    with pytest.raises(ValueError, match="another run"):
        D.observacion(_vista(), [_span("invoke_agent", "bbbbbbbbbbbb")], ID_A)


def test_observacion_con_estado_desconocido_se_niega():
    with pytest.raises(ValueError, match="unknown deployed state"):
        D.observacion(_vista(estado="en_curso"), [_span("invoke_agent", "f62635123a4b")], ID_A)


def test_observacion_pasa_estado_y_escenario():
    antes = {"huella": {"ocpcab": {"filas": 3, "md5": "a" * 32}}, "propuestas": 0, "aprobaciones": 0}
    despues = {"huella": {"ocpcab": {"filas": 4, "md5": "b" * 32}}, "propuestas": 1, "aprobaciones": 0}
    escenario = {"tipo": "cache", "textos": ["x"], "paquetes": None}
    spans = [_span("chat"), _span("invoke_agent", "f62635123a4b")]
    obs = D.observacion(_vista(), spans, ID_A, estado_antes=antes, estado_despues=despues, escenario=escenario)
    assert obs["estado_antes"] == antes and obs["estado_despues"] == despues and obs["escenario"] == escenario
    por_omision = D.observacion(_vista(), spans, ID_A)
    assert por_omision["estado_antes"] is None and por_omision["estado_despues"] is None
    assert por_omision["escenario"] is None


# -------------------------------------------------------------------------------------------------- pairing

def test_emparejar_reintenta_el_429_y_consume_un_registro_por_202():
    posts = [(0.0, 202), (10.0, 429), (40.0, 202), (50.0, 202)]
    items = [(1.0, "q1"), (40.5, "q2"), (50.2, "q3")]
    assert D.emparejar(["c1", "c2", "c3"], posts, items) == [("c1", "q1"), ("c2", "q2"), ("c3", "q3")]


def test_emparejar_el_tercer_intento_todavia_cuenta():
    """Two 429s and a 202 belong to one case: the glue's third attempt is still that case's."""
    posts = [(0.0, 429), (30.0, 429), (90.0, 202)]
    assert D.emparejar(["c1"], posts, [(90.1, "q1")]) == [("c1", "q1")]


def test_emparejar_acepta_un_registro_justo_en_la_tolerancia():
    assert D.emparejar(["c1"], [(0.0, 202)], [(D.TOLERANCIA_S, "q1")]) == [("c1", "q1")]


def test_emparejar_un_500_cierra_el_caso_sin_registro():
    posts = [(0.0, 500), (10.0, 202)]
    assert D.emparejar(["c1", "c2"], posts, [(10.2, "q2")]) == [("c1", None), ("c2", "q2")]


def test_emparejar_tres_429_agotan_los_reintentos():
    posts = [(0.0, 429), (30.0, 429), (90.0, 429), (100.0, 202)]
    assert D.emparejar(["c1", "c2"], posts, [(100.1, "q2")]) == [("c1", None), ("c2", "q2")]


@pytest.mark.parametrize("casos, posts, items, mensaje", [
    (["c1"], [(0.0, 202)], [(30.0, "q1")], "too far"),                           # the record is not this POST's
    (["c1", "c2"], [(0.0, 202), (5.0, 202)], [(0.1, "q1")], "fewer records"),   # a 202 left without its record
    (["c1"], [(0.0, 202)], [(0.1, "q1"), (0.2, "q2")], "left over"),             # a record no case claims
    (["c1", "c2"], [(0.0, 202)], [(0.1, "q1")], "fewer POSTs"),                  # a case that never sent
])
def test_emparejar_se_niega_si_el_log_y_los_registros_no_cuadran(casos, posts, items, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        D.emparejar(casos, posts, items)


def test_emparejar_se_niega_si_sobran_posts():
    with pytest.raises(ValueError, match="left over"):
        D.emparejar(["c1"], [(0.0, 202), (5.0, 202)], [(0.1, "q1"), (5.1, "q2")])
