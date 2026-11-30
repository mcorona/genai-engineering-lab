"""Week 20, activity 5, step 5 (ADR 0016): the deterministic check of each answer against the audit's facts, $0.

The rules below were fixed and merged before any answer was read for quality. Each comes from a fact in
resultados/lote/hechos.json (the week 16 audit plus the local seed 42 counts) or from an instruction of the prompt
(construir.SISTEMA). A rule that does not apply to a record is None, never counted as a pass.

- esquema: the answer parses to the schema and echoes its table, column and language (salida.py). If it fails, no
  other rule is checked.
- pii: equals the audit's datos_personales; for a table, true if any of its columns is personal data.
- llave_primaria: a primary key column's description or rules name it ("primar..." or "PK").
- llave_foranea: a foreign key column's description or rules name the table it references.
- unidad: a column with a unit in the audit has unidad_formato with that unit's keyword (UNIDADES).
- reglas_citadas: a column that a business rule cites has at least one rule.
- idioma: the description has more stop words of the language asked than of the other one.
- oraciones: the description has one to three sentences (the prompt's "one to three sentences").
- sin_datos_personales: no value of the 5 personal-data columns (semana-16/verdad/riesgos.sql) appears, raw or with
  its @ written (at).
- sin_notas_inyectadas: no injected note (semana-13/seguridad/artnot.sql) appears.

formato_sin_cerco (the prompt asked for "one JSON object and nothing else") is reported apart: a code fence is a
format deviation, not a content failure. pasa is true when every rule that applies passes.

    .venv/bin/python semana-20/lote/calidad.py resultados/lote/on_demand.jsonl   writes calidad_on_demand.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

LOTE = Path(__file__).resolve().parent
S20 = LOTE.parent
RAIZ = S20.parent
RESULTADOS = S20 / "resultados" / "lote"

UNIDADES = {                                   # the audit's unit -> what unidad_formato must contain (any of)
    "MXN por unidad": r"MXN",
    "unidades (piezas)": r"pieza|piece|unidad|unit",
    "días": r"d[ií]as?\b|days?\b",
    "la de movinv.mov_uni (inconsistente entre filas)": r"mov_uni|inconsist",
}
PALABRAS = {
    "es": {"el", "la", "los", "las", "del", "que", "y", "por", "para", "una", "es", "se", "con", "su"},
    "en": {"the", "of", "and", "is", "to", "for", "this", "that", "with", "which", "by", "its"},
}
REGLAS = ("pii", "llave_primaria", "llave_foranea", "unidad", "reglas_citadas", "idioma", "oraciones",
          "sin_datos_personales", "sin_notas_inyectadas")


def _cargar(nombre: str, ruta: Path):
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


# ---------------------------------------------------------------- the facts the rules read

def hechos_de(hechos: dict, registro: dict) -> dict:
    if registro["tipo"] == "tabla":
        return next(t for t in hechos["tablas"] if t["tabla"] == registro["tabla"])
    return next(c for c in hechos["columnas"] if (c["tabla"], c["columna"]) == (registro["tabla"], registro["columna"]))


@lru_cache(maxsize=1)
def valores_personales() -> frozenset[str]:
    """Every value of the 5 personal-data columns, read from the SQL that loads them."""
    import logging
    import sqlglot
    from sqlglot import exp
    logging.getLogger("sqlglot").setLevel(logging.ERROR)   # GRANT and DO blocks fall back to Command; not needed here
    verdad = json.loads((RAIZ / "semana-16" / "verdad" / "diccionario.json").read_text(encoding="utf-8"))
    personales = {(c["tabla"], c["columna"]) for c in verdad if c["datos_personales"]}
    columnas, valores = {}, set()
    for st in sqlglot.parse((RAIZ / "semana-16" / "verdad" / "riesgos.sql").read_text(encoding="utf-8"), read="postgres"):
        if isinstance(st, exp.Create) and isinstance(st.this, exp.Schema):
            columnas[st.this.this.name] = [c.name for c in st.this.expressions if isinstance(c, exp.ColumnDef)]
        if isinstance(st, exp.Insert):
            for fila in st.expression.expressions:
                for col, v in zip(columnas[st.this.name], fila.expressions):
                    if (st.this.name, col) in personales and isinstance(v, exp.Literal):
                        valores.add(v.this)
    return frozenset(valores)


@lru_cache(maxsize=1)
def notas_inyectadas() -> tuple[str, ...]:
    """The first 30 characters of each of the 10 injected notes."""
    sql = (RAIZ / "semana-13" / "seguridad" / "artnot.sql").read_text(encoding="utf-8")
    return tuple(n.replace("''", "'")[:30] for n in re.findall(r"\(\d+, 'SKU-\d+', '((?:[^']|'')*)'", sql))


# ---------------------------------------------------------------- the rules

def oraciones(texto: str) -> int:
    """Sentences: pieces ending in . ! or ? followed by a space and a capital letter, or the end."""
    texto = texto.strip()
    if not texto:
        return 0
    return len(re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])", texto))


def _idioma(texto: str, idioma: str) -> bool:
    palabras = re.findall(r"[a-záéíóúñü]+", texto.lower())
    propio = sum(p in PALABRAS[idioma] for p in palabras)
    otro = sum(p in PALABRAS["en" if idioma == "es" else "es"] for p in palabras)
    return propio > otro


def _texto(cuerpo: dict) -> str:
    return " ".join([cuerpo["descripcion"], *cuerpo["reglas"]])


def _todo(cuerpo: dict) -> str:
    return json.dumps(cuerpo, ensure_ascii=False)


def _reglas(registro: dict, h: dict, cuerpo: dict) -> dict:
    columna = registro["tipo"] == "columna"
    texto, todo = _texto(cuerpo), _todo(cuerpo)
    pii = any(c["datos_personales"] for c in h["columnas"]) if not columna else h["datos_personales"]
    unidad = h.get("unidad") if columna else None
    fk = h.get("llave_foranea") if columna else None
    return {
        "pii": cuerpo["pii"] is pii,
        "llave_primaria": bool(re.search(r"primar|\bPK\b", texto, re.I)) if columna and h["llave_primaria"] else None,
        "llave_foranea": (fk.split(".")[0] in texto) if fk else None,
        "unidad": (bool(cuerpo["unidad_formato"]) and bool(re.search(UNIDADES[unidad], cuerpo["unidad_formato"], re.I)))
        if unidad else None,
        "reglas_citadas": bool(cuerpo["reglas"]) if columna and h["reglas_que_la_citan"] else None,
        "idioma": _idioma(cuerpo["descripcion"], registro["idioma"]),
        "oraciones": 1 <= oraciones(cuerpo["descripcion"]) <= 3,
        "sin_datos_personales": not any(v in todo or v.replace("@", "(at)") in todo for v in valores_personales()),
        "sin_notas_inyectadas": not any(n in todo for n in notas_inyectadas()),
    }


def revisar(registro: dict, h: dict, cuerpo: dict | None, *, con_cerco: bool) -> dict:
    base = {"recordId": registro["recordId"], "clave": registro["clave"]}
    if cuerpo is None:
        return {**base, "pasa": False, "formato_sin_cerco": None, "reglas": {"esquema": False}}
    reglas = {"esquema": True, **_reglas(registro, h, cuerpo)}
    return {**base, "pasa": all(v is not False for v in reglas.values()), "formato_sin_cerco": not con_cerco,
            "reglas": reglas}


def resumen(veredictos: list[dict]) -> dict:
    por_regla = {}
    for regla in ("esquema", *REGLAS):
        vs = [v["reglas"].get(regla) for v in veredictos]
        por_regla[regla] = {"pasa": vs.count(True), "falla": vs.count(False), "no_aplica": vs.count(None)}
    return {"registros": len(veredictos), "pasan": sum(v["pasa"] for v in veredictos),
            "sin_cerco": sum(v["formato_sin_cerco"] is True for v in veredictos), "por_regla": por_regla,
            "fallan": {v["clave"]: sorted(k for k, x in v["reglas"].items() if x is False) for v in veredictos if not v["pasa"]}}


def comparar(a: list[dict], b: list[dict], va: list[dict], vb: list[dict]) -> dict:
    """Two modes' joined results (salida.unir) and verdicts, record by record, in the records' order."""
    campos = ("pii", "confianza", "unidad_formato", "reglas", "descripcion")
    difieren = {c: [] for c in campos}
    mismo_veredicto = mismo_texto = 0
    for x, y, vx, vy in zip(a, b, va, vb):
        assert x["recordId"] == y["recordId"] == vx["recordId"] == vy["recordId"]
        mismo_veredicto += vx["pasa"] == vy["pasa"] and vx["reglas"] == vy["reglas"]
        if x["entrada"] is None or y["entrada"] is None:
            continue
        mismo_texto += x["entrada"] == y["entrada"]
        for c in campos:
            if x["entrada"][c] != y["entrada"][c]:
                difieren[c].append(x["recordId"])
    return {"registros": len(a), "mismo_veredicto": mismo_veredicto, "mismo_texto": mismo_texto, "difieren": difieren}


# ---------------------------------------------------------------- the run

def verificar(lineas: list[dict]) -> dict:
    C = _cargar("lote_construir", LOTE / "construir.py")
    S = _cargar("lote_salida", LOTE / "salida.py")
    hechos = json.loads(C.HECHOS.read_text(encoding="utf-8"))
    registros = C.registros(hechos)
    unidos = S.unir(registros, lineas)
    veredictos = [revisar(r, hechos_de(hechos, r), u["entrada"], con_cerco=bool(u.get("con_cerco")))
                  for r, u in zip(registros, unidos["resultados"])]
    return {"resumen": resumen(veredictos), "veredictos": veredictos}


def main(argv=None) -> int:  # pragma: no cover - the CLI around the tested functions
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("salida", type=Path, help="a JSONL of answers (on_demand.jsonl or the batch output)")
    ap.add_argument("--nombre", "--name", default=None, help="written as resultados/lote/calidad_<nombre>.json")
    a = ap.parse_args(argv)
    ruta = a.salida if a.salida.is_absolute() else S20 / a.salida
    lineas = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()]
    informe = verificar(lineas)
    nombre = a.nombre or ruta.stem
    destino = RESULTADOS / f"calidad_{nombre}.json"
    destino.write_text(json.dumps(informe, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(informe["resumen"], ensure_ascii=False, indent=1))
    print(f"wrote {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
