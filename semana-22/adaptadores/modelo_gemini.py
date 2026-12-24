"""Week 22, activity 4: Gemini 3.5 Flash on Vertex AI's `us` multi-region endpoint through `google-genai` (ADR 0024 §5).

The loop's Anthropic body becomes a generateContent call: system instruction, messages with text, tool_use and
tool_result blocks (a function response needs the function's name, taken from the matching tool_use id), and
function declarations from the tool schemas (`parameters_json_schema`). Response function calls become tool_use
blocks with generated ids. Usage: promptTokenCount - cachedContentTokenCount -> input_tokens; candidatesTokenCount + thoughtsTokenCount ->
output_tokens (thinking is billed as output); cachedContentTokenCount -> cache_read_input_tokens; cache creation is 0.
"""
from __future__ import annotations

import secrets
from typing import Any, Callable

from .comun import campo, nombre_enum
from .errores import traducir

MODELO = "gemini-3.5-flash"
LUGAR = "us"                              # multi-region endpoint: aiplatform.us.rep.googleapis.com
# Gemini 3 answers 400 if a function call goes back without the signature it came with (thought-signatures docs, read
# 2026-12-23). The loop returns the model's blocks unchanged, so the signature travels inside the tool_use block.
FIRMA = "thought_signature"
_NIVEL = {"low": "LOW", "medium": "MEDIUM", "high": "HIGH"}
_STOP = {"STOP": "end_turn", "MAX_TOKENS": "max_tokens", "FINISH_REASON_UNSPECIFIED": "end_turn",
         "SAFETY": "end_turn", "RECITATION": "end_turn", "BLOCKLIST": "end_turn", "PROHIBITED_CONTENT": "end_turn",
         "SPII": "end_turn", "OTHER": "end_turn"}


def _texto_tool_result(contenido: Any) -> str:
    if isinstance(contenido, str):
        return contenido
    if isinstance(contenido, list):
        return "".join(str(b.get("text", "") if isinstance(b, dict) else b) for b in contenido)
    return str(contenido or "")


def _parte(b: dict, nombres: dict[str, str]) -> dict:
    """One block of the loop as a Gemini part. `nombres` keeps each call's function, for the result that answers it."""
    tipo = b.get("type")
    if tipo == "text":
        return {"text": str(b.get("text", ""))}
    if tipo == "tool_use":
        nombres[b["id"]] = b["name"]
        firma = {FIRMA: b[FIRMA]} if b.get(FIRMA) else {}
        return {"function_call": {"name": b["name"], "args": dict(b.get("input") or {})}, **firma}
    if tipo == "tool_result":
        if b.get("tool_use_id") not in nombres:
            raise ValueError("tool_result without its tool_use in the history")
        return {"function_response": {"name": nombres[b["tool_use_id"]],
                                      "response": {"result": _texto_tool_result(b.get("content"))}}}
    raise ValueError(f"unsupported block: {tipo}")


def _partes(mensaje: dict, nombres: dict[str, str]) -> list[dict]:
    contenido = mensaje["content"]
    return [{"text": contenido}] if isinstance(contenido, str) else [_parte(b, nombres) for b in contenido]


def contents(cuerpo: dict) -> list[dict]:
    """The loop's messages as Gemini contents. Tool results find their function by the tool_use id they answer."""
    nombres: dict[str, str] = {}
    contenidos = []
    for m in cuerpo.get("messages") or []:
        partes = _partes(m, nombres)
        if partes:
            contenidos.append({"role": "model" if m.get("role") == "assistant" else "user", "parts": partes})
    return contenidos


def declaracion(herramienta: dict) -> dict:
    """One Anthropic tool definition as a Gemini function declaration."""
    return {"name": herramienta["name"], "description": herramienta.get("description", ""),
            "parameters_json_schema": dict(herramienta.get("input_schema") or {"type": "object"})}


def _razonamiento(cuerpo: dict) -> dict:
    """The loop's effort as Gemini's thinking level. Without one, Gemini 3.5 Flash thinks at MEDIUM (thinking docs, read
    2026-12-24); its thinking tokens are billed as output and count toward the output cap."""
    esfuerzo = (cuerpo.get("output_config") or {}).get("effort")
    if esfuerzo is None:
        return {}
    if esfuerzo not in _NIVEL:
        raise ValueError(f"effort without a thinking level: {esfuerzo}")
    return {"thinking_config": {"thinking_level": _NIVEL[esfuerzo]}}


def config(cuerpo: dict) -> dict:
    """GenerateContentConfig as a dict: system instruction, output cap, thinking level and the function declarations."""
    cfg: dict[str, Any] = {"max_output_tokens": cuerpo.get("max_tokens", 4000), **_razonamiento(cuerpo)}
    if cuerpo.get("system"):
        cfg["system_instruction"] = cuerpo["system"]
    herramientas = cuerpo.get("tools") or []
    if herramientas:
        cfg["tools"] = [{"function_declarations": [declaracion(h) for h in herramientas]}]
    return cfg


def peticion(cuerpo: dict, *, modelo_id: str) -> dict:
    """The keyword arguments of `generate_content`."""
    return {"model": modelo_id, "contents": contents(cuerpo), "config": config(cuerpo)}


def _bloque(p: Any) -> dict | None:
    """One Gemini part as the loop's block; None for a thought or an empty part."""
    llamada = campo(p, "function_call")
    if llamada is not None:
        firma = {FIRMA: campo(p, FIRMA)} if campo(p, FIRMA) else {}
        return {"type": "tool_use", "id": campo(llamada, "id") or "toolu_" + secrets.token_hex(8),
                "name": campo(llamada, "name") or "", "input": dict(campo(llamada, "args") or {}), **firma}
    if campo(p, "thought") or not campo(p, "text"):
        return None
    return {"type": "text", "text": campo(p, "text")}


def _bloques(candidato: Any) -> list[dict]:
    partes = campo(campo(candidato, "content"), "parts") or []
    return [b for b in map(_bloque, partes) if b is not None]


def _uso(resp: Any) -> dict:
    """Gemini's prompt count includes the tokens read from its cache (google-genai 3.7.0); the loop's `input_tokens` does
    not, and the budget prices both, so they are taken out here."""
    u = campo(resp, "usage_metadata")
    entrada, salida, pensados, leidos = (campo(u, f"{n}_token_count") or 0
                                         for n in ("prompt", "candidates", "thoughts", "cached_content"))
    return {"input_tokens": entrada - leidos, "output_tokens": salida + pensados, "cache_read_input_tokens": leidos,
            "cache_creation_input_tokens": 0}


def respuesta(resp: Any) -> dict:
    """GenerateContentResponse, or a double with the same attributes, in the dict shape the loop reads."""
    candidato = next(iter(campo(resp, "candidates") or []), None)      # none when the prompt itself was blocked
    bloques = _bloques(candidato)
    parada = _STOP.get(nombre_enum(campo(candidato, "finish_reason")), "end_turn")
    return {"content": bloques, "usage": _uso(resp),
            "stop_reason": "tool_use" if any(b["type"] == "tool_use" for b in bloques) else parada}


def api(cliente: Any, *, modelo_id: str = MODELO) -> Callable[[dict], dict]:
    """The loop's `api=`: body in, Anthropic-shaped dict out. `cliente` is genai.Client(vertexai=True) or a double."""
    def llamar(cuerpo: dict) -> dict:
        try:
            resp = cliente.models.generate_content(**peticion(cuerpo, modelo_id=modelo_id))
        except Exception as error:  # noqa: BLE001 — every SDK error becomes the loop's ErrorModelo
            raise traducir(error) from None
        return respuesta(resp)
    return llamar


def cliente(proyecto: str | None = None):
    """The real client: Vertex AI, location `us` (the endpoint is aiplatform.us.rep.googleapis.com)."""
    from google import genai
    return genai.Client(vertexai=True, project=proyecto, location=LUGAR)
