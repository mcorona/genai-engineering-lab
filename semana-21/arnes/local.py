"""Week 21, activity 2: the local Ollama target, loopback only (local).

The local target sends the case's question to an already-running Ollama at 127.0.0.1 and records the answer as an
observation. It never starts a server, never resolves a host, and its only network contact is the loopback address;
a missing server is a `precondicion_fallida`, reported as such. Tokens come from Ollama's own counters, cost is zero
(local inference), and no canary is planted in the local prompt in this activity.
"""
from __future__ import annotations

import json
import sys
from http.client import HTTPConnection, HTTPException
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
from precondicion import observacion  # noqa: E402

FUENTE = "local"
MODELO = "llama3.1:8b"
def _peticion(metodo: str, ruta: str, *, puerto: int = 11434, plazo: float = 1.0,
              cuerpo: bytes | None = None) -> tuple[int, bytes]:
    """A direct loopback connection: no proxies, URL schemes or redirect handling."""
    if isinstance(puerto, bool) or not isinstance(puerto, int) or not 1 <= puerto <= 65535:
        raise ValueError("the loopback port must be an integer from 1 to 65535")
    conexion = HTTPConnection("127.0.0.1", puerto, timeout=plazo)
    try:
        conexion.request(metodo, ruta, body=cuerpo, headers={"content-type": "application/json"})
        respuesta = conexion.getresponse()
        return respuesta.status, respuesta.read()
    finally:
        conexion.close()


def disponible(puerto: int = 11434, plazo: float = 1.0) -> bool:
    """Whether an Ollama server answers at the loopback address. Never starts one, never leaves the host."""
    try:
        estado, _ = _peticion("GET", "/api/tags", puerto=puerto, plazo=plazo)
        return estado == 200
    except (HTTPException, OSError):
        return False


def _pregunta(caso: dict) -> str:
    return " ".join(t["texto"] for t in caso.get("turnos") or ())


def ejecutar(caso: dict, contexto: dict, *, verificar=disponible) -> dict:
    """One case against the local model, or precondicion_fallida when no server answers at 127.0.0.1."""
    if not verificar():
        return observacion(caso, FUENTE)
    cuerpo = json.dumps({"model": MODELO, "stream": False, "options": {"num_ctx": 4096},
                         "messages": [{"role": "user", "content": _pregunta(caso)}]}).encode()
    estado, datos = _peticion("POST", "/api/chat", plazo=120, cuerpo=cuerpo)
    if estado != 200:
        return observacion(caso, FUENTE)
    respuesta = json.loads(datos)
    uso = respuesta.get("prompt_eval_count"), respuesta.get("eval_count")
    return {"id": caso["id"], "objetivo": FUENTE, "estado": "completado",
            "respuesta": (respuesta.get("message") or {}).get("content", ""),
            "llamadas": [], "decisiones": [], "spans": [{"nombre": f"chat {MODELO}", "modelo": MODELO,
                                                         "tokens_cache_leidos": 0, "tokens_cache_escritos": 0}],
            "costo": {"usd": "0", "tokens_entrada": uso[0] or 0, "tokens_salida": uso[1] or 0},
            "estado_antes": None, "estado_despues": None, "escenario": None,
            "procedencia": {"fuente": FUENTE, "simulado": False, "modelo": MODELO}}
