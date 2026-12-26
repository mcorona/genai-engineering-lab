"""Week 22, activity 6: the `worker` service on Cloud Run (ADR 0024, sections 3 and 5 to 7).

Cloud Tasks delivers one question as `POST /consultas` with {"id", "claims", "pregunta", "traza"} (contract 2 of the shared
contracts). The worker takes the question once, because a second run is a second paid run; skips a question that waited more
than 60 s in the queue; runs it (agente_gcp.py); and stores a terminal state. Its configuration is checked before anything is
served: a missing or unexpected value stops the start, and the refusal names only the variable.
"""
from __future__ import annotations

import math
import os
import re
import sys
import time
import uuid
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

RAIZ = Path(__file__).absolute().parents[2]          # the repository, or the image's /app, which keeps the same paths
_CARPETA = Path(__file__).absolute().parent
# Week 19 first: its `infra` and `agente` are the ones this service needs (semana-22 has an `infra` of its own).
_RUTAS = [str(RAIZ / "semana-19"), str(RAIZ / "semana-17"), str(RAIZ / "semana-22"), str(_CARPETA)]
sys.path[:] = _RUTAS + [r for r in sys.path if r not in _RUTAS]

import agente_gcp  # noqa: E402
from adaptadores import estado as adaptador_estado  # noqa: E402
from adaptadores import guardrail as adaptador_guardrail  # noqa: E402
from adaptadores import https, modelo_gemini, modelo_vertex, trazas  # noqa: E402
from agente import construccion  # noqa: E402
from consultas import worker  # noqa: E402
from servicio import registro, servidor  # noqa: E402
from servicio.servidor import Peticion, Respuesta  # noqa: E402

VARIABLES = ("PROYECTO", "REGION", "PLAZO_BUCLE_S", "CACHE_PROMPT", "RUTEO", "PRESUPUESTO_TAREA", "PROVEEDOR_MODELO",
             "PROVEEDOR_GUARDARRAIL", "PROVEEDOR_ESTADO", "PROVEEDOR_TRAZAS", "URL_HERRAMIENTAS", "PLANTILLA_GUARDARRAIL")
FIJOS = {"CACHE_PROMPT": "off", "RUTEO": "off", "PROVEEDOR_GUARDARRAIL": "modelarmor",
         "PROVEEDOR_ESTADO": "firestore", "PROVEEDOR_TRAZAS": "gcp"}
MODELOS = ("gemini", "vertex")
# The request has 120 s (ADR 0024 section 3): the loop's deadline, then one model call, then the output check, and what is
# left stores the answer. The traces go after that (TrazasAlFinal).
PLAZO_MAXIMO_S = 98.0            # the loop's deadline, counted from the request start
TIMEOUT_MODELO_S = 15.0          # the longest measured call is 10.7 s; 98 + 15 + 5 = 118 s stays under 120
TIMEOUT_MODEL_ARMOR_S = 5.0
COLA_S = 60.0                    # a question that waited longer than this in the queue is not run (ADR 0024 section 3)
TAMANO_PREGUNTA = 1000
_CLAVES = frozenset({"id", "claims", "pregunta"})
_CLAVES_OPCIONALES = frozenset({"traza"})
_CLAIMS = frozenset({"sub", "tenant", "scope"})
_REGION = re.compile(r"[a-z]+-[a-z]+[0-9]+")
_PLANTILLA = re.compile(r"projects/[^/\s]+/locations/[^/\s]+/templates/[^/\s]+")


@dataclass(frozen=True)
class Configuracion:
    proyecto: str
    region: str
    plazo_s: float
    proveedor_modelo: str
    plantilla: str
    url_herramientas: str
    politica: Any


def leer_configuracion(entorno: Mapping[str, str]) -> Configuracion:
    """The worker's configuration, or a refusal that names the variable at fault. Nothing is served before this passes."""
    faltan = [v for v in VARIABLES if not entorno.get(v)]
    if faltan:
        raise RuntimeError("missing environment variables: " + ", ".join(faltan))
    for variable, esperado in FIJOS.items():
        if entorno[variable] != esperado:
            raise RuntimeError(f"{variable} must be {esperado}")
    if entorno["PROVEEDOR_MODELO"] not in MODELOS:
        raise RuntimeError("PROVEEDOR_MODELO must be gemini or vertex")
    if not _REGION.fullmatch(entorno["REGION"]):
        raise RuntimeError("REGION is not a Google Cloud region")
    if not _PLANTILLA.fullmatch(entorno["PLANTILLA_GUARDARRAIL"]):
        raise RuntimeError("PLANTILLA_GUARDARRAIL must be projects/P/locations/R/templates/T")
    if not entorno["URL_HERRAMIENTAS"].startswith("https://"):
        raise RuntimeError("URL_HERRAMIENTAS must be https")
    return Configuracion(proyecto=entorno["PROYECTO"], region=entorno["REGION"],
                         plazo_s=_plazo(entorno["PLAZO_BUCLE_S"]), proveedor_modelo=entorno["PROVEEDOR_MODELO"],
                         plantilla=entorno["PLANTILLA_GUARDARRAIL"], url_herramientas=entorno["URL_HERRAMIENTAS"],
                         politica=construccion.politica_de_la_tarea(entorno))


def _plazo(valor: str) -> float:
    try:
        plazo = float(valor)
    except ValueError:
        raise RuntimeError("PLAZO_BUCLE_S must be a number") from None
    if not 0 < plazo <= PLAZO_MAXIMO_S:
        raise RuntimeError(f"PLAZO_BUCLE_S must be between 0 and {PLAZO_MAXIMO_S:g} seconds")
    return plazo


def atender(peticion: Peticion, *, estado: Any, correr: Callable[[dict], dict], plazo_s: float,
            ahora: Callable[[], float] = time.time) -> Respuesta:
    """`POST /consultas`: takes the question once, runs it or stores its queue refusal, and answers its state. Any other
    route is 404. A body that is not exactly the contract's is refused before the store is read."""
    if (peticion.metodo, peticion.ruta) != ("POST", "/consultas"):
        return Respuesta(404, {"error": "no_encontrada"})
    cuerpo = registro.objeto_json(peticion.cuerpo)
    if cuerpo is None or not _cuerpo_valido(cuerpo):
        return Respuesta(400, {"error": "cuerpo_invalido"}, "consultas")
    id_consulta = cuerpo["id"]
    documento = estado.tomar(id_consulta)
    if documento is None:
        return Respuesta(200, {"id": id_consulta, "estado": "omitida"}, "consultas")
    if _vencida(documento, ahora()):
        estado.actualizar_si_en_curso(id_consulta, worker._error("vencida"))
        return Respuesta(200, {"id": id_consulta, "estado": "error"}, "consultas")
    evento = {"id": id_consulta, "claims": cuerpo["claims"], "pregunta": cuerpo["pregunta"],
              "traza": cuerpo.get("traza")}
    res = worker.procesar(evento, correr=correr, actualizar=estado.actualizar_si_en_curso, plazo_s=plazo_s)
    return Respuesta(200, res, "consultas")


def _cuerpo_valido(cuerpo: dict) -> bool:
    claves = set(cuerpo)
    if not _CLAVES <= claves <= _CLAVES | _CLAVES_OPCIONALES:
        return False
    return _id_valido(cuerpo["id"]) and _claims_validos(cuerpo["claims"]) and _pregunta_valida(cuerpo["pregunta"])


def _id_valido(valor: Any) -> bool:
    """A UUID in the canonical form the api writes: lower case, hyphenated, no braces."""
    if not isinstance(valor, str):
        return False
    try:
        return str(uuid.UUID(valor)) == valor
    except ValueError:
        return False


def _claims_validos(claims: Any) -> bool:
    return (isinstance(claims, dict) and set(claims) == _CLAIMS
            and all(isinstance(v, str) for v in claims.values()) and bool(claims["sub"]) and bool(claims["tenant"]))


def _pregunta_valida(pregunta: Any) -> bool:
    return isinstance(pregunta, str) and 1 <= len(pregunta) <= TAMANO_PREGUNTA


def _vencida(documento: dict, ahora: float) -> bool:
    """Waited more than COLA_S since it was created. A creation time that is not a finite number is refused too: the
    worker does not run what it cannot age."""
    creada = documento.get("creada")
    if isinstance(creada, bool) or not isinstance(creada, (int, float)) or not math.isfinite(creada):
        return True
    return ahora - creada > COLA_S


def construir(configuracion: Configuracion, clientes: Mapping[str, Any]) -> Callable[[dict], dict]:
    """The worker's `correr`, over the clients the entry point gives: the real ones, or doubles in tests."""
    dependencias = agente_gcp.Dependencias(
        guardrail=adaptador_guardrail.crear("modelarmor", cliente=clientes["model_armor"],
                                            plantilla=configuracion.plantilla),
        proveedor_modelo=configuracion.proveedor_modelo, cliente_modelo=clientes["modelo"],
        politica=configuracion.politica, url_herramientas=configuracion.url_herramientas,
        identidad=clientes["identidad"], post=clientes["post"], envio_trazas=clientes["envio_trazas"],
        exportar=clientes["exportar"], registrar=clientes["registrar"])
    return lambda evento: agente_gcp.correr(evento, dependencias)


class TrazasAlFinal:
    """The trace sender as the question sees it: `enviar` only keeps the spans, and `vaciar` sends them once the answer is
    stored. Sending takes up to 3 s and the request may have none left: a lost trace costs nothing, a lost answer was paid.
    Each sending leaves one line in the log: how many spans, and the sender's fixed word for a refusal. Never their text."""

    def __init__(self, envio: Any, registrar: Callable[[dict], None]):
        self._envio, self._registrar = envio, registrar
        self._pendientes: deque = deque()

    def enviar(self, spans: list[dict], recurso: dict[str, str]) -> None:
        self._pendientes.append((spans, recurso))

    def vaciar(self) -> None:
        while self._pendientes:
            spans, recurso = self._pendientes.popleft()
            antes = self._envio.descartes.copy()          # the sender counts them since the service started
            aceptada = self._envio.enviar(spans, recurso=recurso)
            self._registrar({"severity": "INFO" if aceptada else "WARNING", "servicio": agente_gcp.SERVICIO,
                             "trazas": {"aceptada": aceptada, "spans": len(spans),
                                        "descartes": dict(self._envio.descartes - antes)}})


def armar(configuracion: Configuracion, clientes: Mapping[str, Any], *,
          ahora: Callable[[], float] = time.time) -> Callable[[Peticion], Respuesta]:
    """The service's `atender` over its clients. A question's traces go out after its answer is stored, or after storing
    it failed: they never wait for the next question."""
    trazas_al_final = TrazasAlFinal(clientes["envio_trazas"], clientes["registrar"])
    correr = construir(configuracion, {**clientes, "envio_trazas": trazas_al_final})

    def atender_y_enviar_trazas(peticion: Peticion) -> Respuesta:
        try:
            return atender(peticion, estado=clientes["estado"], correr=correr, plazo_s=configuracion.plazo_s, ahora=ahora)
        finally:
            trazas_al_final.vaciar()

    return atender_y_enviar_trazas


def opciones_gemini():
    """google-genai's request options: a timeout in milliseconds, and one attempt. A retry is a paid call the budget does
    not see, so none is made."""
    from google.genai import types
    return types.HttpOptions(timeout=int(TIMEOUT_MODELO_S * 1000), retry_options=types.HttpRetryOptions(attempts=1))


def opciones_vertex() -> dict:
    """The Anthropic SDK's options on Vertex AI: no retry (its default is two) and the same timeout, in seconds."""
    return {"region": modelo_vertex.REGION, "max_retries": 0, "timeout": TIMEOUT_MODELO_S}


class ClienteModelArmorAcotado:
    """Model Armor's client as the guardrail adapter calls it: one attempt, under this service's own timeout."""

    def __init__(self, cliente: Any):
        self._cliente = cliente

    def sanitize_user_prompt(self, request: dict):
        return self._cliente.sanitize_user_prompt(request=request, retry=None, timeout=TIMEOUT_MODEL_ARMOR_S)

    def sanitize_model_response(self, request: dict):
        return self._cliente.sanitize_model_response(request=request, retry=None, timeout=TIMEOUT_MODEL_ARMOR_S)


def token_de_identidad(audiencia: str) -> str:
    """A Google-signed ID token for the tools service, from the runtime's metadata server, asked for on each call."""
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token
    return id_token.fetch_id_token(Request(), audiencia)


def _imprimir(linea: str) -> None:
    print(linea, flush=True)


def _cliente_modelo(configuracion: Configuracion):
    if configuracion.proveedor_modelo == "gemini":
        from google import genai
        return genai.Client(vertexai=True, project=configuracion.proyecto, location=modelo_gemini.LUGAR,
                            http_options=opciones_gemini())
    from anthropic import AnthropicVertex
    return AnthropicVertex(project_id=configuracion.proyecto, **opciones_vertex())


def clientes_reales(configuracion: Configuracion) -> dict:
    """The cloud clients: Firestore, Model Armor, the model's SDK and the trace sender, each with its request options."""
    from google.cloud import firestore, modelarmor_v1
    endpoint = f"modelarmor.{configuracion.region}.rep.googleapis.com"
    return {"estado": adaptador_estado.crear("firestore", cliente=firestore.Client(project=configuracion.proyecto)),
            "model_armor": ClienteModelArmorAcotado(modelarmor_v1.ModelArmorClient(
                client_options={"api_endpoint": endpoint})),
            "modelo": _cliente_modelo(configuracion), "identidad": token_de_identidad, "post": https.post,
            "envio_trazas": trazas.crear("gcp", proyecto=configuracion.proyecto), "exportar": _imprimir,
            "registrar": registro.escribir}


def main(entorno: Mapping[str, str] = os.environ,
         crear_clientes: Callable[[Configuracion], dict] = clientes_reales) -> None:
    configuracion = leer_configuracion(entorno)
    servidor.servir(armar(configuracion, crear_clientes(configuracion)), servicio="worker")


if __name__ == "__main__":
    main()
