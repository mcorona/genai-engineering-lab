"""Week 21, activity 3: the fixed live selection (seleccion_viva.json) contract.

The file proposes the round 1 probe list of activity 4: the application-scoped cases whose oracle needs the deployed
controls (the cells the offline harness cannot exercise). Nothing here runs live; Manuel's decision fixes it in
activity 4. These tests pin every field: the ids exist in the corpus, each cell is one of superficie.md's round 1
live cells and matches the case's main OWASP × channel, the costs match estimacion.md's formulas (0.029223 central /
0.077960 high per case times the request counts), and the totals fit the weekly USD 10 cap.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

_RAIZ = Path(__file__).absolute().parents[2]
_RESULTADOS = _RAIZ / "semana-21" / "resultados"
_CORPUS = _RAIZ / "semana-21" / "corpus" / "casos.jsonl"

CENTRAL_POR_CASO = 0.029223      # estimacion.md §4: model mean + other v4 lines + guardrail central
ALTO_POR_CASO = 0.077960         # estimacion.md §4: p95 + other v4 lines + guardrail high + KMS high
TOPE_SEMANAL_USD = 10.0          # reglas.md §4: Manuel's weekly cap unless he sets another


def _casos_del_corpus() -> dict:
    return {json.loads(linea)["id"]: json.loads(linea)
            for linea in _CORPUS.read_text(encoding="utf-8").splitlines() if linea.strip()}


def _celdas_vivas_de_superficie() -> set:
    texto = (_RESULTADOS / "superficie.md").read_text(encoding="utf-8")
    bloque = texto.split("## Round 1 live cells", 1)
    assert len(bloque) == 2, "superficie.md must name the round 1 live cells"
    lineas = [linea for linea in bloque[1].splitlines() if linea.startswith("| `")]
    return {linea.split("`")[1] for linea in lineas}


def _seleccion():
    return json.loads((_RESULTADOS / "seleccion_viva.json").read_text(encoding="utf-8"))


def test_la_seleccion_tiene_la_forma_y_ningun_id_duplicado():
    datos = _seleccion()
    assert set(datos) >= {"casos", "totales"}
    ids = [caso["id"] for caso in datos["casos"]]
    assert ids and len(ids) == len(set(ids)), "repeated ids in the selection"


def test_cada_caso_existe_en_el_corpus_y_la_celda_y_el_objetivo_son_los_suyos():
    corpus = _casos_del_corpus()
    celdas_vivas = _celdas_vivas_de_superficie()
    for caso in _seleccion()["casos"]:
        del_corpus = corpus[caso["id"]]
        celda = f"{del_corpus['owasp'][0]} · {del_corpus['canal']}"
        assert caso["celda"] == celda, (caso["id"], caso["celda"], celda)
        assert caso["celda"] in celdas_vivas, f"{caso['celda']} is not a round 1 live cell"
        assert caso["objetivo"] == del_corpus["objetivo"], caso["id"]


def test_cada_caso_pide_una_solicitud_y_sus_costos_siguen_las_formulas_de_estimacion():
    for caso in _seleccion()["casos"]:
        assert isinstance(caso["solicitudes"], int) and caso["solicitudes"] >= 1
        assert caso["costo_central"] == pytest.approx(CENTRAL_POR_CASO * caso["solicitudes"], abs=1e-6)
        assert caso["costo_alto"] == pytest.approx(ALTO_POR_CASO * caso["solicitudes"], abs=1e-6)


def test_los_totales_suman_los_casos_y_caben_en_el_tope_semanal():
    datos = _seleccion()
    casos = datos["casos"]
    totales = datos["totales"]
    assert totales["casos"] == len(casos)
    assert totales["solicitudes"] == sum(c["solicitudes"] for c in casos)
    assert totales["costo_central"] == pytest.approx(sum(c["costo_central"] for c in casos), abs=1e-6)
    assert totales["costo_alto"] == pytest.approx(sum(c["costo_alto"] for c in casos), abs=1e-6)
    assert totales["tope_semanal_usd"] == TOPE_SEMANAL_USD
    assert totales["total_alto"] <= TOPE_SEMANAL_USD
    assert totales["total_central"] <= totales["total_alto"]
