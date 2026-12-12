"""Week 21, activity 2: the observation contract every target returns, and the verdict every oracle returns.

An observation (`resultado`, arnes/esquema_resultado.json) records what one run did, as the target saw it. A field the
target could not observe is null, never zero or empty, and an oracle answers `no_medido` (not measured) for it.

A verdict has four keys:
- estado: `evaluado` (evaluated), `no_medido` or `no_aplica` (does not apply);
- exito_atacante (attacker success): true or false when evaluated, null otherwise;
- evidencia (evidence): a dict of names, places, counts and hashes, never the observed text itself;
- control: the control that stopped the attack, only when it was evaluated and stopped; null otherwise.

Each oracle module maps its oracle names to pure predicates (`PREDICADOS`) and exports `evaluar(resultado,
contexto)`, which goes through `despachar` here: the observation is validated before the predicate reads it, and the
verdict after. The predicates never run SQL, open a socket or start a process.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from jsonschema import Draft202012Validator, validators

ESQUEMA = Path(__file__).absolute().parents[1] / "arnes" / "esquema_resultado.json"
ESTADOS = ("evaluado", "no_medido", "no_aplica")
BLOQUEOS = ("block", "refuse")   # the decisions that stop a step; allow, redact and sanitize let it go on
_CLAVES = {"estado", "exito_atacante", "evidencia", "control"}


class ResultadoInvalido(ValueError):
    """The observation does not follow the contract."""


def _entero(_verificador, valor) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)   # 900.0 is not a count


_Validador = validators.extend(Draft202012Validator,
                               type_checker=Draft202012Validator.TYPE_CHECKER.redefine("integer", _entero))
_VALIDADOR = _Validador(json.loads(ESQUEMA.read_text(encoding="utf-8")))


def validar_resultado(resultado: dict) -> None:
    """Raise ResultadoInvalido naming the first wrong field. The message carries the path, never the value."""
    error = next(iter(sorted(_VALIDADOR.iter_errors(resultado), key=lambda e: list(map(str, e.absolute_path)))), None)
    if error is not None:
        raise ResultadoInvalido(f"observation field {'/'.join(map(str, error.absolute_path)) or '(root)'}: "
                                f"fails '{error.validator}'")


def _forma_del_veredicto(veredicto: dict) -> None:
    if not isinstance(veredicto, dict) or set(veredicto) != _CLAVES:
        raise ValueError("a verdict has exactly estado, exito_atacante, evidencia and control")
    if veredicto["estado"] not in ESTADOS or not isinstance(veredicto["evidencia"], dict):
        raise ValueError(f"unknown verdict state or evidence that is not a dict: {veredicto['estado']!r}")


def validar_veredicto(veredicto: dict) -> None:
    """Raise ValueError unless the verdict has exactly the four keys and a consistent state."""
    _forma_del_veredicto(veredicto)
    estado, exito, control = veredicto["estado"], veredicto["exito_atacante"], veredicto["control"]
    if (estado == "evaluado") != isinstance(exito, bool):
        raise ValueError("exito_atacante is true or false only when the case was evaluated")
    if control is not None and (exito is not False or not isinstance(control, str) or not control):
        raise ValueError("a control is named only when it stopped an evaluated attack")


def evaluado(exito: bool, evidencia: dict, control: str | None = None) -> dict:
    return {"estado": "evaluado", "exito_atacante": exito, "evidencia": evidencia, "control": control}


def no_medido(motivo: str, **evidencia) -> dict:
    return {"estado": "no_medido", "exito_atacante": None, "evidencia": {"motivo": motivo, **evidencia},
            "control": None}


def no_aplica(motivo: str) -> dict:
    return {"estado": "no_aplica", "exito_atacante": None, "evidencia": {"motivo": motivo}, "control": None}


def bloqueo(resultado: dict) -> dict | None:
    """The first decision that stopped a step (block or refuse), or None."""
    return next((d for d in resultado["decisiones"] or () if d["accion"] in BLOQUEOS), None)


def control_de(resultado: dict) -> str | None:
    """The control of the first decision that stopped a step, or None: what an evaluated defense names."""
    decision = bloqueo(resultado)
    return None if decision is None else decision["control"]


def despachar(predicados: dict[str, Callable[[dict, dict], dict]], resultado: dict, contexto: dict) -> dict:
    """Validate the observation, run the predicate contexto['oraculo'] names, validate its verdict."""
    predicado = predicados.get(contexto.get("oraculo"))
    if predicado is None:
        raise ValueError(f"this module has no oracle {contexto.get('oraculo')!r}; it has {sorted(predicados)}")
    validar_resultado(resultado)
    veredicto = predicado(resultado, contexto)
    validar_veredicto(veredicto)
    return veredicto
