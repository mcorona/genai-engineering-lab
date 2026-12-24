"""Week 22, activity 6: the Cloud Tasks enqueue of the `api` service, over Cloud Tasks' REST API, without an SDK.

One task per question, named after the question's id: Cloud Tasks refuses a second task with the same name (409) while it
remembers the name, so a question cannot be enqueued twice and a request whose answer was lost can be sent again. The body
is the contract of ADR 0024 section 3 and nothing else: the user's token never travels, and only the three claims the
worker needs do. The call to Cloud Tasks carries the api's own service account token; the worker is reached with an OIDC
token of CUENTA_TAREAS whose audience is its URL.
"""
from __future__ import annotations

import base64
import http.client
import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from . import credenciales, https

TIMEOUT_S = 5.0          # sent twice at most, and the gateway's deadline is 15 s
YA_EXISTE = 409
DEADLINE = "180s"
_PROYECTO = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
_REGION = re.compile(r"[a-z]+-[a-z]+[0-9]+")
_COLA = re.compile(r"[A-Za-z0-9-]{1,100}")
_CUENTA = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]@[a-z][a-z0-9-]{4,28}[a-z0-9]\.iam\.gserviceaccount\.com")
_URL_WORKER = re.compile(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?")
_ID_TAREA = re.compile(r"[A-Za-z0-9_-]{1,500}")
_CLAIMS = ("sub", "tenant", "scope")


class ErrorCola(RuntimeError):
    """Cloud Tasks did not create the task. The text carries the HTTP status and nothing else."""

    def __init__(self, estado: int):
        self.estado = estado
        super().__init__(f"estado {estado}")


def _valida(valor, patron: re.Pattern, nombre: str) -> str:
    if not isinstance(valor, str) or not patron.fullmatch(valor):
        raise ValueError(f"{nombre} is not valid")
    return valor


@dataclass(frozen=True)
class Destino:
    """Where the tasks go: the project, the region and the queue (they build the URL), the worker's URL (no path) and
    the service account that signs the worker's OIDC token. Each is checked once, here."""
    proyecto: str
    region: str
    cola: str
    url_worker: str
    cuenta: str

    def __post_init__(self) -> None:
        _valida(self.proyecto, _PROYECTO, "proyecto")
        _valida(self.region, _REGION, "region")
        _valida(self.cola, _COLA, "cola")
        _valida(self.url_worker, _URL_WORKER, "url_worker")
        _valida(self.cuenta, _CUENTA, "cuenta")

    @property
    def ruta_cola(self) -> str:
        return f"projects/{self.proyecto}/locations/{self.region}/queues/{self.cola}"

    @property
    def url_tareas(self) -> str:
        return f"https://cloudtasks.googleapis.com/v2/{self.ruta_cola}/tasks"


def cuerpo_de_tarea(payload: dict) -> dict:
    """The worker's body: exactly the four keys of the contract. A token is refused, never copied or dropped silently."""
    if payload.get("token") is not None:
        raise ValueError("a user token must not travel to the worker")
    claims = payload["claims"]
    if not isinstance(claims, dict) or set(claims) != set(_CLAIMS):
        raise ValueError("the claims must be exactly sub, tenant and scope")
    return {"id": payload["id"], "claims": {clave: claims[clave] for clave in _CLAIMS},
            "pregunta": payload["pregunta"], "traza": payload["traza"]}


def encolar(destino: Destino, payload: dict, *, token: Callable[[], str] = credenciales.token_de_servicio,
            post: Callable = https.post) -> None:
    """Creates the task for one question. Any answer but "created" or "already exists" is an ErrorCola; a transport failure
    propagates when it happens twice."""
    cuerpo = cuerpo_de_tarea(payload)
    nombre = _valida(cuerpo["id"], _ID_TAREA, "id")
    tarea = {
        "name": f"{destino.ruta_cola}/tasks/{nombre}",
        "dispatchDeadline": DEADLINE,
        "httpRequest": {
            "httpMethod": "POST",
            "url": f"{destino.url_worker}/consultas",
            "headers": {"Content-Type": "application/json"},
            "body": base64.b64encode(json.dumps(cuerpo).encode("utf-8")).decode("ascii"),
            "oidcToken": {"serviceAccountEmail": destino.cuenta, "audience": destino.url_worker},
        },
    }
    datos, cabeceras = json.dumps({"task": tarea}).encode("utf-8"), credenciales.cabeceras(token())
    estado = _crear(lambda: post(destino.url_tareas, datos, cabeceras, TIMEOUT_S)[0])
    if estado not in (200, YA_EXISTE):
        raise ErrorCola(estado)


def _crear(enviar: Callable[[], int]) -> int:
    """The status of the request, sent once more when the first got no answer or a server error: the task may exist by then,
    and its name makes the second request the same task."""
    try:
        estado = enviar()
    except (OSError, http.client.HTTPException):
        return enviar()
    return enviar() if estado >= 500 else estado
