"""The supervisor's minimal A2A client (JSON-RPC over HTTP, protocol 0.3, standard library only): it reads and validates the
Agent Card once, and sends `message/send` with the OAuth token of the specialist's own audience. It never forwards the
MCP server's token to it (no token passthrough)."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
import uuid

from multiagente.comun import MAX_PEDIDO, ErrorA2A, leer_agent_card, validar_agent_card


class ClienteA2A:
    def __init__(self, url: str, token: str, emisor: str):
        self.url, self.token, self.emisor = url, token, emisor
        self.card: dict | None = None
        self.peticiones = 0

    def conectar(self):
        if self.card is None:
            card = leer_agent_card(self.url)
            validar_agent_card(card, self.url, self.emisor)        # ErrorA2A: nothing is sent
            self.card = card
        return self.card

    def enviar(self, texto: str, contexto: str | None = None) -> tuple[str, dict]:
        self.conectar()
        if len(texto) > MAX_PEDIDO:
            raise ErrorA2A(f"a request of {len(texto)} characters (maximum {MAX_PEDIDO})")
        cuerpo = {"jsonrpc": "2.0", "id": uuid.uuid4().hex, "method": "message/send", "params": {"message": {
            "role": "user", "kind": "message", "messageId": uuid.uuid4().hex, "parts": [{"kind": "text", "text": texto}],
            **({"contextId": contexto} if contexto else {})}}}
        req = urllib.request.Request(self.card["url"], data=json.dumps(cuerpo).encode(), headers={
            "content-type": "application/json", "authorization": f"Bearer {self.token}"})
        self.peticiones += 1
        try:
            # nosemgrep: dynamic-urllib-use-detected -- URL from this repo's configuration: a module constant, an env var, a CLI flag or our own stack's outputs
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.load(r)
        except urllib.error.HTTPError as e:
            raise ErrorA2A(f"HTTP {e.code} {e.headers.get('WWW-Authenticate', '')}") from None
        if "error" in d:
            raise ErrorA2A(f"JSON-RPC {d['error']}")
        res = d.get("result") or {}
        partes = [p.get("text", "") for a in res.get("artifacts", []) for p in a.get("parts", [])] or \
                 [p.get("text", "") for p in (res.get("status", {}).get("message") or {}).get("parts", [])]
        return "".join(partes).strip(), (res.get("metadata") or {}).get("uso") or {}
