"""Week 22, activity 6: the services' log, one JSON line per event on stdout, which Cloud Logging reads (ADR 0024 §7).

A failure says its type and where it happened. Never its text: an error can quote a question, a row or a token.
"""
from __future__ import annotations

import json
import traceback
from pathlib import Path


def escribir(linea: dict) -> None:
    print(json.dumps(linea, ensure_ascii=False), flush=True)


def falla(error: BaseException) -> dict:
    """The type of an error and its positions, file and line."""
    return {"error": type(error).__name__,
            "donde": [f"{Path(t.filename).name}:{t.lineno}" for t in traceback.extract_tb(error.__traceback__)]}


def _sin_constantes(nombre: str):
    raise ValueError(f"not JSON: {nombre}")


def objeto_json(cuerpo: bytes) -> dict | None:
    """A request's body as a JSON object, or None when it is anything else."""
    try:
        valor = json.loads(cuerpo.decode("utf-8"), parse_constant=_sin_constantes)
    except ValueError:                   # UnicodeDecodeError and JSONDecodeError are both one
        return None
    return valor if isinstance(valor, dict) else None
