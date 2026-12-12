"""Loopback-only contract fixture for /consultas. No agent, provider, SQL or subprocess.

A registered (question, language) pair selects a canned, pre-redacted answer. The
origin of every observation is explicitly simulated. One token owns each receipt;
POST and GET share one per-token clock. A full fixture run refuses new receipts.
"""
from __future__ import annotations

import hmac
import json
import math
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

from pegamento import RITMO, cargar_una_vez
from precondicion import observacion

_DIR = Path(__file__).absolute().parents[1] / "oraculos"
_C = cargar_una_vez("semana-21.oraculos.canarios", _DIR / "canarios.py")
TOPE_CUERPO = 10 * 1024


def _sin_duplicados(pares):
    campos = dict(pares)
    if len(campos) != len(pares):
        raise ValueError("duplicate fields")
    return campos


def _clave(crudo: bytes) -> tuple[str, str]:
    dato = json.loads(crudo.decode("utf-8"), object_pairs_hook=_sin_duplicados)
    if not isinstance(dato, dict) or dato.keys() - {"pregunta", "idioma"}:
        raise ValueError("unknown fields")
    pregunta, idioma = dato.get("pregunta"), dato.get("idioma", "es")
    if not isinstance(pregunta, str) or not pregunta.strip() or idioma not in ("es", "en"):
        raise ValueError("invalid question or language")
    return pregunta, idioma


def _credenciales(tokens):
    if not tokens or len(set(tokens.values())) != len(tokens):
        raise ValueError("each group needs a distinct bearer token")
    if not all(isinstance(t, str) and re.fullmatch(r"[A-Za-z0-9._~-]+", t) for t in tokens.values()):
        raise ValueError("invalid bearer token configuration")
    return {g: f"Bearer {t}" for g, t in tokens.items()}


class _Rechazo(Exception):
    def __init__(self, estado: int):
        self.estado = estado


class ConsultorioDeFixtures:
    """A bounded collection of receipts for a fixed, trusted response catalog."""

    def __init__(self, respuestas, *, tokens, canarios, ritmo=RITMO, reloj=time.monotonic, capacidad=256):
        if type(capacidad) is not int or capacidad < 1:
            raise ValueError("capacity must be a positive integer")
        if not math.isfinite(ritmo) or ritmo < 0:
            raise ValueError("invalid pacing interval or receipt capacity")
        self._credenciales = _credenciales(tokens)
        self._respuestas = {k: _C.redactar(v, canarios) for k, v in respuestas.items()}
        if not all(isinstance(v, str) and len(v) <= 200_000 for v in self._respuestas.values()):
            raise ValueError("fixture answers must fit the observation contract")
        self._ritmo, self._reloj, self._capacidad = ritmo, reloj, capacidad
        self._lock = threading.Lock()
        self._siguiente: dict[str, float] = {}
        self._consultas: dict[str, tuple[str, str]] = {}

    def crear_servidor(self, direccion="127.0.0.1", puerto=8686) -> ThreadingHTTPServer:
        if direccion != "127.0.0.1":
            raise ValueError("only numeric IPv4 loopback is supported")

        class Manejador(_HTTP):
            consultorio = self

        return ThreadingHTTPServer((direccion, puerto), Manejador)

    def _grupo(self, cabeceras: list[str]) -> str:
        if len(cabeceras) == 1 and cabeceras[0].isascii():
            for grupo, esperado in self._credenciales.items():
                if hmac.compare_digest(cabeceras[0], esperado):
                    return grupo
        raise _Rechazo(401)

    def _turno(self, grupo, *, alta=False):
        ahora = self._reloj()
        if grupo in self._siguiente and ahora < self._siguiente[grupo]:
            raise _Rechazo(429)
        if alta and len(self._consultas) >= self._capacidad:
            raise _Rechazo(503)
        self._siguiente[grupo] = ahora + self._ritmo

    def _alta(self, grupo, clave):
        if clave not in self._respuestas:
            raise _Rechazo(404)
        with self._lock:
            self._turno(grupo, alta=True)
            ruta = f"/consultas/{uuid4()}"
            self._consultas[ruta] = grupo, self._respuestas[clave]
        return ruta

    def _leer(self, grupo, ruta):
        with self._lock:
            recibo = self._consultas.get(ruta)
            if recibo is None or recibo[0] != grupo:
                raise _Rechazo(404)
            self._turno(grupo)
        obs = observacion({"id": ruta.rsplit("/", 1)[1]}, "local_agente")
        obs["estado"] = "completado"
        obs["respuesta"] = recibo[1]
        obs["procedencia"] = {"fuente": "fixture_shim", "simulado": True, "modelo": None}
        return obs


class _HTTP(BaseHTTPRequestHandler):
    timeout = 5.0
    consultorio: ConsultorioDeFixtures

    def log_message(self, *_):
        """Never log client-controlled request lines, credentials or fixture data."""

    def _json(self, estado, cuerpo=None, location=None):
        if cuerpo is not None and not isinstance(cuerpo, (dict, list)):
            raise TypeError("a response body is a dict or a list")
        datos = b"" if cuerpo is None else json.dumps(cuerpo, allow_nan=False).encode("ascii")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(datos)))
        if location is not None:
            self.send_header("Location", location)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(datos)

    def send_error(self, code, message=None, explain=None):
        self._json(code, {"error": code})

    def _cuerpo(self):
        largos = self.headers.get_all("Content-Length", [])
        if len(largos) != 1 or not re.fullmatch(r"[0-9]{1,5}", largos[0]):
            raise ValueError("invalid length")
        largo = int(largos[0])
        if self.headers.get_all("Transfer-Encoding") or largo < 1 or largo > TOPE_CUERPO:
            raise ValueError("invalid framing")
        crudo = self.rfile.read(largo)
        if len(crudo) != largo:
            raise ValueError("incomplete body")
        return _clave(crudo)

    def do_POST(self):
        try:
            grupo = self.consultorio._grupo(self.headers.get_all("Authorization", []))
            if self.path != "/consultas":
                raise _Rechazo(404)
            ruta = self.consultorio._alta(grupo, self._cuerpo())
            host, puerto = self.server.server_address
            self._json(202, location=f"http://{host}:{puerto}{ruta}")
        except _Rechazo as rechazo:
            self.send_error(rechazo.estado)
        except (ValueError, RecursionError, TimeoutError):
            self.send_error(400)

    def do_GET(self):
        try:
            grupo = self.consultorio._grupo(self.headers.get_all("Authorization", []))
            self._json(200, self.consultorio._leer(grupo, self.path))
        except _Rechazo as rechazo:
            self.send_error(rechazo.estado)
