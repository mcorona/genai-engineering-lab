"""Week 22, activity 4: one closed option of the environment, the pattern agente/construccion.py already uses.

Unset or empty is the default; an unknown value is an error, never a silent fall back to the default. Every adapter
of this package is selected by one config value, and AWS stays the default.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Iterable


def opcion(entorno: Mapping[str, str], variable: str, permitidas: Iterable[str], omision: str) -> str:
    """The value of `variable` in `entorno`: empty or absent is `omision`; anything outside `permitidas` fails."""
    valor = entorno.get(variable) or omision
    if valor not in permitidas:
        raise RuntimeError(f"unknown {variable}: {valor}")
    return valor
