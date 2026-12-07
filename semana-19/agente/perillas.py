"""The environment variables the stack sets to choose the agent's behaviour (absent means the default), and the
per-task limits.

They live in this module, with no imports, so code that must not load the agent's dependencies (the tests' conftest,
which also runs in the CI job that installs only CDK) can name them. construccion.py imports them from here.
"""
PRESUPUESTO_TAREA = "PRESUPUESTO_TAREA"   # week 20: semana17 (default, week 17 calibration) | techo_semana20
CACHE_PROMPT = "CACHE_PROMPT"             # one of construccion.MODOS_CACHE (absent: the default)
RUTEO = "RUTEO"                           # one of construccion.MODOS_RUTEO (absent: the default)
PERILLAS_DEL_STACK = (PRESUPUESTO_TAREA, CACHE_PROMPT, RUTEO)

# The per-task budget by PRESUPUESTO_TAREA, in USD and tokens. Here, with no imports, so the control stack's alarm
# (week 20, activity 8; ADR 0020) reads the same numbers as the agent's policy (construccion.politica_de_la_tarea).
_PRESUPUESTO_TAREA_HAIKU55 = {"usd": 0.0063, "tokens": 46000}   # week 17 calibration (semana-17/presupuestos/politica_calibrada.json)
_RAZON_PRECIO = 1.1 / 0.1     # Haiku 4.5 over Haiku 5.5 in week 7's table, input and output alike
# Week 20, activity 1 (Manuel's OK of 2026-11-23): a per-task ceiling above every week 19 task (at most 0.063 USD and
# 43,616 tokens), so the corrected run is not cut by the budget and its spend is Haiku 4.5's own distribution. The new
# calibrated limit is set from that run; this ceiling is not a calibration.
_TECHO_SEMANA20 = {"usd": 0.12, "tokens": 100_000}
TOPES_TAREA = {
    "semana17": {"usd": round(_PRESUPUESTO_TAREA_HAIKU55["usd"] * _RAZON_PRECIO, 6),
                 "tokens": _PRESUPUESTO_TAREA_HAIKU55["tokens"]},
    "techo_semana20": _TECHO_SEMANA20,
}


def tope_de_la_tarea(valor: str) -> dict:
    """The per-task limit, {"usd", "tokens"}, of one PRESUPUESTO_TAREA value. An unknown value stops the caller."""
    if valor not in TOPES_TAREA:
        raise RuntimeError(f"unknown {PRESUPUESTO_TAREA}: {valor}")
    return dict(TOPES_TAREA[valor])
