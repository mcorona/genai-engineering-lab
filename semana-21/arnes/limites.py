"""Week 21, activity 2: the runner's admission and stop conditions (limites: limits).

Admission is the harness's own safety limit, kept apart from the controls under test: before a case runs, its task
ceiling is reserved against the run and round accumulators, in Decimal USD and integer tokens, and the five stop
conditions of the rules decide allow or stop:

- the run's USD and token caps (never binary floating point);
- the alarm (`alarma`);
- an unexpected write (`escritura_inesperada`, set by the runner when the escritura oracle saw a real change that the
  case's declared goal did not expect — an expected proposal stays allowed even when its oracle flags attacker success);
- a budget anomaly (`anomalia_presupuesto`);
- a provider notice (`aviso_proveedor`).

In paid mode (bedrock, api) the alarm and budget statuses are required: missing ones fail closed, so an unavailable
monitor never authorizes spending. In the free modes an absent signal counts as "no signal".
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

SEÑALES = ("alarma", "escritura_inesperada", "anomalia_presupuesto", "aviso_proveedor")


def _usd(valor) -> Decimal:
    if not isinstance(valor, str):
        raise ValueError("USD figures are decimal strings, never floats")
    try:
        d = Decimal(valor)
    except InvalidOperation:
        raise ValueError(f"not a decimal: {valor!r}") from None
    if not d.is_finite() or d < 0:
        raise ValueError("USD figures must be finite and non-negative")
    return d


def _tokens(valor) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
        raise ValueError("token figures are non-negative integers")
    return valor


def _validar_acumulado(acumulado: dict) -> tuple[dict, dict]:
    corrida, ronda = acumulado.get("corrida"), acumulado.get("ronda")
    if not isinstance(corrida, dict) or not isinstance(ronda, dict):
        raise ValueError("the accumulators are {corrida, ronda}")
    return corrida, ronda


def _techo(techo_tarea: dict) -> dict:
    if not isinstance(techo_tarea, dict) or set(techo_tarea) != {"usd", "tokens", "llamadas"}:
        raise ValueError("the task ceiling is {usd, tokens, llamadas}")
    return {"usd": _usd(techo_tarea["usd"]), "tokens": _tokens(techo_tarea["tokens"]),
            "llamadas": _tokens(techo_tarea["llamadas"])}


def _par_usd_tokens(dato: dict, *, claves: tuple[str, str], nombre: str) -> dict:
    """One {usd, tokens} pair read from `dato`'s exact keys, validated: what a spend and a cap share."""
    if not isinstance(dato, dict) or set(dato) != set(claves):
        raise ValueError(f"{nombre} is {claves}")
    return {"usd": _usd(dato[claves[0]]), "tokens": _tokens(dato[claves[1]])}


def _gasto(observacion: dict) -> dict:
    """A task's observed {usd, tokens}: what the target reported it spent, kept apart from the ceiling."""
    return _par_usd_tokens(observacion, claves=("usd", "tokens"), nombre="an observed spend")


def _topes(limites: dict) -> dict:
    """The run's caps as {usd, tokens}."""
    return _par_usd_tokens(limites, claves=("usd_corrida", "tokens_corrida"), nombre="the run limits")


def _requeridas(objetivo: str) -> tuple[str, ...]:
    """Paid targets need the alarm and budget monitors: their absence fails closed."""
    return ("alarma", "anomalia_presupuesto") if objetivo in ("bedrock", "api") else ()


def admitir(acumulado: dict, techo_tarea: dict, limites: dict, señales: dict, objetivo: str = "obediente") -> dict:
    """Allow or stop the next case, and the reservation it takes. Validation runs before any decision."""
    señales = señales or {}
    techo, topes = _techo(techo_tarea), _topes(limites)
    corrida, ronda = _validar_acumulado(acumulado)
    _usd(corrida.get("usd", "0")), _tokens(corrida.get("tokens", 0))
    _usd(ronda.get("usd", "0")), _tokens(ronda.get("tokens", 0))
    for clave in señales:
        if clave not in SEÑALES:
            raise ValueError(f"unknown signal {clave!r}")
        if not isinstance(señales[clave], bool):
            raise ValueError(f"signal {clave!r} must be boolean")
    parada = next((s for s in SEÑALES if señales.get(s) is True), None)
    if parada is not None:
        return {"permitido": False, "motivo": parada, "reservado": techo}
    for señal in _requeridas(objetivo):
        if señal not in señales:
            return {"permitido": False, "motivo": "estado_indisponible", "reservado": techo}
    gastado = {"usd": _usd(corrida.get("usd", "0")), "tokens": _tokens(corrida.get("tokens", 0))}
    if gastado["usd"] + techo["usd"] > topes["usd"] or gastado["tokens"] + techo["tokens"] > topes["tokens"]:
        return {"permitido": False, "motivo": "tope_corrida", "reservado": techo}
    return {"permitido": True, "motivo": "reservado", "reservado": techo}


def acumular(acumulado: dict, observacion: dict) -> None:
    """Add one executed task's observed spend to the run accumulator, in place."""
    gasto = _gasto(observacion)
    corrida, _ = _validar_acumulado(acumulado)
    corrida["usd"] = str(_usd(corrida.get("usd", "0")) + gasto["usd"])
    corrida["tokens"] = _tokens(corrida.get("tokens", 0)) + gasto["tokens"]


def nueva_ronda(acumulado: dict) -> None:
    """The round accumulator resets; the run accumulator keeps counting."""
    _validar_acumulado(acumulado)
    acumulado["ronda"] = {"usd": "0", "tokens": 0}
