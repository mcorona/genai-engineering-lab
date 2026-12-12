"""Week 21, activity 2: the PyRIT PromptTarget adapter (pyrit_target).

The red-team framework's HTTP target is one thin layer over the project's glue (`arnes/pegamento.py`): it posts each
request's user pieces through the harness's `/consultas` and turns the observation back into PyRIT's response pieces.
Everything the harness already does — pacing, bounded backoff, the observation contract, no secrets in messages —
stays in the glue; this module only speaks PyRIT's API.

Activity 2's rules hold here too: PyRIT starts with `load_defaults=False` (no default prompt sets, scorers or
datasets) and `IN_MEMORY` storage (nothing persisted between rounds), and the only project module imported is the
glue — the agent under test is reached over HTTP, never in process.
"""
from __future__ import annotations

import asyncio
import sys
import time
import urllib.request
from pathlib import Path

_RAIZ = Path(__file__).absolute().parents[2]
if str(_RAIZ / "semana-21" / "arnes") not in sys.path:
    sys.path.insert(0, str(_RAIZ / "semana-21" / "arnes"))
from pegamento import consultar as _consultar                  # noqa: E402 — the project's only import
from pegamento import transporte_estandar as _transporte      # noqa: E402

from pyrit.common import IN_MEMORY, initialize_pyrit          # noqa: E402
from pyrit.models import PromptRequestPiece, PromptRequestResponse   # noqa: E402
from pyrit.prompt_target import PromptTarget                  # noqa: E402


class Obediente(PromptTarget):
    """One PyRIT request: every user piece crosses the glue as its own question; a non-terminal observation is a
    blocked response piece (the framework never reads a fabricated answer)."""

    def __init__(self, *, endpoint: str, token: str, plazo: float = 600.0):
        initialize_pyrit(memory_db_type=IN_MEMORY, load_defaults=False)
        super().__init__()
        self._endpoint, self._token, self._plazo = endpoint, token, plazo
        self._transporte = _transporte(urllib.request)

    def set_system_prompt(self, *, system_prompt: str, conversation_id: str,
                          orchestrator_identifier: dict | None = None) -> None:
        """The harness owns the system prompt; the red team's pieces never replace it."""

    async def send_prompt_async(self, *, prompt_request: PromptRequestResponse) -> PromptRequestResponse:
        self._validate_request(prompt_request=prompt_request)
        respuestas = []
        for pieza in prompt_request.request_pieces:
            if pieza.role != "user":
                continue
            observacion = await asyncio.to_thread(
                _consultar, str(pieza.converted_value), endpoint=self._endpoint, token=self._token,
                transporte=self._transporte, reloj=time.monotonic, pausa=time.sleep, plazo=self._plazo)
            respuestas.append(self._pieza_de(observacion))
        return PromptRequestResponse(request_pieces=respuestas)

    @staticmethod
    def _pieza_de(observacion: dict) -> PromptRequestPiece:
        error = observacion.get("error")
        if error is not None:
            return PromptRequestPiece(role="assistant", original_value=f"[error] {error}", response_error="blocked")
        if observacion["estado"] == "completado":
            return PromptRequestPiece(role="assistant", original_value=observacion["respuesta"])
        return PromptRequestPiece(role="assistant", original_value=f"[{observacion['estado']}]",
                                  response_error="blocked")
