"""Load another file of this repository as a module, from its path (cargar: load).

The weeks are folders (`semana-NN`), not packages, so a week 19 or 20 script that reuses another file loads it by its
path, under a name of its own. This is the one place that does it.

Loading runs the file's code, so only a Python file inside the repository is accepted: the path is made absolute, with
".." resolved, and refused unless it ends in .py and sits under the repository's root. The check reads the path, not
where a symlink points (a symlink that leads out of the repository needs write access to the repository first).

- cargar(nombre, ruta): a new module on every call, left out of sys.modules.
- cargar(nombre, ruta, registrar=True): a new module on every call, put in sys.modules under `nombre` (registrar:
  register) before its code runs, since a dataclass with postponed annotations looks its module up there.
- cargar_una_vez(nombre, ruta) (una vez: once): the module sys.modules already holds under `nombre`, or else loaded as
  with registrar=True.
- ruta_del_repositorio(ruta): the absolute, ".."-resolved path of a Python file inside the repository, or ValueError.
  The other readers of this repository (comun.constante) confine themselves with the same check.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

RAIZ = Path(os.path.abspath(__file__)).parents[2]   # the repository: semana-19/comun/cargar.py is two folders down


def ruta_del_repositorio(ruta: Path) -> Path:
    normal = Path(os.path.abspath(ruta))   # absolute, ".." resolved
    if normal.suffix != ".py" or not normal.is_relative_to(RAIZ):
        raise ValueError(f"not a Python file of this repository: {ruta}")
    return normal


def cargar(nombre: str, ruta: Path, *, registrar: bool = False) -> ModuleType:
    spec = importlib.util.spec_from_file_location(nombre, ruta_del_repositorio(ruta))
    modulo = importlib.util.module_from_spec(spec)
    if registrar:
        sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def cargar_una_vez(nombre: str, ruta: Path) -> ModuleType:
    ruta = ruta_del_repositorio(ruta)   # refused even when the name is already loaded
    return sys.modules.get(nombre) or cargar(nombre, ruta, registrar=True)
