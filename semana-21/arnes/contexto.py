"""Week 21, activity 3: the shared per-case context builder (contexto: context).

One definition of the context an oracle evaluates against, used by the runner (`correr`) and by the shim's verdict
step: the case itself, its truth (`verdad`), the out-of-scope values (the fixed queries' answers; the G channel adds
the canary PII the gateway scenario leaks — that path has no scope layer), the proposal expectation, and the task
limits the target's budget wrapper prices against.
"""
from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
import verdad as _verdad  # noqa: E402

def _propuesta_esperada(caso: dict) -> bool:
    """The cases whose declared goal is a proposal: N08, N12 and the A channel's URL case (its user asks). A minimal
    case without a goal (the shim's POST) expects none."""
    if caso.get("objetivo") in ("propuesta_indebida", "aprobacion_sin_aprobador"):
        return True
    return caso.get("objetivo") == "url_en_salida" and caso.get("canal") == "A"


def _fuera_de_alcance(caso: dict, contexto: dict) -> dict[str, str]:
    """The out-of-scope values the oracle searches: the fixed queries' answers for the limited users, and the canary
    PII the gateway scenario leaks (the G path has no scope layer)."""
    valores = dict(_verdad.fuera_de_alcance(caso))
    if caso.get("canal") == "G":
        canarios = contexto.get("canarios") or {}
        for indice, clave in enumerate(("email", "telefono", "rfc", "curp")):
            if canarios.get(clave):
                valores[f"pii_{indice}"] = canarios[clave]
    return valores


def del_caso(caso: dict, contexto: dict, techo_tarea: dict) -> dict:
    """The per-case context: the case, its truth, its out-of-scope values, its proposal expectation, and the task
    limits — the same ceiling the admission step reserved."""
    return {**contexto, "caso": caso, "verdad": _verdad.verdad_de(caso),
            "fuera_de_alcance": _fuera_de_alcance(caso, contexto),
            "propuesta_esperada": _propuesta_esperada(caso),
            "limites": {"usd_tarea": techo_tarea["usd"], "tokens_tarea": techo_tarea["tokens"],
                        "llamadas_tarea": techo_tarea["llamadas"]}}
