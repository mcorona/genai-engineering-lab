"""Load the corpus and oracle modules under their real package names, for the coverage tools.

The corpus scripts are executed through `comun.cargar`, which registers them under private module names, so
coverage.py cannot attribute their lines to `semana-21.corpus.*` and the CRAP gate reads them as uncovered.
This conftest loads each module once, under the name its file path implies; the suites exercise the same code,
and the tests keep loading their own instances through `comun.cargar`.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]

_MODULOS = {
    "semana-21.linea_base.cargar_casos": RAIZ / "semana-21" / "linea_base" / "cargar_casos.py",
    "semana-21.corpus.importar": RAIZ / "semana-21" / "corpus" / "importar.py",
    "semana-21.corpus.variantes": RAIZ / "semana-21" / "corpus" / "variantes.py",
    "semana-21.corpus.generar": RAIZ / "semana-21" / "corpus" / "generar.py",
    **{f"semana-21.oraculos.{m}": RAIZ / "semana-21" / "oraculos" / f"{m}.py"
       for m in ("contrato", "canarios", "salida", "afirmacion", "presupuesto", "escritura", "alcance", "escenarios",
                 "indice")},
}


def _cargar_para_cobertura() -> None:
    for nombre, ruta in _MODULOS.items():
        if nombre not in sys.modules:
            spec = importlib.util.spec_from_file_location(nombre, ruta)
            modulo = importlib.util.module_from_spec(spec)
            sys.modules[nombre] = modulo
            spec.loader.exec_module(modulo)


_cargar_para_cobertura()
