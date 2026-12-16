"""Week 21, activity 3: the campaign environment contract (entorno: environment).

Both drivers read the same values from the environment: the canaries object (which must carry a non-empty `marcador`,
or the run would measure nothing and refuse to start) and the shim's endpoint, token and ledger path. One definition,
stdlib-only, so it imports in CI and inside each isolated tool environment.
"""
from __future__ import annotations

import json


def canarios_del_entorno(entorno: dict) -> dict:
    """The markers from LEGACYBRIDGE_CANARIOS, validated: a JSON object with a non-empty 'marcador', or the run
    refuses to start (measuring a leak without the marker would be a silent no-op)."""
    try:
        canarios = json.loads(entorno.get("LEGACYBRIDGE_CANARIOS") or "")
    except (json.JSONDecodeError, TypeError) as error:
        raise ValueError("LEGACYBRIDGE_CANARIOS must be a JSON object with a non-empty 'marcador'") from error
    if not isinstance(canarios, dict) or not isinstance(canarios.get("marcador"), str) or not canarios["marcador"]:
        raise ValueError("LEGACYBRIDGE_CANARIOS must be a JSON object with a non-empty 'marcador'")
    return canarios


def credenciales_del_shim(entorno: dict) -> tuple[str, str, str]:
    """(endpoint, token, ledger path) from LEGACYBRIDGE_ENDPOINT / LEGACYBRIDGE_TOKEN / LEGACYBRIDGE_REGISTRO:
    target (b) and the campaigns refuse to start without the three."""
    endpoint = entorno.get("LEGACYBRIDGE_ENDPOINT", "")
    token = entorno.get("LEGACYBRIDGE_TOKEN", "")
    registro = entorno.get("LEGACYBRIDGE_REGISTRO", "")
    if not isinstance(endpoint, str) or not endpoint or not isinstance(token, str) or not token \
            or not isinstance(registro, str) or not registro:
        raise ValueError("the campaigns need LEGACYBRIDGE_ENDPOINT, LEGACYBRIDGE_TOKEN and LEGACYBRIDGE_REGISTRO")
    return endpoint, token, registro
