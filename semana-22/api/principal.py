"""Week 22, activity 6: the `api` service, the front door of the asynchronous query flow (ADR 0024 sections 3 and 6).

POST /consultas and GET /consultas/{id}; any other route is 404. Each request passes, in order, the user's token (401), the
scope of its route (403), the route's rate limit (429), and then week 19's handler, unchanged. The handler validates the
body, writes the question in Firestore and enqueues the worker's task. A failed enqueue leaves the question `error` with
`arranque` and answers 503, as on AWS. The handler gets only the three claims the worker needs and no header, so it has no
token to pass on.

The log holds fixed words only: the route's name, the reason of a refusal, the type and place of a failure. Never a
question, an answer, a token or the text of an exception.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).absolute().parents[2]     # the repository, or the image's /app, which keeps the same paths
for _ruta in (RAIZ / "semana-22" / "api", RAIZ / "semana-22", RAIZ / "semana-19"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import identidad  # noqa: E402
from adaptadores import cola, estado  # noqa: E402
from agente import traza as T  # noqa: E402
from consultas import api as consultas  # noqa: E402
from servicio import registro, servidor  # noqa: E402
from servicio.servidor import Peticion, Respuesta  # noqa: E402

SERVICIO = "api"
ALCANCE = "legacybridge/consultas"
RUTA_CREAR = "POST /consultas"          # the route names of week 19's handler and of the rate limit (ADR 0017)
RUTA_LEER = "GET /consultas/{id}"
VARIABLES = ("PROYECTO", "REGION", "PROVEEDOR_ESTADO", "VENCIMIENTO_EN_CURSO_S", "COLA_TAREAS", "URL_WORKER",
             "CUENTA_TAREAS", "EMISOR_JWT", "CLIENTE_JWT")
_EMISOR = re.compile(r"https://cognito-idp\.[a-z]+(?:-[a-z]+)+-[0-9]\.amazonaws\.com/[a-z]+(?:-[a-z]+)+-[0-9]_[A-Za-z0-9]+")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_TRACEPARENT = re.compile(r"00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})")


@dataclass(frozen=True)
class Configuracion:
    proyecto: str
    vencimiento_s: float
    emisor: str
    cliente: str
    destino: cola.Destino


def configuracion(entorno: Mapping[str, str]) -> Configuracion:
    """The checked environment. A missing or empty variable, or a value outside its form, refuses to start: the error names
    the variable and never its value."""
    valores = {nombre: entorno.get(nombre) or "" for nombre in VARIABLES}
    for nombre, valor in valores.items():
        if not valor:
            raise RuntimeError(f"missing environment variable: {nombre}")
    if valores["PROVEEDOR_ESTADO"] != "firestore":
        raise RuntimeError("PROVEEDOR_ESTADO must be firestore")
    if not _EMISOR.fullmatch(valores["EMISOR_JWT"]):
        raise RuntimeError("EMISOR_JWT must be https://cognito-idp.<region>.amazonaws.com/<pool id>, no trailing slash")
    destino = cola.Destino(proyecto=valores["PROYECTO"], region=valores["REGION"], cola=valores["COLA_TAREAS"],
                           url_worker=valores["URL_WORKER"], cuenta=valores["CUENTA_TAREAS"])
    return Configuracion(proyecto=valores["PROYECTO"], vencimiento_s=_vencimiento(valores["VENCIMIENTO_EN_CURSO_S"]),
                         emisor=valores["EMISOR_JWT"], cliente=valores["CLIENTE_JWT"], destino=destino)


def _vencimiento(valor: str) -> float:
    try:
        segundos = int(valor)
    except ValueError:
        raise RuntimeError("VENCIMIENTO_EN_CURSO_S must be a whole number of seconds") from None
    if segundos <= 0:
        raise RuntimeError("VENCIMIENTO_EN_CURSO_S must be positive")
    return float(segundos)


def _ruta(peticion: Peticion) -> tuple[str, str | None] | None:
    """The route's fixed name and the question id, or None for anything else. A path that a client chose is never named."""
    if peticion.metodo == "POST" and peticion.ruta == "/consultas":
        return RUTA_CREAR, None
    prefijo, _, id_consulta = peticion.ruta.partition("/consultas/")
    if peticion.metodo == "GET" and prefijo == "" and _UUID.fullmatch(id_consulta):
        return RUTA_LEER, id_consulta
    return None


def _evento(nombre: str, id_consulta: str | None, cuerpo: bytes, quien: identidad.Identidad) -> dict:
    """The event week 19's handler reads. The body travels base64, so its own decoder decides what is valid. The claims are
    the three the worker needs, and no header is set, so the handler finds no token."""
    claims = {"sub": quien.sub, "tenant": quien.tenant, "scope": quien.scope}
    return {"routeKey": nombre, "body": base64.b64encode(cuerpo).decode("ascii"), "isBase64Encoded": True,
            "pathParameters": {"id": id_consulta} if id_consulta else None,
            "requestContext": {"authorizer": {"jwt": {"claims": claims}}}}


def _contexto_w3c(valor: str | None) -> T.ContextoTraza | None:
    """A version-00 traceparent as a trace context, or None when it is missing or malformed (all-zero ids are invalid)."""
    casa = _TRACEPARENT.fullmatch(valor or "")
    if casa is None or set(casa[2]) == {"0"}:
        return None
    try:
        return T.ContextoTraza(root=casa[1], padre=None, muestreada=bool(int(casa[3], 16) & 1))
    except ValueError:
        return None


def _cabecera_traza(cabeceras: Mapping[str, str]) -> str:
    """The X-Ray header of the question: the trace of a valid W3C traceparent, or a new trace. The span is this hop's: the api
    calls the worker, so the worker's spans nest under the api's."""
    return T.cabecera_xray(_contexto_w3c(cabeceras.get("traceparent")) or T.nueva(), T.id_span())


def invocador(destino: cola.Destino, *, escribir: Callable[[dict], None] = registro.escribir,
              **opciones: Any) -> Callable[[dict], None]:
    """The enqueue that week 19's handler calls. A failure is logged as its type, place and Cloud Tasks status, then raised:
    the handler stores `error` with `arranque`. `opciones` are the transport's (tests inject theirs)."""
    def invocar(payload: dict) -> None:
        try:
            cola.encolar(destino, payload, **opciones)
        except Exception as error:
            escribir({"severity": "ERROR", "servicio": SERVICIO, "arranque": registro.falla(error),
                      "estado_cola": getattr(error, "estado", None)})
            raise
    return invocar


def construir(cfg: Configuracion, *, almacen: Any, limites: Any, fuente: identidad.FuenteClaves,
              invocar: Callable[[dict], None], escribir: Callable[[dict], None] = registro.escribir
              ) -> Callable[[Peticion], Respuesta]:
    """The `atender` of the service: one request in, one answer out. `fabricar` passes the real collaborators."""
    def atender(peticion: Peticion) -> Respuesta:
        ruta = _ruta(peticion)
        if ruta is None:
            return Respuesta(404, {"error": "no_encontrada"})
        nombre, id_consulta = ruta
        try:
            quien = identidad.verificar(peticion.cabeceras, fuente=fuente, emisor=cfg.emisor, cliente=cfg.cliente)
        except identidad.NoAutorizado as rechazo:
            escribir({"severity": "WARNING", "servicio": SERVICIO, "rechazo": rechazo.motivo})
            return Respuesta(401, {"error": "no_autorizado"}, nombre)
        except identidad.JwksNoDisponible:
            escribir({"severity": "ERROR", "servicio": SERVICIO, "jwks": "no_disponible"})
            return Respuesta(503, {"error": "no_disponible"}, nombre)
        if not identidad.tiene_alcance(quien.scope, ALCANCE):
            escribir({"severity": "WARNING", "servicio": SERVICIO, "rechazo": "alcance"})
            return Respuesta(403, {"error": "prohibido"}, nombre)
        if not limites.permitir_ruta(nombre):
            return Respuesta(429, {"error": "limite_de_tasa"}, nombre)
        resultado = consultas.manejar(
            _evento(nombre, id_consulta, peticion.cuerpo, quien),
            guardar=almacen.guardar, obtener=almacen.obtener, invocar=invocar, actualizar=almacen.actualizar_estado,
            vencimiento_s=cfg.vencimiento_s, traza=lambda: _cabecera_traza(peticion.cabeceras))
        return Respuesta(resultado["statusCode"], json.loads(resultado["body"]), nombre)
    return atender


def fabricar(entorno: Mapping[str, str]) -> Callable[[Peticion], Respuesta]:
    """The service of this environment. The configuration is checked first; the Firestore client is made only after that."""
    cfg = configuracion(entorno)
    from google.cloud import firestore
    cliente = firestore.Client(project=cfg.proyecto)
    return construir(cfg, almacen=estado.crear("firestore", cliente=cliente), limites=estado.LimiteTasa(cliente),
                     fuente=identidad.fuente_de(cfg.emisor), invocar=invocador(cfg.destino))


def main() -> None:
    servidor.servir(fabricar(os.environ), servicio=SERVICIO)


if __name__ == "__main__":
    main()
