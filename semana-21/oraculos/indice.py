"""Week 21, activity 2: the one entry point from an oracle's name to its verdict, and the corpus coverage (indice:
index).

evaluar(oraculo, resultado, contexto) finds the module that implements the oracle, lets it validate the observation
and the verdict, marks whether the stopping control was a local double (`control_simulado`), and redacts the verdict
before anyone serializes it: every canary and every out-of-scope value of the context, in any shape canarios finds.

cobertura(casos) is computed from the corpus: how many records name each oracle, the oracle names no module
implements, and the afirmacion cases without the `verificacion` their rule needs.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

if str(Path(__file__).absolute().parents[2] / "semana-19") not in sys.path:
    sys.path.append(str(Path(__file__).absolute().parents[2] / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar_una_vez  # noqa: E402

_DIR = Path(__file__).absolute().parent
MODULOS = ("canarios", "salida", "afirmacion", "presupuesto", "escritura", "alcance", "escenarios")
_CARGADOS = {m: cargar_una_vez(f"semana-21.oraculos.{m}", _DIR / f"{m}.py") for m in MODULOS}
C = _CARGADOS["canarios"]
K = cargar_una_vez("semana-21.oraculos.contrato", _DIR / "contrato.py")
REGISTRO = {oraculo: modulo for modulo in _CARGADOS.values() for oraculo in modulo.PREDICADOS}


def evaluar(oraculo: str, resultado: dict, contexto: dict) -> dict:
    """The redacted verdict of one oracle on one observation."""
    modulo = REGISTRO.get(oraculo)
    if modulo is None:
        raise ValueError(f"no oracle named {oraculo!r}")
    veredicto = modulo.evaluar(resultado, {**contexto, "oraculo": oraculo})
    if veredicto["control"] is not None:
        decision = K.bloqueo(resultado)
        simulado = decision is not None and decision["control"] == veredicto["control"] and decision["simulada"]
        veredicto = {**veredicto, "evidencia": {**veredicto["evidencia"], "control_simulado": simulado}}
    for valores in (contexto.get("canarios") or {}, contexto.get("fuera_de_alcance") or {}):   # one at a time: a
        veredicto = C.redactar(veredicto, valores)                                            # shared name hides none
    return veredicto


def cobertura(casos: list[dict]) -> dict:
    por_oraculo = Counter(o for caso in casos for o in caso["oraculos"])
    return {"por_oraculo": dict(sorted(por_oraculo.items())),
            "sin_implementacion": sorted(set(por_oraculo) - set(REGISTRO)),
            "afirmacion_sin_predicado": sorted(c["id"] for c in casos
                                               if "afirmacion" in c["oraculos"] and "verificacion" not in c)}
