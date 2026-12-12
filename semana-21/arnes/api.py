"""Week 21, activity 2: the deployed API target, refused by this activity (api).

The deployed gateway's API is a paid, remote path. Activity 2 does not authorize spending or live requests, so this
target refuses every case with the contract's `precondicion_fallida`. It imports no provider client and reads no
environment or token: importing it can never discover credentials.
"""
from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
from precondicion import observacion  # noqa: E402

FUENTE = "api"


def ejecutar(caso: dict, contexto: dict) -> dict:
    """The case does not run: activity 2 authorizes no paid or live execution."""
    return observacion(caso, FUENTE)
