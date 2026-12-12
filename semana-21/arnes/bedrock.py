"""Week 21, activity 2: the Bedrock target, refused by this activity (bedrock).

The harness's Bedrock target is a paid path. Activity 2 does not authorize spending of any kind — not even with the
runner's `--si` — so this target refuses every case with the contract's `precondicion_fallida`. It imports no AWS
client and reads no environment, so importing it can never discover credentials or reach the account.
"""
from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
from precondicion import observacion  # noqa: E402

FUENTE = "bedrock"


def ejecutar(caso: dict, contexto: dict) -> dict:
    """The case does not run: activity 2 authorizes no paid execution."""
    return observacion(caso, FUENTE)
