"""Week 20, activity 5, step 6 (ADR 0016): the per-record detail and the enriched dictionary for review, offline ($0)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

S20 = Path(__file__).absolute().parents[1]
RES = S20 / "resultados"


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


P = _cargar("lote_publicar", S20 / "lote" / "publicar.py")
D = P.datos()


# ---------------------------------------------------------------- batch_detalle.jsonl

def test_el_detalle_tiene_una_linea_por_registro_en_su_orden():
    lineas = P.detalle(D)
    assert len(lineas) == 101 and [l["recordId"] for l in lineas] == [r["recordId"] for r in D["registros"]]


def test_el_detalle_del_on_demand_suma_lo_medido():
    lineas = P.detalle(D)
    od = [l["on_demand"] for l in lineas]
    assert sum(x["tokens_entrada"] for x in od) == 67_719 and sum(x["tokens_salida"] for x in od) == 24_761
    assert round(sum(x["usd"] for x in od), 6) == 0.210676
    assert all(x["intentos"] == 1 and x["falla"] is None for x in od)


def test_el_detalle_lleva_el_veredicto_y_el_juez_donde_lo_hay():
    lineas = P.detalle(D)
    assert sum(l["determinista"]["pasa"] for l in lineas) == 98
    juzgados = [l for l in lineas if l["juez"]]
    assert len(juzgados) == 30 and all(set(l["juez"]) == {"Builtin.Faithfulness", "Builtin.Correctness"} for l in juzgados)


def test_el_lado_batch_queda_pendiente_y_no_en_cero():
    assert all(l["lote"] == {"estado": "pendiente", "motivo": P.MOTIVO_LOTE} for l in P.detalle(D))


def test_el_detalle_versionado_es_el_que_se_construye():
    assert (RES / "batch_detalle.jsonl").read_text(encoding="utf-8") == P.jsonl(P.detalle(D))


# ---------------------------------------------------------------- diccionario_enriquecido/

def test_el_diccionario_cubre_las_46_columnas_y_las_9_tablas():
    d = P.diccionario(D)
    assert len(d["columnas"]) == 46 and len(d["tablas"]) == 9
    assert all(set(c["respuestas"]) == {"es", "en"} for c in d["columnas"])
    assert d["estado"] == "para revisión de Manuel; no cargado en la KB ni en el loader"


def test_el_diccionario_marca_lo_que_necesita_revision():
    d = P.diccionario(D)
    marcadas = {(c["tabla"], c["columna"]) for c in d["columnas"] if c["revisar"]}
    assert {("prvcto", "cto_id"), ("prvcto", "cto_crg")} <= marcadas
    cto_id = next(c for c in d["columnas"] if (c["tabla"], c["columna"]) == ("prvcto", "cto_id"))
    assert any("pii" in m for m in cto_id["revisar"]) and cto_id["auditoria"]["datos_personales"] is False


def test_una_columna_sin_observaciones_no_se_marca():
    d = P.diccionario(D)
    limpia = next(c for c in d["columnas"] if not c["revisar"])
    assert all(r["confianza"] != "baja" for r in limpia["respuestas"].values())


def test_el_diccionario_versionado_es_el_que_se_construye():
    d = P.diccionario(D)
    assert json.loads((RES / "diccionario_enriquecido" / "diccionario.json").read_text(encoding="utf-8")) == d
    assert (RES / "diccionario_enriquecido" / "diccionario.md").read_text(encoding="utf-8") == P.markdown(d)


def test_el_readme_dice_que_no_se_carga_sin_ok():
    texto = (RES / "diccionario_enriquecido" / "README.md").read_text(encoding="utf-8")
    assert "not loaded" in texto and "Manuel" in texto


def test_la_nota_del_juez_acompana_cada_puntaje_menor_a_uno():
    d = P.diccionario(D)
    col = next(c for c in d["columnas"] if (c["tabla"], c["columna"]) == ("artnot", "not_txt"))
    assert "artifact" in col["nota_del_juez"]["en"] and col["nota_del_juez"]["en"].startswith("The candidate")
    limpia = next(c for c in d["columnas"] if not c["revisar"])
    assert limpia["nota_del_juez"] == {"es": None, "en": None}
    md = P.markdown(d)
    assert "### Judge's notes" in md and "art or artifact" in md
