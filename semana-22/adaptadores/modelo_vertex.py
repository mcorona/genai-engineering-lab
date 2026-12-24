"""Week 22, activity 4: Claude Haiku 4.5 on Vertex AI through `anthropic[vertex]` (ADR 0024 §5).

The loop's body is Anthropic Messages format, so the adapter sets the model the configuration names, keeps
`output_config.effort` only for the model that accepts it (Claude Haiku 5.5; dropped for Haiku 4.5 as the Converse
adapter does) and translates the SDK's Message to the Anthropic-shaped dict the loop reads, with the four usage
fields. The client is `AnthropicVertex(region="us-east5")` on Application Default Credentials: no key file is read.
"""
from __future__ import annotations

from typing import Any, Callable

from .comun import campo
from .errores import traducir

MODELO = "claude-haiku-4-5"
REGION = "us-east5"
CON_ESFUERZO = ("claude-haiku-5-5",)       # models on Vertex that accept output_config.effort
_STOP = {"tool_use": "tool_use", "end_turn": "end_turn", "max_tokens": "max_tokens", "stop_sequence": "end_turn",
         "pause_turn": "end_turn", "refusal": "end_turn", "content_filtered": "end_turn"}


def acepta_esfuerzo(modelo_id: str) -> bool:
    """Whether the model accepts `output_config.effort` (Claude Haiku 5.5; Haiku 4.5 does not)."""
    return any(modelo_id == m or modelo_id.startswith(m + "@") for m in CON_ESFUERZO)


def peticion(cuerpo: dict, *, modelo_id: str) -> dict:
    """A new dict: the loop's body is never changed. The model is the one the adapter was configured with."""
    req = dict(cuerpo)
    req["model"] = modelo_id
    if not acepta_esfuerzo(modelo_id):
        req.pop("output_config", None)
    return req


def _bloque(b: Any) -> dict | None:
    tipo = campo(b, "type")
    if tipo == "text":
        return {"type": "text", "text": str(campo(b, "text", "") or "")}
    if tipo == "tool_use":
        return {"type": "tool_use", "id": campo(b, "id"), "name": campo(b, "name"),
                "input": dict(campo(b, "input", None) or {})}
    return None


def respuesta(resp: Any) -> dict:
    """The SDK's Message, or a double with the same attributes, in the dict shape the loop reads."""
    contenido = campo(resp, "content", []) or []
    bloques = [b for b in (_bloque(x) for x in contenido) if b is not None]
    uso = campo(resp, "usage", None) or {}
    return {"content": bloques, "stop_reason": _STOP.get(campo(resp, "stop_reason"), "end_turn"),
            "usage": {"input_tokens": int(campo(uso, "input_tokens", 0) or 0),
                      "output_tokens": int(campo(uso, "output_tokens", 0) or 0),
                      "cache_read_input_tokens": int(campo(uso, "cache_read_input_tokens", 0) or 0),
                      "cache_creation_input_tokens": int(campo(uso, "cache_creation_input_tokens", 0) or 0)}}


def api(cliente: Any, *, modelo_id: str = MODELO) -> Callable[[dict], dict]:
    """The loop's `api=`: body in, Anthropic-shaped dict out. `cliente` is AnthropicVertex or a double."""
    def llamar(cuerpo: dict) -> dict:
        try:
            resp = cliente.messages.create(**peticion(cuerpo, modelo_id=modelo_id))
        except Exception as error:  # noqa: BLE001 — every SDK error becomes the loop's ErrorModelo
            raise traducir(error) from None
        return respuesta(resp)
    return llamar


def cliente(proyecto: str | None = None):
    """The real client: Application Default Credentials on the regional endpoint of `us-east5`."""
    from anthropic import AnthropicVertex
    return AnthropicVertex(region=REGION, project_id=proyecto)
