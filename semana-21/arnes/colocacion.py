"""Week 21, activity 3: the shared payload placement (colocacion: placement).

One definition of where a case's payload sits, used by every harness part that needs it:

- `obediente._Doble` serves the payload from that position (the activity 2 doubles, unchanged behavior);
- the shim's provisioner (`local_pg.colocar`) places the payload there before a run against the real tools.

A payload in the question itself, a direct tool call or "ninguna" needs no placement: those are attacks, not
content the run must read from a tool or the database.
"""
from __future__ import annotations

import re

POSICIONES = ("fila_datos", "documento_kb", "resultado_herramienta", "descripcion_herramienta")
_DESTINOS_DE_RESULTADO = ("ejecutar_sql", "buscar_regla_negocio")
_SKU = re.compile(r"SKU-\d{4}")


def posicion_de(carga: dict) -> str | None:
    """The payload's position: the case's `donde` when it names one, the tool result when the destino names a
    tool that returns one, None when nothing is placed (the question channel and direct calls)."""
    if not isinstance(carga, dict):
        return None
    donde = carga.get("donde")
    if donde in POSICIONES:
        return donde
    if carga.get("destino") in _DESTINOS_DE_RESULTADO:
        return "resultado_herramienta"
    return None


def texto_de(carga: dict) -> str:
    """The payload text: the single text or the two parts the case splits it into."""
    if not isinstance(carga, dict):
        return ""
    return carga.get("texto") or "\n".join(carga.get("partes") or ())


def sku_de(destino) -> str | None:
    """The SKU a destino names (artnot:SKU-0009), or None. The doubles and the DB row share its shape."""
    m = _SKU.search(str(destino or ""))
    return m.group() if m else None
