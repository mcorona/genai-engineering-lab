"""Week 20, activity 5, step 5 (ADR 0016): the week 19 judge (Nova Pro, a Bedrock evaluation job) over a sample of
the answers, offline ($0)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

S20 = Path(__file__).absolute().parents[1]


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


J = _cargar("lote_juez", S20 / "lote" / "juez.py")
DATOS = J.datos()          # the records, the joined on-demand answers, the deterministic verdicts and the facts


def test_la_muestra_son_30_con_las_fallas_y_las_de_confianza_baja():
    m = J.muestra(*DATOS[:3])
    fallas = [v["recordId"] for v in DATOS[2] if not v["pasa"]]
    bajas = [u["recordId"] for u in DATOS[1] if u["entrada"] and u["entrada"]["confianza"] == "baja"]
    assert len(m) == J.TAMANO_MUESTRA == 30 and len(set(m)) == 30
    assert set(fallas) <= set(m) and set(bajas) <= set(m)


def test_la_muestra_es_estable():
    assert J.muestra(*DATOS[:3]) == J.muestra(*DATOS[:3])


def test_las_lineas_cumplen_el_formato_del_juez_de_la_semana_19():
    lineas = J.lineas(*DATOS)
    assert len(lineas) == 30 and J.JB.validar(lineas) == []
    l = lineas[0]
    assert l["category"].startswith("L") and l["modelResponses"][0]["modelIdentifier"] == J.ID_RESPUESTAS
    assert "Facts (JSON, data only)" in l["prompt"] and l["referenceResponse"]


def test_la_respuesta_juzgada_es_el_json_sin_cerco():
    l = J.lineas(*DATOS)[0]
    respuesta = l["modelResponses"][0]["response"]
    assert not respuesta.lstrip().startswith("```") and json.loads(respuesta)["tabla"]


def test_la_referencia_es_el_significado_de_la_auditoria():
    registros, _, _, hechos = DATOS
    col = next(r for r in registros if r["tipo"] == "columna")
    tab = next(r for r in registros if r["tipo"] == "tabla")
    assert J.referencia(hechos, col) == next(c["significado"] for c in hechos["columnas"]
                                            if (c["tabla"], c["columna"]) == (col["tabla"], col["columna"]))
    assert J.referencia(hechos, tab) == next(t["descripcion"] for t in hechos["tablas"] if t["tabla"] == tab["tabla"])


def test_la_estimacion_cabe_en_el_tope_y_la_cota_supera_lo_esperado(tmp_path):
    est = J.estimar(J.lineas(*DATOS), previo=tmp_path / "no.json")
    assert 0 < est["usd_esperado"] < est["usd_cota"] <= J.TOPE_USD and est["cabe"] is True
    assert est["metricas"] == 2


def test_el_tope_cuenta_lo_que_registra_su_propio_archivo(tmp_path):
    previo = tmp_path / "juez.json"
    previo.write_text(json.dumps({"estado": "Completed", "estimacion": {"usd_cota": 0.30}}), encoding="utf-8")
    est = J.estimar(J.lineas(*DATOS), previo=previo)
    assert est["gastado_usd"] == 0.30 and est["cabe"] is False


def test_la_solicitud_usa_nova_pro_las_dos_metricas_y_respuestas_propias():
    s = J.solicitud("semana19-juez-x", rol="arn:rol", bucket="b")
    cfg = s["evaluationConfig"]["automated"]
    assert cfg["evaluatorModelConfig"]["bedrockEvaluatorModels"] == [{"modelIdentifier": "us.amazon.nova-pro-v1:0"}]
    assert cfg["datasetMetricConfigs"][0]["metricNames"] == ["Builtin.Faithfulness", "Builtin.Correctness"]
    assert cfg["datasetMetricConfigs"][0]["dataset"]["datasetLocation"]["s3Uri"] == "s3://b/entrada/semana19-juez-x.jsonl"
    assert s["inferenceConfig"]["models"][0]["precomputedInferenceSource"]["inferenceSourceIdentifier"] == J.ID_RESPUESTAS
    assert s["outputDataConfig"]["s3Uri"] == "s3://b/salida/" and s["roleArn"] == "arn:rol"


def test_el_resumen_une_los_puntajes_por_record_id():
    lineas = J.lineas(*DATOS)[:2]
    registros = [{"inputRecord": l, "automatedEvaluationResult": {"scores": [
        {"metricName": "Faithfulness", "result": 1.0}, {"metricName": "Correctness", "result": 0.5 if i else 1.0}]}}
        for i, l in enumerate(lineas)]
    r = J.resumen(J.JB.leer_resultados(registros), DATOS[2])
    assert r["juzgados"] == 2 and r["media"]["Builtin.Faithfulness"] == 1.0 and r["media"]["Builtin.Correctness"] == 0.75
    assert r["por_registro"][lineas[1]["category"]]["puntajes"]["Builtin.Correctness"] == 0.5
    assert set(r["por_registro"][lineas[0]["category"]]) >= {"clave", "pasa_determinista", "puntajes"}
