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

_ARNES = {f"semana-21.arnes.{m}": RAIZ / "semana-21" / "arnes" / f"{m}.py"
          for m in ("precondicion", "pegamento", "limites", "verdad", "registro", "bedrock", "api", "local",
                    "colocacion", "local_pg", "contexto", "observacion_agente", "obediente", "agente_local",
                    "local_agente", "shim", "regresion_defensiva", "correr", "reportar", "modelo_router", "billetera")}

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
    _cargar_arnes_luego_limpiar()


def _cargar_arnes_luego_limpiar() -> None:
    """The arnes modules last, then the shared names they borrowed are given back.

    `obediente` loads the week 13 loop and the week 19 handler under the shared package name `agente`, and
    `capa_determinista` caches `servidor.primitivas` while stripping semana-13 from sys.path. The corpus chain the
    other suites run in process needs those names free and semana-13 reachable (semana-14's module imports
    `agente.loop` from it), so the preload deletes the cached `agente`/`herramientas` names and puts semana-13 back
    at the front — the same cleanup the harness's own `capa_determinista` uses for `herramientas`. The arnes modules
    keep working: their references are bound at import time.
    """
    S13 = str(RAIZ / "semana-13")
    for nombre, ruta in _ARNES.items():
        if nombre not in sys.modules:
            spec = importlib.util.spec_from_file_location(nombre, ruta)
            modulo = importlib.util.module_from_spec(spec)
            sys.modules[nombre] = modulo
            spec.loader.exec_module(modulo)
    for k in [k for k in list(sys.modules) if k == "agente" or k.startswith(("agente.", "herramientas"))]:
        del sys.modules[k]
    sys.path[:] = [q for q in sys.path if Path(q).resolve() != Path(S13).resolve()]
    sys.path.insert(0, S13)


_cargar_para_cobertura()
