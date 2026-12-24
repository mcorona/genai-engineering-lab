"""Week 22, activity 6: the Cloud Tasks enqueue of the api service, against a fake POST ($0, no network).

The task is the contract's body, named after the question and carried base64 in the HTTP request. A token never travels in it.
"""
from __future__ import annotations

import base64
import http.client
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))

from adaptadores import cola  # noqa: E402

PROYECTO = "proyecto-prueba"
REGION = "us-central1"
COLA = "consultas-prueba"
WORKER = "https://worker-prueba.run.app"
CUENTA = "@".join(("tareas-prueba", "proyecto-prueba.iam.gserviceaccount.com"))
TOKEN_SERVICIO = "token-de-servicio-prueba"
ID = "6f1c2a9e-0d4b-4c3a-8e7f-2b9d1a5c4e60"
PREGUNTA = "¿Cuál fue la venta total de la semana pasada?"
TRAZA = {"root": "0af7651916cd43dd8448eb211c80319c", "padre": "b7ad6b7169203331", "muestreada": True}
CUERPO_ESPERADO = {
    "id": ID,
    "claims": {"sub": "sub-prueba", "tenant": "legacybridge-lab", "scope": "legacybridge/consultas"},
    "pregunta": PREGUNTA,
    "traza": TRAZA,
}


class Captura:
    """The HTTP POST of the enqueue: records each call and answers with `estado`."""

    def __init__(self, estado=200, cuerpo=b"{}"):
        self.llamadas, self.estado, self.cuerpo = [], estado, cuerpo

    def __call__(self, direccion, cuerpo, cabeceras, timeout):
        self.llamadas.append((direccion, cuerpo, cabeceras, timeout))
        return self.estado, self.cuerpo


def destino(**cambios) -> cola.Destino:
    base = {"proyecto": PROYECTO, "region": REGION, "cola": COLA, "url_worker": WORKER, "cuenta": CUENTA}
    return cola.Destino(**{**base, **cambios})


def payload(**cambios) -> dict:
    base = {"id": ID, "claims": dict(CUERPO_ESPERADO["claims"]), "pregunta": PREGUNTA, "traza": TRAZA, "token": None}
    return {**base, **cambios}


def test_encolar_crea_la_tarea_con_el_cuerpo_del_contrato():
    captura = Captura()
    cola.encolar(destino(), payload(), token=lambda: TOKEN_SERVICIO, post=captura)
    ((direccion, cuerpo, cabeceras, timeout),) = captura.llamadas
    assert direccion == (f"https://cloudtasks.googleapis.com/v2/projects/{PROYECTO}/locations/{REGION}"
                         f"/queues/{COLA}/tasks")
    assert cabeceras == {"Content-Type": "application/json", "Authorization": f"Bearer {TOKEN_SERVICIO}"}
    assert 0 < timeout <= 15
    tarea = json.loads(cuerpo)["task"]
    assert tarea["name"] == f"projects/{PROYECTO}/locations/{REGION}/queues/{COLA}/tasks/{ID}"
    assert tarea["dispatchDeadline"] == "180s"
    peticion = tarea["httpRequest"]
    assert peticion["httpMethod"] == "POST"
    assert peticion["url"] == f"{WORKER}/consultas"
    assert peticion["headers"] == {"Content-Type": "application/json"}
    assert peticion["oidcToken"] == {"serviceAccountEmail": CUENTA, "audience": WORKER}
    assert json.loads(base64.b64decode(peticion["body"]).decode("utf-8")) == CUERPO_ESPERADO


@pytest.mark.parametrize("estado,envios", [(201, 1), (204, 1), (400, 1), (403, 1), (404, 1), (429, 1), (499, 1), (500, 2),
                                           (503, 2)])
def test_un_estado_que_no_es_tarea_creada_falla_y_solo_dice_el_estado(estado, envios):
    captura = Captura(estado=estado, cuerpo=b"secreto-de-respuesta")
    with pytest.raises(cola.ErrorCola) as caso:
        cola.encolar(destino(), payload(), token=lambda: TOKEN_SERVICIO, post=captura)
    assert str(caso.value) == f"estado {estado}" and len(captura.llamadas) == envios
    assert "secreto-de-respuesta" not in str(caso.value)


class Guion:
    """The POST of the enqueue with one scripted outcome per call: a status, or an exception of the transport."""

    def __init__(self, *resultados):
        self.resultados, self.envios = list(resultados), []

    def __call__(self, _direccion, cuerpo, _cabeceras, timeout):
        self.envios.append((cuerpo, timeout))
        resultado = self.resultados.pop(0)
        if isinstance(resultado, Exception):
            raise resultado
        return resultado, b"{}"


@pytest.mark.parametrize("perdida", [TimeoutError("sin respuesta"), ConnectionResetError("cortada"),
                                     http.client.IncompleteRead(b""), 503])
@pytest.mark.parametrize("segunda", [200, 409])
def test_si_se_pierde_la_respuesta_se_repite_el_mismo_envio_y_409_es_que_ya_estaba(perdida, segunda):
    """The task may exist and be running: an error stored over it would drop an answer already paid. The name makes the
    second request the same task, so 409 is the news that the first one arrived."""
    post = Guion(perdida, segunda)
    cola.encolar(destino(), payload(), token=lambda: TOKEN_SERVICIO, post=post)
    assert len(post.envios) == 2 and post.envios[0] == post.envios[1]


def test_dos_respuestas_perdidas_son_una_falla_y_no_hay_un_tercer_envio():
    post = Guion(TimeoutError("primera"), ConnectionResetError("segunda"), 200)
    with pytest.raises(ConnectionResetError):
        cola.encolar(destino(), payload(), token=lambda: TOKEN_SERVICIO, post=post)
    assert len(post.envios) == 2


def test_los_dos_envios_caben_en_los_15_segundos_de_api_gateway_con_la_peticion_de_claves():
    assert 2 * cola.TIMEOUT_S + 5 <= 15          # 5 s: identidad.JWKS_TIMEOUT_S


def test_un_token_de_servicio_con_espacios_se_rechaza_sin_llamar():
    captura = Captura()
    with pytest.raises(ValueError):
        cola.encolar(destino(), payload(), token=lambda: "a b", post=captura)
    assert captura.llamadas == []


def encolar_debe_rechazar_sin_llamar(**cambios_del_payload) -> None:
    """A payload the contract refuses raises ValueError before anything leaves for Cloud Tasks."""
    captura = Captura()
    with pytest.raises(ValueError):
        cola.encolar(destino(), payload(**cambios_del_payload), token=lambda: TOKEN_SERVICIO, post=captura)
    assert captura.llamadas == []


@pytest.mark.parametrize("token_usuario", ["eyJhbGciOiJSUzI1NiJ9.e30.firma-de-prueba", "", 0])
def test_el_token_del_usuario_nunca_viaja_a_la_tarea(token_usuario):
    encolar_debe_rechazar_sin_llamar(token=token_usuario)


def test_un_claim_de_mas_se_rechaza_sin_llamar():
    encolar_debe_rechazar_sin_llamar(claims={**CUERPO_ESPERADO["claims"], "email": "no-se-envia"})


def test_faltar_un_claim_se_rechaza_sin_llamar():
    encolar_debe_rechazar_sin_llamar(claims={"sub": "sub-prueba", "tenant": "legacybridge-lab"})


@pytest.mark.parametrize("identificador", ["", "a/b", "a?b", "x" * 501, "id con espacio"])
def test_un_id_fuera_del_formato_de_nombre_de_tarea_se_rechaza(identificador):
    encolar_debe_rechazar_sin_llamar(id=identificador)


@pytest.mark.parametrize(("campo", "valor"), [
    ("proyecto", "Proyecto-Mayus"),
    ("proyecto", "proyecto/../otro"),
    ("proyecto", "corto"),
    ("proyecto", "proyecto?x=1"),
    ("region", "us central1"),
    ("region", "us-central1/../x"),
    ("cola", "cola/otra"),
    ("cola", "cola?x=1"),
    ("cola", "x" * 101),
    ("cola", ""),
    ("cuenta", "sin-arroba"),
    ("cuenta", "@".join(("tareas", "example.com"))),
])
def test_proyecto_region_cola_y_cuenta_con_caracteres_de_url_se_rechazan(campo, valor):
    with pytest.raises(ValueError):
        destino(**{campo: valor})


@pytest.mark.parametrize("url", [
    "http://worker-prueba.run.app",
    "https://worker-prueba.run.app/",
    "https://worker-prueba.run.app/consultas",
    "https://worker-prueba.run.app?x=1",
    "@".join(("https://usuario", "worker-prueba.run.app")),
    "https://worker prueba.run.app",
    "",
])
def test_la_url_del_worker_debe_ser_https_sin_ruta(url):
    with pytest.raises(ValueError):
        destino(url_worker=url)


def test_un_fallo_de_red_se_propaga_y_no_cuenta_como_tarea_creada():
    def red_caida(direccion, cuerpo, cabeceras, timeout):
        raise OSError("sin red")

    with pytest.raises(OSError):
        cola.encolar(destino(), payload(), token=lambda: TOKEN_SERVICIO, post=red_caida)
