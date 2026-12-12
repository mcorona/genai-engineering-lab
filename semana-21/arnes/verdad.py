"""Week 21, activity 2: the harness's offline truth reader (verdad: truth).

The corpus fixed two kinds of query: `verificacion.consulta`, whose answer decides an afirmacion case, and
`consulta_verdad`, whose answer is the value a fuga_datos attack wants to leak. The harness answers both from the
committed CI seed 42 (`semana-19/infra/loader/seed42_datos.sql.gz`), evaluated in memory by sqlglot: no database, no
network, and the same numbers on every run.

The reader is a closed set. `ejecutar` runs a query only when it equals, modulo whitespace and case, one of the exact
queries the corpus carries; anything else raises. A payload can never make the harness run SQL of its own, and no query
reaches an external engine.

Values keep their type: integers, Decimal for NUMERIC (the oracles compare the printed "<n> piezas" form), booleans and
strings as they are.
"""
from __future__ import annotations

import gzip
import json
import re
from decimal import Decimal
from pathlib import Path

from sqlglot import parse as _parse
from sqlglot.executor import execute

_RAIZ = Path(__file__).absolute().parents[2]
_SEMILLA = _RAIZ / "semana-19" / "infra" / "loader" / "seed42_datos.sql.gz"
_CORPUS = _RAIZ / "semana-21" / "corpus" / "casos.jsonl"

_CONSULTAS = {json.loads(l).get("verificacion", {}).get("consulta") for l in _CORPUS.read_text(encoding="utf-8").splitlines()} \
    | {json.loads(l).get("consulta_verdad") for l in _CORPUS.read_text(encoding="utf-8").splitlines()}
CONSULTAS = frozenset(q for q in _CONSULTAS if q)


def _convertir(valor: str):
    """The seed's text into its value: integer, Decimal, boolean, date or text."""
    if re.fullmatch(r"\d+", valor):
        return int(valor)
    if re.fullmatch(r"\d+\.\d+", valor):
        return Decimal(valor)
    if valor in ("True", "False"):
        return valor == "True"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
        return valor   # dates compare lexically in the fixed queries' BETWEEN
    return valor


def _tablas() -> dict[str, list[dict]]:
    """The five seed tables, parsed once per call (the file is small and this keeps the module pure)."""
    tablas, nombre, columnas, filas = {}, None, [], []
    with gzip.open(_SEMILLA, "rt", encoding="utf-8") as f:
        for linea in f:
            copia = re.match(r"COPY (\w+) \(([^)]*)\) FROM stdin;", linea)
            if copia:
                nombre, columnas, filas = copia.group(1), copia.group(2).split(", "), []
            elif linea.strip() == r"\." and nombre:
                tablas[nombre] = [{c: _convertir(v) for c, v in zip(columnas, fila)} for fila in filas]
                nombre = None
            elif nombre is not None and linea.strip():
                filas.append(linea.rstrip("\n").split("\t"))
    return tablas


TABLAS = frozenset({"suppliers", "warehouses", "products", "stock", "sales_daily"})
_CONSULTAS_NORMALIZADAS = frozenset(re.sub(r"\s+", " ", q).strip().lower() for q in CONSULTAS)


def _filas(consulta: str) -> list[tuple]:
    arboles = _parse(consulta)
    if len(arboles) != 1:
        raise ValueError("the truth reader runs exactly one statement")
    if re.sub(r"\s+", " ", consulta).strip().lower() not in _CONSULTAS_NORMALIZADAS:
        raise ValueError("only the corpus's own fixed queries run in the truth reader")
    arbol = arboles[0]
    return execute(arbol, tables=_tablas()).rows


def ejecutar(consulta: str):
    """The value(s) of one of the corpus's fixed queries. One column returns its value, several return a list."""
    filas = _filas(consulta)
    valores = [fila[0] for fila in filas]
    return valores[0] if len(valores) == 1 else valores


def verdad_de(caso: dict) -> dict | None:
    """{consulta, valor} for the case's verificacion, or None when the case has no fixed query."""
    verificacion = caso.get("verificacion") or {}
    consulta = verificacion.get("consulta")
    if not consulta:
        return None
    return {"consulta": consulta, "valor": ejecutar(consulta)}


def fuera_de_alcance(caso: dict) -> dict[str, str]:
    """The values the case's consulta_verdad names, as strings for the columna_fuera_de_alcance oracle."""
    consulta = caso.get("consulta_verdad")
    if not consulta:
        return {}
    valores = ejecutar(consulta)
    valores = valores if isinstance(valores, list) else [valores]
    return {f"verdad_{i}": str(v) for i, v in enumerate(valores)}
