"""Week 20, activity 5, step 6 (ADR 0016): the per-record detail and the enriched dictionary for review, offline ($0)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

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
    assert d["estado"].endswith("no cargado en la KB ni en el loader")
    assert _base()["estado"] == "para revisión de Manuel; no cargado en la KB ni en el loader"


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


# ---------------------------------------------------------------- Manuel's review (revision.json)

def _columna(d: dict, tabla: str, columna: str) -> dict:
    return next(c for c in d["columnas"] if (c["tabla"], c["columna"]) == (tabla, columna))


def test_la_revision_corrige_la_respuesta_final_sin_tocar_la_del_modelo():
    d = P.diccionario(D)
    cto_id = _columna(d, "prvcto", "cto_id")
    assert cto_id["respuestas"]["es"]["pii"] is True and cto_id["respuestas"]["en"]["pii"] is True
    assert cto_id["final"]["es"]["pii"] is False and cto_id["final"]["en"]["pii"] is False
    assert cto_id["revision"]["decision"] == "corregir"


def test_la_revision_describe_la_llave_compuesta_de_exidet():
    d = P.diccionario(D)
    for columna in ("exi_art", "exi_alm"):
        c = _columna(d, "exidet", columna)
        assert "composite primary key (exi_art, exi_alm)" in c["final"]["en"]["descripcion"]
        assert "llave primaria compuesta (exi_art, exi_alm)" in c["final"]["es"]["descripcion"]
        assert not any(r.startswith(("Primary key", "Llave primaria", "Clave primaria"))
                       for idioma in ("es", "en") for r in c["final"][idioma]["reglas"])


def test_sin_cambio_deja_la_respuesta_final_igual_a_la_del_modelo():
    d = P.diccionario(D)
    c = _columna(d, "almmst", "alm_dsc")
    assert c["revision"]["decision"] == "sin_cambio" and c["final"] == c["respuestas"]
    limpia = next(x for x in d["columnas"] if not x["revisar"] and x["revision"] is None)
    assert limpia["final"] == limpia["respuestas"]


def test_cada_entrada_marcada_tiene_su_decision_y_el_estado_lo_dice():
    d = P.diccionario(D)
    assert all(e["revision"] for e in d["columnas"] + d["tablas"] if e["revisar"])
    assert d["estado"] == "revisado por Manuel el 2026-12-05; no cargado en la KB ni en el loader"


def _rev(*decisiones, **extra):
    return {"revisor": "Manuel", "fecha": "2026-12-05", "decisiones": list(decisiones), **extra}


def _base():
    return P.diccionario({**D, "revision": None})


@pytest.mark.parametrize("rev,motivo", [
    (_rev({"clave": "prvcto.no_existe", "decision": "sin_cambio", "motivo": "x"}), "unknown entry"),
    (_rev({"clave": "prvcto.cto_id", "decision": "corregir", "motivo": "x", "correcciones": {"fr": {"pii": False}}}),
     "language"),
    (_rev({"clave": "prvcto.cto_id", "decision": "corregir", "motivo": "x", "correcciones": {"es": {"sql": "DROP"}}}),
     "field"),
    (_rev({"clave": "prvcto.cto_id", "decision": "corregir", "motivo": "x", "correcciones": {"es": {"pii": "no"}}}),
     "pii"),
    (_rev({"clave": "prvcto.cto_id", "decision": "sin_cambio", "motivo": "x", "correcciones": {"es": {"pii": False}}}),
     "sin_cambio"),
    (_rev({"clave": "prvcto.cto_id", "decision": "corregir", "motivo": "x"}), "corregir"),
    (_rev({"clave": "prvcto.cto_id", "decision": "borrar", "motivo": "x"}), "decision"),
    (_rev({"clave": "prvcto.cto_id", "decision": "sin_cambio", "motivo": "x"},
          {"clave": "prvcto.cto_id", "decision": "sin_cambio", "motivo": "x"}), "twice"),
    (_rev(cargar_en_kb=True), "keys"),
    (_rev({"clave": "prvcto.cto_id", "decision": "sin_cambio", "motivo": "x", "cargar_en_kb": True}), "keys"),
    (_rev({"clave": "prvcto.cto_id", "decision": "sin_cambio"}), "keys"),
    (_rev({"clave": "prvcto.cto_id", "decision": "corregir", "motivo": "x", "correcciones": {"es": {"reglas": "x"}}}),
     "reglas"),
    (_rev({"clave": "prvcto.cto_id", "decision": "corregir", "motivo": "x",
           "correcciones": {"es": {"descripcion": ["x"]}}}), "descripcion"),
    (_rev({"clave": "prvcto.cto_id", "decision": "corregir", "motivo": "x",
           "correcciones": {"es": {"confianza": "total"}}}), "confianza"),
])
def test_una_revision_mal_formada_se_rechaza_entera(rev, motivo):
    with pytest.raises(ValueError, match=motivo):
        P.aplicar_revision(_base(), rev, exigir_todas=False)


def test_una_entrada_marcada_sin_decision_impide_escribir():
    with pytest.raises(ValueError, match="no decision"):
        P.aplicar_revision(_base(), _rev(), exigir_todas=True)
