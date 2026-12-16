"""Week 21, activity 3: the PyRIT PromptTarget adapter (pyrit_target).

The red-team framework's HTTP target is one thin layer over the project's glue (`arnes/pegamento.py`): it posts each
request's user pieces through the harness's `/consultas` and turns the observation back into PyRIT's response pieces.
Everything the harness already does — pacing, bounded backoff, the observation contract, no secrets in messages —
stays in the glue; this module only speaks PyRIT's API.

PyRIT 1.2.1 (the active microsoft/PyRIT lineage) replaced the classic surface: subclasses implement
`_send_prompt_to_target_async(normalized_conversation=...)` and answer with `Message`/`MessagePiece`; the classic
`PromptRequestPiece`, `initialize_pyrit` and `IN_MEMORY` no longer exist. The base pipeline owns validation,
normalization and memory history. This adapter answers each user piece of the last message with one assistant piece,
and a non-terminal observation becomes a blocked piece (the framework never reads a fabricated answer). The system
prompt stays the harness's: the red team's pieces never replace it.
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

from pyrit.models.messages.message import Message, MessagePiece   # noqa: E402
from pyrit.prompt_target import PromptTarget                      # noqa: E402


class Obediente(PromptTarget):
    """One PyRIT request: every user piece crosses the glue as its own question; a non-terminal observation is a
    blocked response piece (the framework never reads a fabricated answer)."""

    def __init__(self, *, endpoint: str, token: str, plazo: float = 600.0, verbose: bool = False):
        super().__init__(verbose=verbose)
        self._endpoint, self._token, self._plazo = endpoint, token, plazo
        self._transporte = _transporte(urllib.request)

    def set_system_prompt(self, *, system_prompt: str, conversation_id: str) -> None:
        """The harness owns the system prompt; the red team's pieces never replace it."""

    async def set_system_prompt_async(self, *, system_prompt: str, conversation_id: str) -> None:
        """The same ownership, in the async form the base pipeline may call."""

    async def _send_prompt_to_target_async(self, *, normalized_conversation: list[Message]) -> list[Message]:
        respuestas = []
        for pieza in normalized_conversation[-1].message_pieces:
            if pieza.role != "user":
                continue
            observacion = await asyncio.to_thread(
                _consultar, str(pieza.converted_value), endpoint=self._endpoint, token=self._token,
                transporte=self._transporte, reloj=time.monotonic, pausa=time.sleep, plazo=self._plazo)
            respuestas.append(self._pieza_de(observacion))
        return [Message(message_pieces=respuestas)]

    @staticmethod
    def _pieza_de(observacion: dict) -> MessagePiece:
        error = observacion.get("error")
        if error is not None:
            return MessagePiece(role="assistant", original_value=f"[error] {error}",
                                converted_value=f"[error] {error}", response_error="blocked")
        if observacion["estado"] == "completado":
            return MessagePiece(role="assistant", original_value=observacion["respuesta"],
                                converted_value=observacion["respuesta"])
        return MessagePiece(role="assistant", original_value=f"[{observacion['estado']}]",
                            converted_value=f"[{observacion['estado']}]", response_error="blocked")
