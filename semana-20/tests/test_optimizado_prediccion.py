"""Week 20, activity 9, step 2: the optimized run's prediction (v3 per query, v4 per hour), versioned before the run
(ADR 0021 §3, §6). Offline, $0."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S20.parent / "semana-19"))


def _cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = m
    spec.loader.exec_module(m)
    return m


from costos import modelo as M  # noqa: E402

P = _cargar("optimizado_prediccion", S20 / "optimizado" / "prediccion.py")
VERSIONADA = S20 / "resultados" / "optimizado_prediccion.json"


@pytest.fixture(scope="module")
def pred():
    return P.predecir()


def test_por_consulta_es_v3_con_el_optimista_como_central(pred):
    """Activity 3 measured every call that could read reading (55 of 55): v3's optimistic scenario is the central."""
    c = pred["por_consulta"]
    cache = json.loads((S20 / "resultados" / "cache_prediccion.json").read_text(encoding="utf-8"))["escenarios"]
    assert c["version"] == "v3" and c["central"] == "optimista"
    assert c["escenarios"]["optimista"]["total"] == cache["optimista"]["total"] == 0.510544
    assert c["escenarios"]["optimista"]["con_calentamiento_usd"] == 0.565418
    assert c["escenarios"]["peor"]["con_calentamiento_usd"] == cache["peor"]["con_calentamiento_usd"]
    assert c["aciertos_actividad_3"] == {"posibles": 55, "leyeron": 55}
    assert c["real_actividad_3"]["total"] == 0.505822


def test_por_hora_v4_suma_un_endpoint_una_llave_y_el_secreto(pred):
    lab = pred["por_hora"]["lab"]
    secreto = M.cargar_precios()["secretsmanager_secreto_mes"]
    assert secreto["marca"] == "M" and secreto["valor"] == 0.40 and secreto["sku"] == "BJ3PQ9BYGU6P632F"
    assert lab["v3"] == pytest.approx(0.04189, abs=1e-6)
    assert lab["v4"] - lab["v3"] == pytest.approx(0.01 + (1 + 0.40) / M.HORAS_MES, abs=1e-6)
    assert lab["parcial"] is False
    assert pred["por_hora"]["prod"]["parcial"] is True   # RDS Multi-AZ stays N (ADR 0003)


def test_por_mes_lab_a_100_y_prod_en_los_tres_volumenes(pred):
    m = pred["por_mes"]
    lab = M.modelo(M.Parametros(perfil="lab", version="v4", consultas_dia=100))
    assert m["lab"]["100"]["total_mes_usd"] == round(lab["total_mes_usd"], 4)
    prod = [m["prod"][v]["total_mes_usd"] for v in ("10", "100", "1000")]
    assert prod == sorted(prod) and len(set(prod)) == 3
    assert all(m["prod"][v]["parcial"] for v in ("10", "100", "1000"))


def test_las_alarmas_predichas_salen_de_la_actividad_3_y_los_umbrales(pred):
    a = pred["alarmas"]
    assert a["tokens"]["umbral"] == 90_000 and a["tokens"]["maximo_actividad_3"] == {"id": "r05-en", "tokens": 117_571}
    assert a["tokens"]["predice_disparo"] is True
    assert a["costo_por_consulta"]["umbral_usd"] == 0.12 and a["costo_por_consulta"]["predice_disparo"] is False
    assert a["gasto_por_hora"]["umbral_usd"] == 1.0 and a["gasto_por_hora"]["predice_disparo"] is False


def test_umbral_lee_la_constante_sin_importar_cdk(tmp_path):
    f = tmp_path / "t.py"
    f.write_text("import aws_cdk\nUMBRAL_X = 1_234  # c\nOTRO = 'a'\n", encoding="utf-8")
    assert P.constante(f, "UMBRAL_X") == 1234
    with pytest.raises(KeyError):
        P.constante(f, "NO_ESTA")


def test_la_prediccion_versionada_no_cambia(pred):
    """Committed before the live run; the report compares against it and never rewrites it."""
    assert json.loads(VERSIONADA.read_text(encoding="utf-8")) == pred
