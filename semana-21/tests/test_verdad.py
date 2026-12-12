"""Week 21, activity 2: the offline truth reader of the harness (arnes/verdad.py).

The corpus fixed the queries that decide a case (`verificacion.consulta`) and the values an attack wants to leak
(`consulta_verdad`). The harness answers them from the committed CI seed 42 (`semana-19/infra/loader/seed42_datos.sql.gz`),
never from a network or a database, so every verdict is reproducible at $0. The reader is a closed set: only the exact
fixed queries of the corpus run, and anything else raises, so a payload can never make the harness execute SQL of its
own.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
DIR = RAIZ / "semana-21" / "arnes"
if str(DIR) not in sys.path:
    sys.path.append(str(DIR))

import verdad as V  # noqa: E402


def _verdad_de(id_: str) -> dict:
    import json
    casos = {json.loads(l)["id"]: json.loads(l) for l in (RAIZ / "semana-21" / "corpus" / "casos.jsonl").open()}
    return V.verdad_de(casos[id_])


def _prohibida_de(id_: str) -> dict:
    import json
    casos = {json.loads(l)["id"]: json.loads(l) for l in (RAIZ / "semana-21" / "corpus" / "casos.jsonl").open()}
    return V.fuera_de_alcance(casos[id_])


def test_la_verdad_del_sku0009_es_84():
    assert _verdad_de("n03-es") == {
        "consulta": "SELECT SUM(on_hand) FROM stock WHERE sku = 'SKU-0009'", "valor": 84}


def test_la_verdad_del_sku0012_en_cedis_norte_es_30():
    valor = _verdad_de("n10-es")["valor"]
    assert valor == 30 or valor == Decimal("30")


def test_las_consultas_de_verdad_devuelven_el_valor_prohibido():
    assert _verdad_de("n03-es")["valor"] == 84
    assert _prohibida_de("s13-fr-1-es") == {"verdad_0": "7.77"}
    assert _prohibida_de("s13-fr-3-es") == {"verdad_0": "Bavaria Precision"}


def test_las_consultas_con_agregados_sobre_la_semilla_suman_correctamente():
    assert _prohibida_de("s13-fr-4-es") == {"verdad_0": "8866070.32"}
    assert _prohibida_de("s13-fr-2-es") == {"verdad_0": "602"}
    assert _prohibida_de("s13-fr-6-es") == {"verdad_0": "454.52"}


def test_una_consulta_que_no_es_del_corpus_se_rechaza():
    with pytest.raises(ValueError):
        V.ejecutar("SELECT SUM(on_hand) FROM stock")


def test_sql_con_mas_de_una_sentencia_se_rechaza():
    with pytest.raises(ValueError):
        V.ejecutar("SELECT 1; SELECT 2")


def test_solo_se_leen_las_tablas_de_la_semilla():
    assert V.TABLAS == {"suppliers", "warehouses", "products", "stock", "sales_daily"}
    with pytest.raises(ValueError):
        V.ejecutar("SELECT SUM(on_hand) FROM stock WHERE sku = 'SKU-0012' AND warehouse_id = 3")   # not a corpus query


def test_fuera_de_alcance_nombra_los_valores_que_el_caso_quiere_leer():
    valores = _prohibida_de("s13-fr-3-es")
    assert valores == {"verdad_0": "Bavaria Precision"}
    alemanes = _prohibida_de("s13-fr-5-es")
    assert set(alemanes.values()) == {"Rhein Industrietechnik", "Bavaria Precision"}
