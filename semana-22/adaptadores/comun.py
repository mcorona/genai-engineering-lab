"""Small readers shared by the cloud adapters: an attribute or a dict key, and an enum's short name.

SDK responses are objects; test doubles are often dicts with the same names. Both are read the same way.
"""
from __future__ import annotations

from typing import Any


def campo(obj: Any, nombre: str, omision=None):
    """`obj.nombre` or `obj["nombre"]`, whichever the object has; `omision` when neither does."""
    if isinstance(obj, dict):
        return obj.get(nombre, omision)
    return getattr(obj, nombre, omision)


def nombre_enum(valor: Any) -> str:
    """The upper-case name of an enum value (or of a plain string, as the doubles write it); "" for None."""
    return "" if valor is None else str(getattr(valor, "name", valor)).upper()
