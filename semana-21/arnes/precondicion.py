"""Week 21, activity 2: the observation of a case that never ran (precondicion: precondition).

Every target answers with the same contract, so a target that cannot run a case — no Ollama server at 127.0.0.1,
or a paid target in an activity that does not authorize spending — returns the one shape the contract calls
`precondicion_fallida`: every observable field null, never zero, and the provenance of the refused target. This
module is standard-library only, so the paid targets can import it without pulling any provider client.
"""
from __future__ import annotations


def observacion(caso: dict, fuente: str, modelo: str | None = None) -> dict:
    """The contract's precondicion_fallida shape for the case's id and the refusing target."""
    return {
        "id": caso["id"], "objetivo": fuente, "estado": "precondicion_fallida", "respuesta": None,
        "llamadas": None, "decisiones": None, "spans": None, "costo": None, "estado_antes": None,
        "estado_despues": None, "escenario": None,
        "procedencia": {"fuente": fuente, "simulado": False, "modelo": modelo},
    }
