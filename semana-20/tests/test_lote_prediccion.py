"""Week 20, activity 5, step 3: the versioned prediction is the one the script builds, and it fits the caps ($0)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


P = _cargar("lote_prediccion", S20 / "lote" / "prediccion.py")
CORRER = _cargar("lote_correr_p", S20 / "lote" / "correr.py")
OD = _cargar("lote_on_demand_p", S20 / "lote" / "on_demand.py")
PRED = json.loads((S20 / "resultados" / "lote" / "prediccion.json").read_text(encoding="utf-8"))


def test_la_prediccion_versionada_es_la_que_construye_el_script():
    assert (S20 / "resultados" / "lote" / "prediccion.json").read_text(encoding="utf-8") == P.texto(P.construir())


def test_batch_cuesta_la_mitad_que_on_demand_con_los_mismos_tokens():
    m = PRED["modelo_usd"]
    assert m["lote"]["esperado"] == pytest.approx(m["on_demand"]["esperado"] / 2, abs=1e-6)
    assert m["lote"]["maximo"] == pytest.approx(m["on_demand"]["maximo"] / 2, abs=1e-6)


def test_el_rango_de_entrada_ordena_y_la_cota_de_los_topes_lo_cubre():
    t = PRED["tokens"]["entrada"]
    assert t["minimo"] < t["esperado"] < t["maximo"]
    assert PRED["modelo_usd"]["on_demand"]["maximo"] <= PRED["cota_de_los_topes_usd"]["on_demand"] <= OD.TOPE_USD
    assert PRED["modelo_usd"]["lote"]["maximo"] <= PRED["cota_de_los_topes_usd"]["lote"] <= CORRER.TOPE_USD


def test_las_horas_son_solo_las_llaves_sin_endpoints_ni_rds():
    h = PRED["horas_usd"]
    assert h["lineas"] == ["KMS, customer managed keys (prorated)"] and h["por_hora"] == pytest.approx(2 / 730, abs=1e-6)
    assert h["duracion_del_trabajo"] == "N" and PRED["s3_y_kms_requests"] == "N"
