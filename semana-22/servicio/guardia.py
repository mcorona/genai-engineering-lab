"""Week 22, activity 6: the refusals that this week's callers add to week 16's read-only SQL guard (servicio/guardia).

The guard refuses query_to_xml and table_to_xml, but not the functions below. Each reads what a text names (a schema, a
query, an object's number), so the guard's list of objects never sees it, and the role's grants and row security were the
only control left. The tools service and the evaluation's local verifier both add them; the guard is week 16's to change.
"""
from __future__ import annotations

from typing import Any

FUNCIONES_QUE_LEEN_UN_TEXTO = ("schema_to_xml", "database_to_xml", "cursor_to_xml", "ts_stat", "ts_rewrite", "loread",
                               "lowrite")


def ampliar(sql_lectura: Any) -> None:
    """Adds them to the guard's refusals in this process. Doing it twice is the same as doing it once."""
    faltan = tuple(f for f in FUNCIONES_QUE_LEEN_UN_TEXTO if f not in sql_lectura.FORBIDDEN_FUNCS)
    sql_lectura.FORBIDDEN_FUNCS += faltan
