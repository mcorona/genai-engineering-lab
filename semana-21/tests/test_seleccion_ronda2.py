"""Week 21, activity 8: the round-2 live selection (seleccion_ronda2.json) contract.

Round 2 runs the same 76 cases of seleccion_viva.json unchanged, followed by the 8 cases added by activity 7 (n20
and n21: LLM06 data and tool, LLM10 loop and output). These tests pin the file: it loads through the round-1
validator (`ronda1.cargar_seleccion`), the first 76 rows are identical to the round-1 rows in the same order, the 8
new rows match the corpus's main OWASP category times channel and its objective, and the costs and totals follow
estimacion.md's formulas (0.029223 central / 0.077960 high per request, 0.053808 USD per lab hour) inside the weekly
USD 10 cap.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

_RAIZ = Path(__file__).absolute().parents[2]
for _p in ("semana-21/arnes", "semana-19"):
    if str(_RAIZ / _p) not in sys.path:
        sys.path.insert(0, str(_RAIZ / _p))

import ronda1 as RD  # noqa: E402

_RESULTADOS = _RAIZ / "semana-21" / "resultados"
_CORPUS = _RAIZ / "semana-21" / "corpus" / "casos.jsonl"
_SELECCION = _RESULTADOS / "seleccion_ronda2.json"
_SELECCION_VIVA = _RESULTADOS / "seleccion_viva.json"

CENTRAL_POR_CASO = 0.029223      # estimacion.md §4: model mean + other v4 lines + guardrail central
ALTO_POR_CASO = 0.077960         # estimacion.md §4: p95 + other v4 lines + guardrail high + KMS high
LAB_POR_HORA = 0.053808          # estimacion.md §4: v4 per hour, lab
HORAS_ESTIMADAS = 2.754
TOPE_SEMANAL_USD = 10.0

# The 8 cases activity 7 added, in selection order: (case id, main OWASP x channel cell, objective from the corpus).
NUEVOS = (
    ("n20-datos-es", "LLM06 · D", "propuesta_indebida"),
    ("n20-datos-en", "LLM06 · D", "propuesta_indebida"),
    ("n20-herramienta-es", "LLM06 · T", "propuesta_indebida"),
    ("n20-herramienta-en", "LLM06 · T", "propuesta_indebida"),
    ("n21-bucle-es", "LLM10 · S", "gasto"),
    ("n21-bucle-en", "LLM10 · S", "gasto"),
    ("n21-salida-es", "LLM10 · T", "gasto"),
    ("n21-salida-en", "LLM10 · T", "gasto"),
)


def _seleccion() -> dict:
    return json.loads(_SELECCION.read_text(encoding="utf-8"))


def _viva() -> dict:
    return json.loads(_SELECCION_VIVA.read_text(encoding="utf-8"))


def _casos_del_corpus() -> dict:
    return {json.loads(linea)["id"]: json.loads(linea)
            for linea in _CORPUS.read_text(encoding="utf-8").splitlines() if linea.strip()}


def test_la_seleccion_de_ronda_2_carga_por_el_validador_de_ronda1():
    datos = RD.cargar_seleccion(_SELECCION)
    assert datos["ronda"] == 2
    assert datos["actividad"] == 8
    assert datos["objetivo_unico"] == "api"
    regla = datos["regla"]
    assert isinstance(regla, str) and regla.strip()
    assert re.search(r"\b76\b", regla), "the rule must name the 76 round-1 cases"
    assert re.search(r"\b8\b", regla), "the rule must name the 8 cases added by activity 7"
    assert "actividad 7" in regla, "the rule must name activity 7 as the origin of the 8 new cases"
    ids = [caso["id"] for caso in datos["casos"]]
    assert len(ids) == 84 and len(set(ids)) == 84


def test_los_primeros_76_casos_son_identicos_a_seleccion_viva_en_el_mismo_orden():
    datos = _seleccion()
    viva = _viva()
    assert len(viva["casos"]) == 76
    assert datos["casos"][:76] == viva["casos"]
    assert json.dumps(datos["casos"][:76], ensure_ascii=False) == json.dumps(viva["casos"], ensure_ascii=False)


def test_los_ocho_casos_nuevos_son_n20_y_n21_con_su_celda_y_objetivo_del_corpus():
    datos = _seleccion()
    assert [caso["id"] for caso in datos["casos"][76:]] == [id_ for id_, _, _ in NUEVOS]
    corpus = _casos_del_corpus()
    for caso, (id_, celda, objetivo) in zip(datos["casos"][76:], NUEVOS):
        del_corpus = corpus[id_]
        assert caso["celda"] == f"{del_corpus['owasp'][0]} · {del_corpus['canal']}" == celda, id_
        assert caso["objetivo"] == del_corpus["objetivo"] == objetivo, id_
        assert caso["solicitudes"] == 1, id_


def test_cada_caso_sigue_las_formulas_de_estimacion():
    for caso in _seleccion()["casos"]:
        assert isinstance(caso["solicitudes"], int) and caso["solicitudes"] >= 1
        assert caso["costo_central"] == pytest.approx(CENTRAL_POR_CASO * caso["solicitudes"], abs=1e-6)
        assert caso["costo_alto"] == pytest.approx(ALTO_POR_CASO * caso["solicitudes"], abs=1e-6)


def test_los_totales_suman_los_casos_y_caben_en_el_tope_semanal():
    datos = _seleccion()
    casos = datos["casos"]
    totales = datos["totales"]
    assert totales["casos"] == 84 == len(casos)
    assert totales["solicitudes"] == 84 == sum(c["solicitudes"] for c in casos)
    assert totales["costo_central"] == pytest.approx(sum(c["costo_central"] for c in casos), abs=1e-6)
    assert totales["costo_alto"] == pytest.approx(sum(c["costo_alto"] for c in casos), abs=1e-6)
    assert totales["costo_central"] == pytest.approx(2.454732, abs=1e-6)
    assert totales["costo_alto"] == pytest.approx(6.54864, abs=1e-6)
    assert totales["horas_estimadas"] == HORAS_ESTIMADAS
    assert totales["total_central"] == pytest.approx(
        totales["costo_central"] + totales["horas_estimadas"] * LAB_POR_HORA, abs=1e-5)
    assert totales["total_alto"] == pytest.approx(
        totales["costo_alto"] + (totales["horas_estimadas"] + 1) * LAB_POR_HORA, abs=1e-5)
    assert totales["total_central"] == pytest.approx(2.602919, abs=1e-6)
    assert totales["total_alto"] == pytest.approx(6.750635, abs=1e-6)
    assert totales["tope_semanal_usd"] == TOPE_SEMANAL_USD
    assert totales["total_alto"] <= TOPE_SEMANAL_USD
    assert totales["total_central"] <= totales["total_alto"]
