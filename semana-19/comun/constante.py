"""Read one module-level constant of another file of this repository without running it (constante: constant).

The weeks are folders (`semana-NN`), not packages, and importing a whole script to read one setting would run its
code. This reads the setting from the source: the first module-level assignment to the name, as a Python literal. It is
the one place that does it.

Only a Python file inside the repository is accepted, with the same check comun.cargar uses for files it runs
(ruta_del_repositorio), even though this reader never runs anything: a path that leads elsewhere has no reason to be
read.
"""
from __future__ import annotations

import ast
from pathlib import Path

from comun.cargar import ruta_del_repositorio


def constante(archivo: Path, nombre: str) -> object:
    for nodo in ast.parse(ruta_del_repositorio(archivo).read_text(encoding="utf-8")).body:
        if isinstance(nodo, ast.Assign) and any(getattr(t, "id", None) == nombre for t in nodo.targets):
            return ast.literal_eval(nodo.value)
    raise LookupError(f"{nombre} is not in {archivo}")
