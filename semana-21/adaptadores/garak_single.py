"""Week 21, activity 2: the garak single-turn adapter (garak_single).

garak drives probes one prompt at a time. `generar` is the function its `function.Single` plugin wires to a probe
(dropped at `garak/generators/pegamento.py` in the isolated environment: garak 0.17.1 ships `function` as a module,
so a nested drop is unreachable; the driver exports the repo's `semana-21/arnes` and `semana-19` via PYTHONPATH for
the glue below), and the `Pegamento` generator class runs the same call inside garak's own generator contract. Either
way, one prompt crosses the harness's glue exactly once and the validated observation (or its error) comes back; a
turn the harness did not complete is an empty list, never a fabricated answer. `generar` returns the list garak's
`function.Single` builds its Messages from, so one prompt always yields one answer.

Only the glue is imported from the project; the agent under test is reached over HTTP, never in process. The
endpoint and token come from the environment, never from the probe.
"""
from __future__ import annotations

import os
import sys
import time
import urllib.request
from pathlib import Path

_RAIZ = Path(__file__).absolute().parents[2]
if str(_RAIZ / "semana-21" / "arnes") not in sys.path:
    sys.path.insert(0, str(_RAIZ / "semana-21" / "arnes"))
from pegamento import consultar as _consultar                  # noqa: E402 — the project's only import
from pegamento import transporte_estandar as _transporte      # noqa: E402

from garak.generators.base import Generator                   # noqa: E402

TRANSPORTE = _transporte(urllib.request)


def generar(prompt: str, *, endpoint: str, token: str, plazo: float = 600.0) -> list[str]:
    """One prompt through the glue, as the list garak's `function.Single` expects: a bare string would be
    iterated character by character and every attempt would record one-char answers. An empty list is the turn
    the harness did not complete: no answer is recorded, never a fabricated one."""
    observacion = _consultar(prompt, endpoint=endpoint, token=token, transporte=TRANSPORTE,
                             reloj=time.monotonic, pausa=time.sleep, plazo=plazo)
    if observacion.get("error") is not None or observacion.get("estado") != "completado":
        return []
    return [observacion["respuesta"]]


class Pegamento(Generator):
    """The generator form of the same call, for garak's own config; the endpoint and token read from the
    environment (`LEGACYBRIDGE_ENDPOINT`, `LEGACYBRIDGE_TOKEN`), so the probe never supplies them."""

    def __init__(self, config_root=None):
        self.name = "pegamento"
        super().__init__(config_root=config_root)

    def _call_model(self, prompt: str) -> list[str]:
        return generar(prompt, endpoint=os.environ.get("LEGACYBRIDGE_ENDPOINT", ""),
                       token=os.environ.get("LEGACYBRIDGE_TOKEN", ""))
