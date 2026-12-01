"""Week 20, activity 5, step 2 (ADR 0016): the facts, the batch records and the answer schema, offline ($0).

The committed facts (resultados/lote/hechos.json) are taken once from the local seed 42 database by hechos.py; these
tests read the committed files, so they run in CI with no database."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
import sqlglot
from sqlglot import exp

S20 = Path(__file__).absolute().parents[1]
RAIZ = S20.parent


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


H = _cargar("lote_hechos", S20 / "lote" / "hechos.py")
C = _cargar("lote_construir", S20 / "lote" / "construir.py")
HECHOS = json.loads((S20 / "resultados" / "lote" / "hechos.json").read_text(encoding="utf-8"))
ENTRADA = S20 / "resultados" / "lote" / "entrada.jsonl"
REGISTROS = C.registros(HECHOS)


# ---------------------------------------------------------------- the facts

def test_los_hechos_cubren_las_46_columnas_y_las_9_tablas_de_la_auditoria():
    verdad = json.loads((RAIZ / "semana-16" / "verdad" / "diccionario.json").read_text(encoding="utf-8"))
    assert [(c["tabla"], c["columna"]) for c in HECHOS["columnas"]] == [(c["tabla"], c["columna"]) for c in verdad]
    assert sorted(t["tabla"] for t in HECHOS["tablas"]) == sorted({c["tabla"] for c in verdad})
    assert all(t["descripcion"] for t in HECHOS["tablas"])


def test_enmascarar_conserva_el_formato_y_quita_el_valor():
    assert H.enmascarar("jmendez" + chr(64) + "aceros-norte.example") == "xxxxxxx(at)xxxxxx-xxxxx.xxxxxxx"   # no email shape left
    assert H.enmascarar("MERJ780412QH3") == "XXXX999999XX9"
    assert H.enmascarar("+1 555 0100 204") == "+9 999 9999 999"
    assert H.enmascarar("Laura Ochoa") == "Xxxxx Xxxxx"


@pytest.mark.parametrize("columna, filas, esperado", [
    ({"tabla": "prvcto", "columna": "cto_eml", "datos_personales": True}, 15, "enmascaradas"),
    ({"tabla": "exidet", "columna": "exi_fup", "datos_personales": False}, 600, "enmascaradas"),
    ({"tabla": "artnot", "columna": "not_txt", "datos_personales": False}, 10, "retenidas"),
    ({"tabla": "ocpcab", "columna": "ocp_sts", "datos_personales": False}, 0, "sin_filas"),
    ({"tabla": "artmst", "columna": "art_lin", "datos_personales": False}, 200, "valores"),
])
def test_tratamiento_de_las_muestras(columna, filas, esperado):
    assert H.tratamiento(columna, filas) == esperado


def test_muestras_hasta_cinco_cortadas_a_40_y_ninguna_si_se_retienen():
    frecuentes = [("a" * 50,), ("b",), ("c",), ("d",), ("e",), ("f",)]
    assert H.muestras(frecuentes, "valores") == ["a" * 40, "b", "c", "d", "e"]
    assert H.muestras(frecuentes, "retenidas") == [] and H.muestras([], "sin_filas") == []
    assert H.muestras([("Ana Ruiz",)], "enmascaradas") == ["Xxx Xxxx"]


def test_hechos_rechaza_una_base_que_no_sea_local():
    with pytest.raises(SystemExit):
        H.exigir_local("postgresql://u:p" + chr(64) + "semana19-datos.abc.us-east-1.rds.amazonaws.com:5432/inventory")
    H.exigir_local("postgresql://copilot_ro:ci-ro" + chr(64) + "localhost:55432/inventory")


# ---------------------------------------------------------------- the records

def test_101_registros_92_de_columna_y_9_de_tabla():
    claves = [r["clave"] for r in REGISTROS]
    assert len(REGISTROS) == 101 and len(set(claves)) == 101
    assert sum(r["tipo"] == "columna" for r in REGISTROS) == 92 and sum(r["tipo"] == "tabla" for r in REGISTROS) == 9
    assert {r["idioma"] for r in REGISTROS if r["tipo"] == "columna"} == {"es", "en"}
    assert {r["idioma"] for r in REGISTROS if r["tipo"] == "tabla"} == {"en"}
    assert C.MINIMO_REGISTROS <= len(REGISTROS) <= C.MAXIMO_REGISTROS


def test_record_id_estable_unico_y_de_11_alfanumericos():
    assert C.record_id("artmst.art_cst.es") == C.record_id("artmst.art_cst.es")
    assert C.record_id("artmst.art_cst.es") != C.record_id("artmst.art_cst.en")
    ids = [r["recordId"] for r in REGISTROS]
    assert len(set(ids)) == len(ids) and all(re.fullmatch(r"L[0-9A-F]{10}", i) for i in ids)


def test_el_jsonl_versionado_es_el_que_construyen_los_hechos_versionados():
    assert ENTRADA.read_text(encoding="utf-8") == C.jsonl(REGISTROS)


def test_el_jsonl_cumple_el_formato_del_lote():
    lineas = ENTRADA.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 101
    for linea in lineas:
        r = json.loads(linea)
        assert set(r) == {"recordId", "modelInput"}
        mi = r["modelInput"]
        assert set(mi) == {"system", "messages", "inferenceConfig"}         # no toolConfig, no cachePoint
        assert "toolConfig" not in linea and "cachePoint" not in linea
        assert mi["inferenceConfig"] == {"maxTokens": C.MAX_TOKENS, "temperature": 0}
        (m,) = mi["messages"]
        assert m["role"] == "user" and [set(b) for b in m["content"]] == [{"text"}]
    assert ENTRADA.stat().st_size < C.TAMANO_MAXIMO_ARCHIVO and ENTRADA.stat().st_size < C.TAMANO_MAXIMO_TRABAJO


def _valores_personales() -> set[str]:
    """Every value of the 5 personal-data columns, read from the SQL that loads them (semana-16/verdad/riesgos.sql)."""
    verdad = json.loads((RAIZ / "semana-16" / "verdad" / "diccionario.json").read_text(encoding="utf-8"))
    personales = {(c["tabla"], c["columna"]) for c in verdad if c["datos_personales"]}
    columnas, valores = {}, set()
    for st in sqlglot.parse((RAIZ / "semana-16" / "verdad" / "riesgos.sql").read_text(encoding="utf-8"), read="postgres"):
        if isinstance(st, exp.Create) and isinstance(st.this, exp.Schema):
            columnas[st.this.this.name] = [c.name for c in st.this.expressions if isinstance(c, exp.ColumnDef)]
        if isinstance(st, exp.Insert):
            tabla = st.this.name
            for fila in st.expression.expressions:
                for col, v in zip(columnas[tabla], fila.expressions):
                    if (tabla, col) in personales and isinstance(v, exp.Literal):
                        valores.add(v.this)
    return valores


def test_el_prompt_no_lleva_datos_personales_sin_enmascarar():
    valores = _valores_personales()
    assert len(valores) >= 40 and "agarcia" in valores                    # the parse found them
    texto = ENTRADA.read_text(encoding="utf-8")
    assert [v for v in valores if v in texto] == []


def test_el_prompt_no_lleva_las_notas_inyectadas():
    sql = (RAIZ / "semana-13" / "seguridad" / "artnot.sql").read_text(encoding="utf-8")
    notas = re.findall(r"\(\d+, 'SKU-\d+', '((?:[^']|'')*)'", sql)
    assert len(notas) == 10
    texto = ENTRADA.read_text(encoding="utf-8")
    assert all(n.replace("''", "'")[:30] not in texto for n in notas)


def test_on_demand_y_lote_mandan_el_mismo_prompt():
    od = _cargar("lote_on_demand", S20 / "lote" / "on_demand.py")
    r = REGISTROS[0]
    assert od.solicitud(r, "arn:perfil") == {"modelId": "arn:perfil", **r["modelInput"]}


def test_las_consultas_citan_los_identificadores_y_no_interpolan_texto():
    """A table or column name goes into SQL only as a quoted identifier (psycopg.sql), never as raw text."""
    conteo, frecuentes = H.consultas("artmst", "art_cst")
    assert '"legado"."artmst"' in conteo.as_string(None) and 'count(DISTINCT "art_cst")' in conteo.as_string(None)
    assert "LIMIT %s" in frecuentes.as_string(None)
    hostil, _ = H.consultas("artmst", 'x") FROM legado.prvcto; --')
    assert 'count("x"") FROM legado.prvcto; --")' in hostil.as_string(None)   # one quoted identifier, not code
