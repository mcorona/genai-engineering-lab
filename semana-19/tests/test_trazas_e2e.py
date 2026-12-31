"""Week 20, activity 7 (ADR 0019): one question, one trace, across the asynchronous hop. Offline ($0): POST /consultas,
the event, the worker and the agent's handler run for real; the model, the tools and the OTLP transport are stubs.

This is where week 17 lost the context: between the process that receives the question and the one that answers it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from botocore.credentials import Credentials

S19 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S19))

from agente import capa_determinista as C  # noqa: E402
from agente import handler as H  # noqa: E402
from agente import otlp as O  # noqa: E402
from agente.presupuesto import Precios  # noqa: E402
from consultas import api, worker  # noqa: E402
from presupuestos.politica import Limite, Politica  # noqa: E402

CABECERA_CONSULTAS = "Root=1-6754a1b2-0123456789abcdef01234567;Parent=a1b2c3d4e5f60718;Sampled=1"
ROOT = "6754a1b20123456789abcdef01234567"
PADRE_CONSULTAS = "a1b2c3d4e5f60718"
MARCA_PREGUNTA = "MARCAPREGUNTA7F3A"
MARCA_RESPUESTA = "MARCARESPUESTA9C2E"
MARCA_SQL = "MARCASQL51D0"
CLAIMS = {"sub": "usuario-prueba-1", "tenant": "lab", "scope": "legado/leer"}


class Transporte:
    def __init__(self):
        self.cuerpos: list[bytes] = []

    def __call__(self, url, cuerpo, cabeceras, timeout):
        self.cuerpos.append(cuerpo)
        return 200


class AgenteQueTrabaja:
    """Stands in for the week 13 loop: one model call, one tool call, then the answer."""

    def __init__(self, api_envuelta, herramientas):
        self.api, self.h = api_envuelta, herramientas

    def resolver(self, tarea):
        self.api({"messages": [{"role": "user", "content": tarea}]})
        self.h.llamar("ejecutar_sql", {"sql": f"SELECT prv_nom FROM legado.prvmst WHERE prv_nom = '{MARCA_SQL}'"})
        final = {"estado": "respondida", "respuesta": f"Hay 12 SKU {MARCA_RESPUESTA}", "resultados": [],
                 "evidencia": [], "supuestos": [], "pregunta_aclaracion": None}
        return SimpleNamespace(estado="respondida", motivo="responder", final=final, pasos=1, herramientas=1,
                               tokens_in=10, tokens_out=5, costo_usd=0.0, errores_herramienta=0)


def _deps(transporte):
    def api_modelo(cuerpo):
        return {"content": [{"type": "text", "text": MARCA_RESPUESTA}], "stop_reason": "end_turn",
                "usage": {"input_tokens": 10, "output_tokens": 5}}

    return dict(agente_factory=AgenteQueTrabaja, llamar_herramienta=lambda n, a: {"ok": True, "filas": [[MARCA_SQL]]},
                definiciones=C.definiciones_semana19(), api_modelo=api_modelo,
                politica=Politica(tarea=Limite(usd=1.0, tokens=10_000_000)),
                precios=Precios(entrada_1m=1.1, salida_1m=5.5), exportar=lambda linea: None,
                envio_trazas=O.EnvioOtlp(region="us-east-1", post=transporte,
                                         credenciales=lambda: Credentials("AKIDEXAMPLE", "secreto-de-prueba")))


def _pregunta_completa(cabecera_consultas):
    eventos = []
    evento_http = {"routeKey": "POST /consultas", "body": json.dumps({"pregunta": f"¿Cuántos SKU hay? {MARCA_PREGUNTA}"}),
                   "requestContext": {"authorizer": {"jwt": {"claims": CLAIMS}}},
                   "headers": {"authorization": "Bearer tok.en.firmado"}}
    respuesta = api.crear(evento_http, guardar=lambda item: None, invocar=eventos.append,
                          actualizar=lambda *a: None, traza=lambda: cabecera_consultas)
    assert respuesta["statusCode"] == 202
    [evento] = eventos
    transporte = Transporte()
    guardado = {}
    worker.procesar(json.loads(json.dumps(evento)),          # the event crosses as JSON, as Lambda delivers it
                    correr=lambda ev: H.handler(ev, None, deps=_deps(transporte)),
                    actualizar=lambda i, campos: guardado.update(campos))
    assert guardado["estado"] == "respondida" and MARCA_RESPUESTA in guardado["respuesta"]
    return evento, transporte


def _spans(transporte) -> dict[str, dict]:
    [cuerpo] = transporte.cuerpos
    [rs] = json.loads(cuerpo)["resourceSpans"]
    return {s["name"].split(" ")[0]: s for s in rs["scopeSpans"][0]["spans"]}


def test_el_evento_asincrono_lleva_la_traza_de_la_api():
    evento, _ = _pregunta_completa(CABECERA_CONSULTAS)
    assert evento["traza"] == {"root": ROOT, "padre": PADRE_CONSULTAS, "muestreada": True}


def test_una_pregunta_es_una_traza_y_el_agente_cuelga_de_la_api():
    _, transporte = _pregunta_completa(CABECERA_CONSULTAS)
    spans = _spans(transporte)
    assert set(spans) == {"invoke_agent", "chat", "execute_tool"}
    assert {s["traceId"] for s in spans.values()} == {ROOT}
    agente = spans["invoke_agent"]
    assert agente["parentSpanId"] == PADRE_CONSULTAS
    assert spans["chat"]["parentSpanId"] == spans["execute_tool"]["parentSpanId"] == agente["spanId"]
    for s in spans.values():
        assert int(s["startTimeUnixNano"]) <= int(s["endTimeUnixNano"])
        assert int(agente["startTimeUnixNano"]) <= int(s["startTimeUnixNano"])


@pytest.mark.parametrize("cabecera", [None, "", "Root=1-6754a1b2-0123;Parent=x", "Root=1-6754a1b2-0123456789abcdef01234567\r\nX: y"])
def test_sin_cabecera_valida_la_pregunta_sigue_con_una_traza_nueva(cabecera):
    evento, transporte = _pregunta_completa(cabecera)
    assert "traza" not in evento
    spans = _spans(transporte)
    assert "parentSpanId" not in spans["invoke_agent"]
    assert len({s["traceId"] for s in spans.values()}) == 1


def test_ni_la_pregunta_ni_la_respuesta_ni_el_sql_salen_en_la_traza():
    _, transporte = _pregunta_completa(CABECERA_CONSULTAS)
    [cuerpo] = transporte.cuerpos
    for marca in (MARCA_PREGUNTA, MARCA_RESPUESTA, MARCA_SQL, "usuario-prueba-1", "tok.en.firmado", "secreto-de-prueba"):
        assert marca.encode() not in cuerpo, marca


def test_un_fallo_del_envio_no_cambia_la_respuesta():
    class Roto:
        def enviar(self, spans, *, recurso):
            raise RuntimeError("must not reach the answer")

    evento_http = {"routeKey": "POST /consultas", "body": json.dumps({"pregunta": "¿Cuántos SKU hay?"}),
                   "requestContext": {"authorizer": {"jwt": {"claims": CLAIMS}}}}
    eventos = []
    api.crear(evento_http, guardar=lambda item: None, invocar=eventos.append, actualizar=lambda *a: None,
              traza=lambda: CABECERA_CONSULTAS)
    deps = {**_deps(Transporte()), "envio_trazas": Roto()}
    guardado = {}
    worker.procesar(eventos[0], correr=lambda ev: H.handler(ev, None, deps=deps),
                    actualizar=lambda i, campos: guardado.update(campos))
    assert guardado["estado"] == "respondida"
