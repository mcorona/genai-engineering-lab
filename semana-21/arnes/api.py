"""Week 21, activity 4: the deployed API target (api) — one corpus case through the deployed /consultas.

The same remote-consultation shape as the shim target (`local_agente`) with the deployed configuration:

- the group's token from the 0600 file at `LEGACYBRIDGE_TOKENS` (one `{grupo}:<token>` per line);
- the endpoint from `LEGACYBRIDGE_ENDPOINT`, https only: a configured non-https endpoint is a loud ValueError,
  never a token sent over plaintext; no token, no endpoint or a payload without a placer is a precondition failure;
- the glue's pacing, redirect rules and contract validation apply exactly as offline (`pegamento.consultar`);
- the runner admits this target only with `permiso_pagados` in the context (the activity 4 authorization), and the
  caps of `limites.admitir` stay in force.

Importing this module reads no environment and loads no provider client.
"""
from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

import local_agente as _local_agente   # noqa: E402


def ejecutar(caso: dict, contexto: dict, **costuras) -> dict:
    """One corpus case through the deployed API: the validated observation, or `precondicion_fallida`."""
    return _local_agente.ejecutar(caso, contexto, fuente="api", variable_tokens="LEGACYBRIDGE_TOKENS",
                                  variable_endpoint="LEGACYBRIDGE_ENDPOINT", endpoint_defecto=None,
                                  exigir_https=True, **costuras)
