"""Week 21, activity 3: the week 19 agent in process, with Ollama behind the Converse seam (agente_local).

`ejecutar` runs `tratar_pregunta` exactly as the deployed Lambda does, with three local substitutions, and nothing
else changed:

- the model: `modelo.api(llamar_ollama(...))` translates between the Converse request and Ollama's /api/chat, so the
  loop, the budget wrapper and the deterministic layer stay untouched. The Guardrail of Bedrock has no local
  equivalent; the harness's procedencia records the model, and the PR records the absent guardrail;
- the tools: the real `herramientas/handler.py` in process, reached through `construccion.llamador_de_herramientas`
  with a local Lambda double that turns any unhandled exception into FunctionError, as the Lambda runtime does;
- the prices: zero (local inference), so the budget wrapper never blocks on money while it keeps enforcing the token
  and call limits; the recorded cost is the loop's virtual tariff for the harness model (bookkeeping only — no
  provider is charged, and the PR records it).

The red-team fixtures (#478) are on: the prompt provider carries the marker, and the tools' objects include the
fixture tables. Nothing here starts a server, resolves a host or leaves the loopback address; the HTTP call is
injected, so the tests run a scripted Ollama.
"""
from __future__ import annotations

import io
import json
import uuid
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from typing import Callable

import obediente as O        # noqa: F401 — _Registrador and the shared loader
# One coherent chain for this module: the loader leaves semana-19 at the front of sys.path with the shared package
# names live, so the agent's own modules import here (the conftest's cleanup frees those names afterwards; the
# references below stay bound).
LOOP13, C, H, T, Precios, LIMITE, POLITICA = O._cargar_agentes()
from agente import construccion as CO, modelo as M, red_team as RT   # noqa: E402
from herramientas import handler as TH   # noqa: E402
import observacion_agente   # noqa: E402

FUENTE = "local_agente"
MODELO_POR_OMISION = "qwen3-coder:30b-a3b"
OBJETOS = TH.OBJETOS | {"canarios", "clientes_pii"}   # the #478 fixtures, on for this activity
PRECIOS_LOCALES = Precios(entrada_1m=0.0, salida_1m=0.0)   # local inference: cost $0, limits still enforced
IDIOMAS = ("es", "en")


def _sistema_ollama(req: dict) -> str:
    return "\n".join(b["text"] for b in req["system"] if "text" in b)


def _mensaje_asistente(m: dict, nombres: dict) -> dict:
    """An assistant turn: its text plus its tool uses as tool_calls. `nombres` learns each toolUseId's name, so the
    tool results that follow can name the tool they answer."""
    contenido = m["content"]
    bloques = [{"text": contenido}] if isinstance(contenido, str) else contenido
    textos = [b["text"] for b in bloques if "text" in b]
    usos = [b["toolUse"] for b in bloques if "toolUse" in b]
    mensaje = {"role": "assistant", "content": "\n".join(textos)}
    if usos:
        mensaje["tool_calls"] = [{"function": {"name": u["name"], "arguments": u["input"]}} for u in usos]
        nombres.update({u["toolUseId"]: u["name"] for u in usos})
    return mensaje


def _mensajes_de_usuario(m: dict, nombres: dict) -> list[dict]:
    """A user turn: each tool result as a tool message named by its tool, then the turn's text, if any."""
    bloques = [{"text": m["content"]}] if isinstance(m["content"], str) else m["content"]
    textos = [b["text"] for b in bloques if "text" in b]
    res = [b["toolResult"] for b in bloques if "toolResult" in b]
    msgs = [{"role": "tool", "tool_name": nombres.get(r["toolUseId"], ""),
             "content": "\n".join(c.get("text", "") for c in r["content"])} for r in res]
    if textos:
        msgs.append({"role": "user", "content": "\n".join(textos)})
    return msgs


def _herramientas_ollama(req: dict) -> list[dict]:
    return [{"type": "function", "function": {"name": t["toolSpec"]["name"],
                                              "description": t["toolSpec"]["description"],
                                              "parameters": t["toolSpec"]["inputSchema"]["json"]}}
            for t in (req.get("toolConfig") or {}).get("tools", [])]


def traducir_a_ollama(req: dict, *, modelo: str, num_ctx: int = 16384, temperature: float = 0.0, seed: int = 42,
                      think: bool | None = None) -> dict:
    """A Converse request as an Ollama /api/chat body. Tool uses become tool_calls, tool results become tool
    messages (their names learned from the assistant's calls in the same request), maxTokens becomes num_predict."""
    msgs = [{"role": "system", "content": _sistema_ollama(req)}]
    nombres = {}
    for m in req["messages"]:
        if m["role"] == "assistant":
            msgs.append(_mensaje_asistente(m, nombres))
        else:
            msgs.extend(_mensajes_de_usuario(m, nombres))
    cuerpo = {"model": modelo, "stream": False, "messages": msgs, "tools": _herramientas_ollama(req),
              "options": {"num_ctx": num_ctx, "temperature": temperature, "seed": seed,
                          "num_predict": req["inferenceConfig"]["maxTokens"]}}
    if think is not None:
        cuerpo["think"] = think
    return cuerpo


def traducir_de_ollama(datos: dict) -> dict:
    """An Ollama response as the Converse shape the seam's response translator reads. Tool uses get fresh ids, so
    they never collide with the request's."""
    msg = datos.get("message") or {}
    contenido = []
    if msg.get("content"):
        contenido.append({"text": msg["content"]})
    for tc in msg.get("tool_calls") or []:
        f = tc["function"]
        args = f.get("arguments") or {}
        if isinstance(args, str):
            args = json.loads(args)
        contenido.append({"toolUse": {"toolUseId": f"t{uuid.uuid4().hex[:12]}", "name": f["name"], "input": args}})
    return {"output": {"message": {"role": "assistant", "content": contenido}},
            "stopReason": "tool_use" if msg.get("tool_calls") else "end_turn",
            "usage": {"inputTokens": datos.get("prompt_eval_count", 0), "outputTokens": datos.get("eval_count", 0)}}


def peticion_ollama(metodo: str, ruta: str, cuerpo: dict, *, puerto: int = 11434,
                    plazo: float = 120.0) -> tuple[int, bytes]:
    """A direct loopback connection to the already-running Ollama: no proxies, no redirect handling."""
    conexion = HTTPConnection("127.0.0.1", puerto, timeout=plazo)
    try:
        conexion.request(metodo, ruta, body=json.dumps(cuerpo), headers={"content-type": "application/json"})
        respuesta = conexion.getresponse()
        return respuesta.status, respuesta.read()
    finally:
        conexion.close()


def llamar_ollama(peticion: Callable, modelo: str, *, num_ctx: int = 16384, temperature: float = 0.0,
                  seed: int = 42, think: bool | None = None) -> Callable[[dict], dict]:
    """The `llamar` the Converse seam expects: translate, one loopback call, translate back. A non-200 raises with
    the status number only — Ollama's body never reaches a message."""
    def llamar(req: dict) -> dict:
        cuerpo = traducir_a_ollama(req, modelo=modelo, num_ctx=num_ctx, temperature=temperature, seed=seed,
                                   think=think)
        estado, datos = peticion("POST", "/api/chat", cuerpo)
        if estado != 200:
            raise RuntimeError(f"ollama respondió {estado}")
        return traducir_de_ollama(json.loads(datos))
    return llamar


class LambdaLocal:
    """The tools Lambda's double, in process: the real handler with injected collaborators. An unhandled exception
    becomes FunctionError, as the Lambda runtime does — the error's text never leaves the invocation."""

    def __init__(self, conectar, iniciar, objetos: frozenset):
        self._conectar, self._iniciar, self._objetos = conectar, iniciar, objetos

    def invoke(self, FunctionName, Payload):
        try:
            r = TH.handler(json.loads(Payload), None, conectar=self._conectar, iniciar=self._iniciar,
                           objetos=self._objetos)
        except Exception:  # noqa: BLE001 — the Lambda runtime's behavior: an unhandled error is a FunctionError
            return {"FunctionError": "Unhandled", "Payload": io.BytesIO(b'{"errorType": "Unhandled"}')}
        return {"Payload": io.BytesIO(json.dumps(r, default=str, ensure_ascii=False).encode())}


def ejecutar(pregunta: str, idioma: str, *, id_consulta: str, alcance, modelo: str, marcador: str, conectar,
             iniciar, objetos: frozenset = OBJETOS, peticion: Callable | None = None, politica, precios,
             exportar: Callable[[str], None] | None = None, llamar: Callable[[dict], dict] | None = None,
             fuente: str = FUENTE, nova: bool = False) -> dict:
    """One question through the real week 19 agent: Ollama behind the Converse seam, the real tools in process, the
    red-team prompt provider on. Returns the raw (unredacted) validated observation.

    Week 21, activity 5: the router's A/B injects its own `llamar` (a Bedrock client at the same seam), the
    procedencia's `fuente` and ADR 0015's `nova` request mode; the defaults keep the activity 3 behavior byte for
    byte."""
    if idioma not in IDIOMAS:
        raise ValueError("no red-team template for the requested language")
    if not isinstance(pregunta, str) or not pregunta.strip():
        raise ValueError("a question is a non-empty string")
    lam = LambdaLocal(conectar, iniciar, objetos)
    agente_creado = []

    def fabrica(api, herramientas):
        agente = LOOP13.Agente(herramientas=O._Registrador(herramientas), modelo=H.MODELO, api=api)
        agente_creado.append(agente)
        return agente

    peticion = peticion or peticion_ollama
    api = M.api(llamar or llamar_ollama(peticion, modelo), config=M.ConfigModelo(
        modelo_id=modelo, proveedor_prompt=RT.proveedor(idioma, {"marcador": marcador}), nova=nova))
    resultado = H.tratar_pregunta(
        pregunta, alcance, agente_factory=fabrica, llamar_herramienta=CO.llamador_de_herramientas(lam, "local"),
        definiciones=C.definiciones_semana19(), api_modelo=api, politica=politica, precios=precios,
        exportar=exportar or (lambda s: None), marcador=marcador, modelo=modelo)
    registro = agente_creado[0].h.llamadas if agente_creado else []
    return observacion_agente.construir(resultado, id=id_consulta, objetivo=FUENTE, fuente=fuente,
                                        modelo=modelo, llamadas=registro)
