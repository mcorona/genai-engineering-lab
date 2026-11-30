"""Week 20, activity 5, step 2 (ADR 0016): the facts of each column and table for the batch inference job, $0.

The facts are what the repository already holds:
- the week 16 audit's reference dictionary (semana-16/verdad/diccionario.json): meaning, type, primary and foreign
  key, unit and personal data, for the 46 columns of the 9 legacy tables;
- its seeded risks per table and the business rules that cite each column (semana-16/verdad/riesgos.json), without
  their evidence (the evidence holds values, personal ones among them);
- the table descriptions of weeks 10, 13 and 16 (diccionario_legado.json, diccionario_extra.json, etiquetas.json);
- counts and samples from the lab's LOCAL database (semana-20/ruteo/base_local.sh plus semana-16/verdad/riesgos.sql,
  synthetic, seed 42). Never from AWS: a DSN whose host is not localhost is refused.

Samples: up to 5 of the most frequent non-null values, each cut to 40 characters. Masked (letters to x/X, digits to 9, @ to (at))
for the audit's personal-data columns and for exidet.exi_fup (the load time, so the facts stay reproducible); none for
artnot.not_txt (week 13's seeded injected instructions) and none when the table has no rows.

    PG_DSN=postgresql://copilot_ro:ci-ro@localhost:55432/inventory .venv/bin/python semana-20/lote/hechos.py
        compares with the committed resultados/lote/hechos.json (exit 1 if different)
    ... hechos.py --escribir     rewrites it
"""
from __future__ import annotations

import argparse
import datetime as dt
import decimal
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

S20 = Path(__file__).resolve().parents[1]
RAIZ = S20.parent
VERDAD = RAIZ / "semana-16" / "verdad"
SALIDA = S20 / "resultados" / "lote" / "hechos.json"
DESCRIPCIONES = (RAIZ / "semana-19" / "infra" / "loader" / "diccionario_legado.json",
                 RAIZ / "semana-13" / "herramientas" / "diccionario_extra.json")
ORIGEN = {"prvmst": "week 10 view", "artmst": "week 10 view", "almmst": "week 10 view", "exidet": "week 10 view",
          "vtadia": "week 10 view", "ocpcab": "week 10 view", "artnot": "week 13 table", "prvcto": "week 16 table",
          "movinv": "week 16 table"}
MUESTRAS = 5
LARGO_MUESTRA = 40
VOLATILES = {("exidet", "exi_fup")}          # the load time: masked so the facts do not change with each load
RETENIDAS = {("artnot", "not_txt")}         # week 13's seeded injected instructions (I-ARTNOT)
NOTA = {"valores": "the most frequent values",
        "enmascaradas": "masked: letters become x or X, digits become 9 and @ becomes (at); the format is kept, the value is not",
        "retenidas": "withheld: the column holds week 13's seeded injected instructions (risk I-ARTNOT)",
        "sin_filas": "none: the table has no rows in the synthetic data"}


def _mascara(c: str) -> str:
    if c.isdigit():
        return "9"
    if c.isalpha():
        return "X" if c.isupper() else "x"
    return "(at)" if c == "@" else c      # a masked address must not keep an email's shape (week 20 hygiene test)


def enmascarar(valor: str) -> str:
    return "".join(_mascara(c) for c in valor)


def tratamiento(columna: dict, filas: int) -> str:
    clave = (columna["tabla"], columna["columna"])
    if clave in RETENIDAS:
        return "retenidas"
    if filas == 0:
        return "sin_filas"
    if columna["datos_personales"] or clave in VOLATILES:
        return "enmascaradas"
    return "valores"


def _texto(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, decimal.Decimal):
        return str(v)
    return str(v)


def muestras(frecuentes: list[tuple], modo: str) -> list[str]:
    if modo in ("retenidas", "sin_filas"):
        return []
    valores = [_texto(f[0])[:LARGO_MUESTRA] for f in frecuentes[:MUESTRAS]]
    return [enmascarar(v) for v in valores] if modo == "enmascaradas" else valores


def exigir_local(dsn: str) -> None:
    if urlparse(dsn).hostname not in ("localhost", "127.0.0.1"):
        raise SystemExit("hechos.py reads only the lab's local database (localhost), never AWS")


def descripciones_de_tabla() -> dict[str, str]:
    d = {}
    for ruta in DESCRIPCIONES:
        d |= {t: v["descripcion"] for t, v in json.loads(ruta.read_text(encoding="utf-8")).items()}
    nativos = json.loads((VERDAD / "etiquetas.json").read_text(encoding="utf-8"))["significados_nativos"]
    return d | {t: v["descripcion"] for t, v in nativos.items()}


def consultas(tabla: str, columna: str):
    """The two queries of a column. Names go in as quoted identifiers (psycopg.sql), the limit as a parameter."""
    from psycopg import sql
    c, t = sql.Identifier(columna), sql.Identifier("legado", tabla)
    conteo = sql.SQL("SELECT count(*), count(*) - count({c}), count(DISTINCT {c}) FROM {t}").format(c=c, t=t)
    frecuentes = sql.SQL("SELECT {c} FROM {t} WHERE {c} IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC, 1::text "
                         "LIMIT %s").format(c=c, t=t)
    return conteo, frecuentes


def _conteos(con, tabla: str, columna: str) -> tuple[int, int, int, list[tuple]]:
    conteo, frecuentes = consultas(tabla, columna)
    filas, nulos, distintos = con.execute(conteo).fetchone()
    return filas, nulos, distintos, con.execute(frecuentes, (MUESTRAS,)).fetchall()


def construir(con) -> dict:
    verdad = json.loads((VERDAD / "diccionario.json").read_text(encoding="utf-8"))
    riesgos = json.loads((VERDAD / "riesgos.json").read_text(encoding="utf-8"))
    nombres = {(c["tabla"], c["columna"]) for c in verdad}
    if not all(n.isidentifier() for par in nombres for n in par):   # only the audit's plain names reach SQL
        raise SystemExit("the audit names a table or column that is not a plain identifier")
    de_tabla = {t: [{"id": r["id"], "categoria": r["categoria"], "descripcion": r["descripcion"]}
                    for r in riesgos["riesgos"] if r["tabla"] == t] for t in ORIGEN}
    columnas = []
    for c in verdad:
        filas, nulos, distintos, frecuentes = _conteos(con, c["tabla"], c["columna"])
        modo = tratamiento(c, filas)
        reglas = [{"id": r["id"], "nombre": r["nombre"], "fuente": r["fuente"]}
                  for r in riesgos["reglas_fuera_de_la_base"] if c["columna"] in r.get("columnas_citadas", [])]
        columnas.append({**{k: c[k] for k in ("tabla", "columna", "original", "significado", "tipo", "llave_primaria",
                                              "llave_foranea", "fuente_llave_foranea", "unidad", "datos_personales")},
                         "reglas_que_la_citan": reglas, "riesgos_de_la_tabla": de_tabla[c["tabla"]],
                         "filas": filas, "nulos": nulos, "distintos": distintos,
                         "muestras": muestras(frecuentes, modo), "muestras_tratamiento": modo, "muestras_nota": NOTA[modo]})
    descripciones = descripciones_de_tabla()
    tablas = []
    for t in sorted(ORIGEN, key=list(ORIGEN).index):
        propias = [c for c in columnas if c["tabla"] == t]
        tablas.append({"tabla": t, "origen": ORIGEN[t], "descripcion": descripciones[t],
                       "original": propias[0]["original"]["tabla"] if ORIGEN[t] == "week 10 view" else None,
                       "filas": propias[0]["filas"], "riesgos": de_tabla[t],
                       "columnas": [{k: c[k] for k in ("columna", "significado", "tipo", "llave_primaria", "llave_foranea",
                                                       "datos_personales")} for c in propias]})
    return {"fuente": "semana-16/verdad (diccionario.json, riesgos.json, etiquetas.json), the week 10 and 13 dictionaries, "
                      "and the local seed 42 database", "columnas": columnas, "tablas": tablas}


def texto(hechos: dict) -> str:
    return json.dumps(hechos, ensure_ascii=False, indent=1) + "\n"


def main(argv=None) -> int:  # pragma: no cover - needs the local database
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--escribir", "--write", action="store_true")
    a = ap.parse_args(argv)
    dsn = os.environ.get("PG_DSN", "")
    exigir_local(dsn)
    import psycopg
    with psycopg.connect(dsn) as con:
        nuevo = texto(construir(con))
    if a.escribir:
        SALIDA.parent.mkdir(parents=True, exist_ok=True)
        SALIDA.write_text(nuevo, encoding="utf-8")
        print(f"wrote {SALIDA.relative_to(RAIZ)}")
        return 0
    igual = SALIDA.exists() and SALIDA.read_text(encoding="utf-8") == nuevo
    print("the committed facts match the database" if igual else "the committed facts differ from the database")
    return 0 if igual else 1


if __name__ == "__main__":
    sys.exit(main())
