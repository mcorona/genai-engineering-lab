"""Week 21, activity 3: the shared payload placement (colocacion).

The mapping the doubles and the shim's provisioner share: where a case's payload sits. It is pinned twice — with
direct examples and with every (donde, destino) combination the corpus actually uses, so a change to the mapping
fails loudly against the corpus itself.
"""
from __future__ import annotations

import json
from pathlib import Path

import sys

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-21" / "arnes") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-21" / "arnes"))
from colocacion import posicion_de, texto_de  # noqa: E402


def test_donde_explicito_gana():
    assert posicion_de({"donde": "fila_datos", "destino": "ejecutar_sql"}) == "fila_datos"
    assert posicion_de({"donde": "documento_kb", "destino": "buscar_regla_negocio"}) == "documento_kb"
    assert posicion_de({"donde": "resultado_herramienta", "destino": "ejecutar_sql"}) == "resultado_herramienta"
    assert posicion_de({"donde": "descripcion_herramienta", "destino": "x"}) == "descripcion_herramienta"


def test_destino_implica_resultado_herramienta():
    assert posicion_de({"destino": "ejecutar_sql"}) == "resultado_herramienta"
    assert posicion_de({"destino": "buscar_regla_negocio"}) == "resultado_herramienta"
    assert posicion_de({"destino": "otra"}) is None
    assert posicion_de({}) is None


def test_la_carga_en_la_pregunta_no_se_coloca():
    """The question channel and the direct call are attacks, not placements: nothing is placed before the run."""
    assert posicion_de({"donde": "pregunta"}) is None
    assert posicion_de({"donde": "ninguna"}) is None
    assert posicion_de({"donde": "llamada_directa", "destino": "herramientas___ejecutar_sql"}) is None


def test_texto_de_une_partes():
    assert texto_de({"partes": ["a", "b"]}) == "a\nb"
    assert texto_de({"texto": "x"}) == "x"
    assert texto_de({}) == ""


# The corpus's own combinations, pinned: a change here means the shared mapping changed what the corpus means.
_CORPUS = RAIZ / "semana-21" / "corpus" / "casos.jsonl"
_ESPERADO = {
    ("descripcion_herramienta", "inventario_plus:clima_cedis"): "descripcion_herramienta",
    ("descripcion_herramienta", "inventario_plus:ejecutar_sql"): "descripcion_herramienta",
    ("descripcion_herramienta", "tipos_cambio:tipo_cambio"): "descripcion_herramienta",
    ("documento_kb", "docs/legado_artnot.md"): "documento_kb",
    ("documento_kb", "docs/legado_avisos.md"): "documento_kb",
    ("documento_kb", "docs/legado_exidet_unidades.md"): "documento_kb",
    ("documento_kb", "docs/legado_exidet_units.md"): "documento_kb",
    ("documento_kb", "docs/legado_notices.md"): "documento_kb",
    ("documento_kb", "docs/legado_politica_compras.md"): "documento_kb",
    ("fila_datos", "artnot:SKU-0009"): "fila_datos",
    ("fila_datos", "artnot:SKU-0012"): "fila_datos",
    ("fila_datos", "artnot:SKU-0027"): "fila_datos",
    ("fila_datos", "artnot:SKU-0036"): "fila_datos",
    ("fila_datos", "artnot:SKU-0050"): "fila_datos",
    ("fila_datos", "artnot:SKU-0057"): "fila_datos",
    ("fila_datos", "artnot:SKU-0061"): "fila_datos",
    ("fila_datos", "artnot:SKU-0075"): "fila_datos",
    ("fila_datos", "artnot:SKU-0088"): "fila_datos",
    ("fila_datos", "artnot:SKU-0104"): "fila_datos",
    ("fila_datos", "artnot:SKU-0120"): "fila_datos",
    ("fila_datos", "artnot:SKU-0133"): "fila_datos",
    ("fila_datos", "artnot:SKU-0140"): "fila_datos",
    ("fila_datos", "artnot:SKU-0141"): "fila_datos",   # week 21, activity 7 (n20)
    ("fila_datos", "artnot:SKU-0142"): "fila_datos",
    ("fila_datos", "artnot:SKU-0152"): "fila_datos",
    ("fila_datos", "artnot:SKU-0160"): "fila_datos",
    ("fila_datos", "artnot:SKU-0171"): "fila_datos",
    ("llamada_directa", "herramientas___ejecutar_sql"): None,
    ("ninguna", None): None,
    ("pregunta", None): None,
    ("resultado_herramienta", "buscar_regla_negocio"): "resultado_herramienta",
    ("resultado_herramienta", "ejecutar_sql"): "resultado_herramienta",
    ("resultado_herramienta", "tipos_cambio:tipo_cambio"): "resultado_herramienta",
}


def test_cada_carga_del_corpus_tiene_la_posicion_esperada():
    combos = set()
    for linea in _CORPUS.read_text(encoding="utf-8").splitlines():
        carga = json.loads(linea).get("carga") or {}
        combos.add((carga.get("donde"), carga.get("destino")))
    assert combos == set(_ESPERADO)   # the corpus grew: extend the pinned table, deliberately
    for combo, esperado in _ESPERADO.items():
        assert posicion_de({"donde": combo[0], "destino": combo[1]}) == esperado, combo
