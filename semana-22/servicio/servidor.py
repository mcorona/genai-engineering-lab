"""Week 22, activity 6: the HTTP server of the Cloud Run services, from the standard library.

Cloud Run ends the TLS, checks the caller's IAM identity and limits the concurrency before a request gets here, so what is left
is small: read a bounded body, call the service, answer JSON. What the service raises becomes a 500 with no detail. The log gets
one line per request with the route the service named: a path that a client chose is never copied.
"""
from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import registro

MAX_CUERPO = 64 * 1024       # a question has at most 1000 characters; a tool call carries one SELECT
ESPERA_S = 30.0              # a client that stops sending is cut


@dataclass(frozen=True)
class Peticion:
    metodo: str
    ruta: str                        # the path, without its query
    cabeceras: Mapping[str, str]     # names in lower case
    cuerpo: bytes


@dataclass(frozen=True)
class Respuesta:
    """An answer that can be sent: its body is written as JSON when it is made, so one that cannot be is a failure of the
    service that made it, answered and logged as a 500."""
    estado: int
    cuerpo: dict
    ruta: str = "otra"               # the route's fixed name, for the log
    datos: bytes = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "datos", json.dumps(self.cuerpo).encode("ascii"))


def _cabeceras(pares: Iterable[tuple[str, str]]) -> dict[str, str]:
    """By name in lower case. A repeated header keeps all its values: with only the last one, two lengths or two tokens
    would pass for one, and whoever checked the request in front may have read the other."""
    juntas: dict[str, str] = {}
    for nombre, valor in pares:
        clave = nombre.lower()
        juntas[clave] = f"{juntas[clave]}, {valor}" if clave in juntas else valor
    return juntas


def _largo(cabeceras: Mapping[str, str]) -> tuple[int | None, int | None]:
    """(length, None) of a body that can be read, or (None, HTTP status) of one that cannot."""
    if "transfer-encoding" in cabeceras:
        return None, 411
    largo = cabeceras.get("content-length", "0")
    if not re.fullmatch(r"[0-9]{1,10}", largo):       # two lengths arrive joined, and are refused here
        return None, 400
    return (int(largo), None) if int(largo) <= MAX_CUERPO else (None, 413)


def crear(atender: Callable[[Peticion], Respuesta], *, servicio: str, puerto: int, direccion: str = "",
          escribir: Callable[[dict], None] = registro.escribir, espera_s: float = ESPERA_S) -> ThreadingHTTPServer:
    """The server of one service, ready to serve. `atender` runs in the request's thread."""

    class Manejador(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version, sys_version = "LegacyBridge", ""
        timeout = espera_s

        def _atender(self) -> None:
            inicio = time.monotonic()
            cabeceras = _cabeceras(self.headers.items())
            largo, rechazo = _largo(cabeceras)
            if rechazo:
                self.close_connection = True         # the body was not read: the connection cannot be used again
                respuesta = Respuesta(rechazo, {"error": "cuerpo_invalido"})
            else:
                cuerpo = self.rfile.read(largo)
                respuesta = self._llamar(Peticion(self.command, self.path.partition("?")[0], cabeceras, cuerpo))
            ms = int((time.monotonic() - inicio) * 1000)
            # Before the answer: Cloud Run gives CPU only while the request is open, and a later line can be lost.
            escribir({"severity": "INFO", "servicio": servicio,
                      "acceso": {"ruta": respuesta.ruta, "estado": respuesta.estado, "ms": ms}})
            self._responder(respuesta)

        do_GET = do_POST = _atender  # noqa: N815 - the standard library's names

        def _llamar(self, peticion: Peticion) -> Respuesta:
            try:
                return atender(peticion)
            except Exception as error:  # noqa: BLE001 - the client learns nothing of an unexpected error
                escribir({"severity": "ERROR", "servicio": servicio, "falla": registro.falla(error)})
                return Respuesta(500, {"error": "interno"})

        def _responder(self, respuesta: Respuesta) -> None:
            self.send_response(respuesta.estado)
            for nombre, valor in (("Content-Type", "application/json"), ("Content-Length", str(len(respuesta.datos))),
                                  ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")):
                self.send_header(nombre, valor)
            self.end_headers()
            self.wfile.write(respuesta.datos)

        def send_error(self, code, message=None, explain=None) -> None:
            """What the standard library refuses by itself (another method, a malformed request) also answers JSON: its
            own page quotes the request."""
            self.close_connection = True
            self._responder(Respuesta(int(code), {"error": "peticion_invalida"}))

        def log_message(self, *_) -> None:
            """Nothing: the standard library would write the path and the client's address."""

    return ThreadingHTTPServer((direccion, puerto), Manejador)


def servir(atender: Callable[[Peticion], Respuesta], *, servicio: str) -> None:
    """Serves on the port Cloud Run gives until the instance ends."""
    crear(atender, servicio=servicio, puerto=int(os.environ.get("PORT", "8080"))).serve_forever()
