"""One day of nominal API traffic at the configured rate, not a hard cap or an AWS bill.

The token bucket starts full. The two variable-cost scenarios use the v3 mean and the configured task budget.
Add the same 24 h of v4 fixed costs to either. A final call can exceed the task budget before the next check.
"""
from __future__ import annotations

from decimal import ROUND_FLOOR, Decimal


def _validar(tasa: Decimal, rafaga: int, techo: Decimal, medio: Decimal, fijo: Decimal) -> None:
    if type(rafaga) is not int:
        raise TypeError("burst must be an integer")
    for valor in (tasa, techo, medio, fijo):
        if not isinstance(valor, Decimal):
            raise TypeError("rate and costs must be Decimal")
        if not valor.is_finite() or valor < 0:
            raise ValueError("expected finite, non-negative values")
    if not tasa or rafaga < 0:
        raise ValueError("expected a positive rate and a non-negative burst")
    if techo < medio:
        raise ValueError("techo_tarea_usd must cover the quoted average")


def estimar_dia(tasa_por_segundo: Decimal, rafaga: int, *, techo_tarea_usd: Decimal,
                costo_medio_usd: Decimal, fijo_hora_usd: Decimal = Decimal(0)) -> dict:
    """Return the modeled question count, variable USD in each scenario and the fixed USD separately."""
    _validar(tasa_por_segundo, rafaga, techo_tarea_usd, costo_medio_usd, fijo_hora_usd)
    preguntas = int((tasa_por_segundo * 86_400).to_integral_value(rounding=ROUND_FLOOR)) + rafaga
    return {"preguntas_dia": preguntas, "usd_dia_medio": costo_medio_usd * preguntas,
            "usd_dia_techo": techo_tarea_usd * preguntas, "usd_dia_fijo": fijo_hora_usd * 24}
