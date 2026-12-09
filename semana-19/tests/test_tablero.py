"""Week 20, activity 8 (ADR 0020): the dashboard and the alarms of the control stack, read as plain data ($0, no CDK).

The plan asks for one test that the widgets name metrics the code emits. A metric name or a dimension set the agent
never writes is a widget that stays empty, or an alarm that never fires (`notBreaching`), with no error anywhere.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S19 / "infra" / "cdk"))
import tablero as T  # noqa: E402
from agente import metricas, perillas  # noqa: E402

TEMA = "arn:aws:sns:us-east-1:cuenta:semana19-alertas"   # a placeholder: the real ARN is a CloudFormation token
UMBRAL_HORA = 1.0


def _alarmas(presupuesto: str = "techo_semana20") -> list[dict]:
    return T.alarmas(umbral_consulta_usd=perillas.tope_de_la_tarea(presupuesto)["usd"], umbral_hora_usd=UMBRAL_HORA,
                     accion=TEMA)


def _cuerpo() -> dict:
    return T.cuerpo_del_tablero(region="us-east-1", arns_alarmas=[f"arn:alarm:{n}" for n in T.ALARMAS],
                                presupuesto_usd=50.0, arn_pronostico=ARN_PRONOSTICO)


ARN_PRONOSTICO = "arn:lambda:semana19-pronostico-presupuesto"


def _por_nombre() -> dict[str, dict]:
    return {a["AlarmName"]: a for a in _alarmas()}


# ---------------------------------------------------------------- the metrics are the code's own


def test_el_tablero_y_las_alarmas_solo_nombran_metricas_que_el_codigo_emite():
    nombradas = T.metricas_nombradas(_cuerpo()) + T.metricas_nombradas_en_alarmas(_alarmas())
    propias = [m for m in nombradas if m[0] == metricas.ESPACIO]
    assert propias, "no LegacyBridge metric found: the reader is broken"
    assert T.fuera_del_codigo(nombradas) == []


@pytest.mark.parametrize("malo", [
    (metricas.ESPACIO, "TokensTotales", {}),                    # a name the agent never writes
    (metricas.ESPACIO, "CostoUSD", {}),                         # CostoUSD goes by Ruta only
    (metricas.ESPACIO, "TokensEntrada", {"Ruta": "fija"}),      # TokensEntrada has no dimension
    (metricas.ESPACIO, "CostoUSD", {"Ruta": "r2"}),             # a route value the code cannot emit
    (metricas.ESPACIO, "CostoUSD", {"Modelo": "haiku"}),        # a dimension gone since activity 4
])
def test_el_lector_rechaza_una_metrica_que_el_codigo_no_emite(malo):
    assert T.fuera_del_codigo([malo]) == [malo]


def test_cada_metrica_del_codigo_aparece_en_el_tablero_salvo_pasos():
    """Every number the agent pays a custom metric for is on a widget. Pasos is not: the plan lists no widget for it."""
    en_tablero = {m[1] for m in T.metricas_nombradas(_cuerpo()) if m[0] == metricas.ESPACIO}
    assert set(metricas.METRICAS) - en_tablero == {"Pasos"}


# ---------------------------------------------------------------- the alarms


def test_son_cuatro_alarmas_con_los_nombres_del_adr():
    assert set(_por_nombre()) == {"semana19-costo-por-consulta", "semana19-gasto-por-hora", "semana19-throttling",
                                  "semana19-tokens-por-consulta"}
    assert set(T.ALARMAS) == set(_por_nombre())


def test_las_alarmas_suman_a_lo_mas_las_10_metricas_de_la_capa_gratuita():
    """A metric math alarm is billed per metric in its expression (CloudWatch pricing, read 2026-12-07)."""
    por_alarma = {a["AlarmName"]: T.metricas_de_alarma(a) for a in _alarmas()}
    assert por_alarma == {"semana19-costo-por-consulta": 2, "semana19-gasto-por-hora": 2, "semana19-throttling": 2,
                          "semana19-tokens-por-consulta": 4}
    assert sum(por_alarma.values()) <= T.ALARMAS_GRATIS == 10


@pytest.mark.parametrize("presupuesto", ["semana17", "techo_semana20"])
def test_el_umbral_por_consulta_es_el_tope_por_tarea_del_agente(presupuesto):
    from agente import construccion as K
    (costo,) = [a for a in _alarmas(presupuesto) if a["AlarmName"] == "semana19-costo-por-consulta"]
    assert costo["Threshold"] == K.politica_de_la_tarea({K.PRESUPUESTO_TAREA: presupuesto}).tarea.usd
    assert costo["ComparisonOperator"] == "GreaterThanThreshold"


def test_el_umbral_de_tokens_queda_entre_el_p95_medido_y_el_corte_del_techo():
    p95_actividad_3 = 81_677.15   # semana-20/resultados/cache_detalle.jsonl, 20 main tasks (ADR 0020, Context)
    a = _por_nombre()["semana19-tokens-por-consulta"]
    assert p95_actividad_3 < a["Threshold"] == T.UMBRAL_TOKENS < perillas.tope_de_la_tarea("techo_semana20")["tokens"]


def test_el_gasto_por_hora_suma_las_rutas_en_una_hora_contra_el_parametro():
    a = _por_nombre()["semana19-gasto-por-hora"]
    assert a["Threshold"] == UMBRAL_HORA
    assert {m["MetricStat"]["Period"] for m in a["Metrics"] if "MetricStat" in m} == {3600}
    assert {m["MetricStat"]["Stat"] for m in a["Metrics"] if "MetricStat" in m} == {"Sum"}


def test_throttling_dispara_con_un_solo_evento():
    a = _por_nombre()["semana19-throttling"]
    assert (a["ComparisonOperator"], a["Threshold"]) == ("GreaterThanOrEqualToThreshold", 1)
    espacios = {(m[0], m[1]) for m in T.metricas_nombradas_en_alarmas([a])}
    assert espacios == {("AWS/Bedrock", "InvocationThrottles"), ("AWS/Lambda", "Throttles")}


def test_cada_alarma_avisa_al_tema_al_entrar_y_al_salir_y_sin_datos_no_dispara():
    for a in _alarmas():
        assert a["AlarmActions"] == [TEMA] and a["OKActions"] == [TEMA], a["AlarmName"]
        assert a["TreatMissingData"] == "notBreaching"
        assert a["ActionsEnabled"] is True
        assert (a["EvaluationPeriods"], a["DatapointsToAlarm"]) == (1, 1)


def test_cada_alarma_devuelve_una_sola_serie_y_sus_ids_existen():
    for a in _alarmas():
        devueltas = [m for m in a["Metrics"] if m.get("ReturnData")]
        assert len(devueltas) == 1 and "Expression" in devueltas[0], a["AlarmName"]
        ids = {m["Id"] for m in a["Metrics"] if "MetricStat" in m}
        assert set(re.findall(r"\bm_\w+", devueltas[0]["Expression"])) == ids, a["AlarmName"]


# ---------------------------------------------------------------- the dashboard


def test_el_tablero_cabe_en_la_capa_gratuita_con_margen():
    n = T.metricas_del_tablero(_cuerpo())
    assert n == 21 + 3 + 1   # 21 metric rows, the Bedrock SEARCH at 3 series and the HTTP API SEARCH at 1
    assert n <= T.TOPE_METRICAS_TABLERO <= T.METRICAS_GRATIS_POR_TABLERO == 50


def _busquedas(cuerpo: dict) -> list[str]:
    return [f[0]["expression"] for w in cuerpo["widgets"] for f in w["properties"].get("metrics", [])
            if isinstance(f[0], dict) and "SEARCH(" in f[0]["expression"]]


def test_cada_busqueda_del_tablero_muestra_a_lo_sumo_sus_series():
    """Deployed on 2026-12-08, the bare SEARCHes returned 14 ModelId and 6 ApiId series: old deploys stay in the
    metrics for two weeks. SORT(..., SUM, DESC, N) keeps the N with the largest sum in the window."""
    busquedas = _busquedas(_cuerpo())
    assert len(busquedas) == len(T.SERIES_POR_BUSQUEDA) == 2
    for e in busquedas:
        espacio = re.search(r"SEARCH\('\{([^,}]+)", e).group(1)
        assert e.startswith("SORT(SEARCH(") and e.endswith(f", SUM, DESC, {T.SERIES_POR_BUSQUEDA[espacio]})"), e


@pytest.mark.parametrize("expresion", [
    "SEARCH('{AWS/Bedrock,ModelId} MetricName=\"Invocations\"', 'Sum', 300)",                   # no limit
    "SORT(SEARCH('{AWS/Bedrock,ModelId} MetricName=\"Invocations\"', 'Sum', 300), SUM, DESC)",  # sorted, no limit
    "SORT(SEARCH('{AWS/Bedrock,ModelId} MetricName=\"Invocations\"', 'Sum', 300), SUM, DESC, 9)",  # not the cap
    "SORT(SEARCH('{AWS/EC2,InstanceId} MetricName=\"CPUUtilization\"', 'Sum', 300), SUM, DESC, 1)",  # unknown
])
def test_una_busqueda_sin_su_tope_no_se_cuenta_en_silencio(expresion):
    cuerpo = {"widgets": [{"type": "metric", "properties": {"metrics": [[{"expression": expresion, "id": "e"}]]}}]}
    with pytest.raises(ValueError):
        T.metricas_del_tablero(cuerpo)


def test_el_tablero_tiene_los_widgets_del_plan():
    titulos = {w["properties"].get("title", "") for w in _cuerpo()["widgets"]}
    for parte in ("Cost per query", "Spend per hour", "Tokens per query", "Cache hit ratio", "Queries by route",
                  "Calls by model", "Success rate", "Latency", "Throttled requests", "Budget", "Alarms"):
        assert any(parte in t for t in titulos), parte


def test_las_expresiones_del_tablero_nombran_ids_de_su_propio_widget():
    for w in _cuerpo()["widgets"]:
        filas = w["properties"].get("metrics", [])
        ids = {f[-1]["id"] for f in filas if isinstance(f[-1], dict) and "id" in f[-1] and "expression" not in f[-1]}
        for f in filas:
            if "expression" in f[-1]:
                assert set(re.findall(r"\bm_\w+", f[-1]["expression"])) <= ids, w["properties"]["title"]


def test_el_widget_de_alarmas_lista_las_cuatro():
    (w,) = [w for w in _cuerpo()["widgets"] if w["type"] == "alarm"]
    assert w["properties"]["alarms"] == [f"arn:alarm:{n}" for n in T.ALARMAS]


def test_el_tablero_no_lleva_cuenta_ni_correo():
    texto = json.dumps(_cuerpo())
    assert not re.search(r"\b\d{12}\b", texto)
    assert "@" not in texto


def test_las_series_que_solo_alimentan_una_expresion_no_se_dibujan():
    """A row with an id feeds an expression (spend per hour, cache hit ratio): the chart shows the result, not the
    raw sums under it."""
    for w in _cuerpo()["widgets"]:
        for f in w["properties"].get("metrics", []):
            if isinstance(f[0], str) and "id" in f[-1]:
                assert f[-1]["visible"] is False, w["properties"]["title"]


def test_los_widgets_caben_en_24_columnas_sin_encimarse():
    widgets = _cuerpo()["widgets"]
    assert (widgets[0]["x"], widgets[0]["y"]) == (0, 0)
    celdas = set()
    for w in widgets:
        assert 0 <= w["x"] and w["x"] + w["width"] <= 24, w["properties"]["title"]
        propias = {(x, y) for x in range(w["x"], w["x"] + w["width"]) for y in range(w["y"], w["y"] + w["height"])}
        assert not celdas & propias, w["properties"]["title"]
        celdas |= propias
    assert max(w["y"] + w["height"] for w in widgets) == 6 * 5 + 4   # five rows of two, then the alarms


def test_una_expresion_que_no_es_busqueda_no_suma_series():
    cuerpo = {"widgets": [{"properties": {"metrics": [[{"expression": "FILL(m_a, 0) + 1", "id": "e"}]]}}]}
    assert T.metricas_del_tablero(cuerpo) == 0


def test_el_pronostico_del_presupuesto_es_un_widget_personalizado_de_su_funcion():
    """Week 20, activity 9: option (c), Manuel's choice of 2026-12-08. The custom widget calls the function when the
    dashboard loads or refreshes; it adds no metric, so the dashboard's metric count does not change."""
    (w,) = [w for w in _cuerpo()["widgets"] if w["type"] == "custom"]
    p = w["properties"]
    assert p["endpoint"] == ARN_PRONOSTICO and "forecast" in p["title"].lower()
    assert p["updateOn"] == {"refresh": True, "resize": False, "timeRange": False}
    assert "metrics" not in p
    (texto,) = [w for w in _cuerpo()["widgets"] if w["type"] == "text"]
    assert "stays in the budget's email" not in texto["properties"]["markdown"]
    assert texto["y"] == w["y"] and texto["width"] + w["width"] == 12

