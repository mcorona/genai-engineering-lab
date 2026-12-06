"""Week 20, activity 7 (ADR 0019): one question's tracing, offline ($0). A real botocore client is used, with the send
replaced, to see the header that would leave the Lambda."""
from __future__ import annotations

import sys
from pathlib import Path

import botocore.session
import pytest
from botocore.awsrequest import AWSResponse

S19 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S19))

from agente import traza as T  # noqa: E402
from agente.trazado import Trazado  # noqa: E402

ROOT = "5759e988bd862e3fe1be46a994272793"
EVENTO = {"root": ROOT, "padre": "53995c3f42cd8ad8", "muestreada": True}


def _trazado(evento=EVENTO, reloj=None, ids=None):
    reloj = iter(reloj or [1_000, 9_000])
    ids = iter(ids or ["00f067aa0ba902b7", "b7ad6b7169203331", "c7ad6b7169203332"])
    return Trazado.desde_evento(evento, ahora_ns=lambda: next(reloj), nuevo_id=lambda: next(ids))


def test_el_contexto_del_evento_se_hereda():
    t = _trazado()
    assert t.ctx == T.ContextoTraza(root=ROOT, padre="53995c3f42cd8ad8", muestreada=True)
    assert t.heredada is True and t.id_agente == "00f067aa0ba902b7" and t.inicio_ns == 1_000


@pytest.mark.parametrize("evento", [None, {}, {**EVENTO, "padre": "x"}, {**EVENTO, "extra": 1}])
def test_sin_contexto_valido_empieza_una_traza_nueva_sin_padre(evento):
    t = _trazado(evento)
    assert t.heredada is False and t.ctx.padre is None and t.ctx.root != ROOT


def test_los_spans_quedan_colgados_del_agente_y_el_agente_del_que_llamo():
    t = _trazado()
    spans = [{"name": "execute_tool ejecutar_sql", "tipo": "execute_tool", "attrs": {}, "inicio_ns": 2_000, "fin_ns": 3_000},
             {"name": "chat m", "tipo": "chat", "attrs": {}, "inicio_ns": 4_000, "fin_ns": 5_000},
             {"name": "invoke_agent copiloto", "tipo": "invoke_agent", "attrs": {}}]
    herramienta, chat, agente = t.spans_otlp(spans)
    assert agente == {**spans[2], "trace": ROOT, "span": "00f067aa0ba902b7", "padre": "53995c3f42cd8ad8",
                      "inicio_ns": 1_000, "fin_ns": 9_000}
    assert herramienta["padre"] == chat["padre"] == "00f067aa0ba902b7"
    assert {herramienta["span"], chat["span"]} == {"b7ad6b7169203331", "c7ad6b7169203332"}
    assert (herramienta["inicio_ns"], herramienta["fin_ns"]) == (2_000, 3_000)
    assert all(s["trace"] == ROOT for s in (herramienta, chat))


@pytest.mark.parametrize("tiempos", [{}, {"inicio_ns": 2_000}, {"fin_ns": 3_000}])
def test_un_span_sin_tiempos_no_se_inventa_se_omite_y_se_cuenta(tiempos):
    t = _trazado()
    salida = t.spans_otlp([{"name": "chat m", "tipo": "chat", "attrs": {}, **tiempos},
                           {"name": "invoke_agent copiloto", "tipo": "invoke_agent", "attrs": {}}])
    assert [s["tipo"] for s in salida] == ["invoke_agent"] and t.descartes == {"sin_tiempo": 1}


def test_las_cabeceras_hacia_abajo_cuelgan_del_agente():
    t = _trazado()
    assert t.cabecera_xray() == "Root=1-5759e988-bd862e3fe1be46a994272793;Parent=00f067aa0ba902b7;Sampled=1"
    assert t.cabeceras_http() == {"X-Amzn-Trace-Id": t.cabecera_xray(),
                                  "traceparent": f"00-{ROOT}-00f067aa0ba902b7-01"}


def _cliente_lambda():
    return botocore.session.get_session().create_client(
        "lambda", region_name="us-east-1", aws_access_key_id="AKIDEXAMPLE", aws_secret_access_key="secreto-de-prueba")


def _capturar(cliente) -> list[dict]:
    vistas = []

    def enviar(request, **_):
        vistas.append({k: v.decode() if isinstance(v, bytes) else v for k, v in request.headers.items()})
        return AWSResponse(request.url, 200, {}, None)

    cliente.meta.events.register("before-send", enviar)
    return vistas


def test_una_llamada_de_botocore_sale_con_la_traza_de_la_pregunta_no_la_del_entorno(monkeypatch):
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "agente")
    monkeypatch.setenv("_X_AMZN_TRACE_ID", "Root=1-11111111-111111111111111111111111;Parent=2222222222222222;Sampled=0")
    cliente = _cliente_lambda()
    vistas = _capturar(cliente)
    t = _trazado()
    t.propagar(cliente)
    cliente.invoke(FunctionName="herramientas", Payload=b"{}")
    assert vistas[0]["X-Amzn-Trace-Id"] == t.cabecera_xray()


def test_sin_propagar_botocore_manda_la_del_entorno(monkeypatch):
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "agente")
    monkeypatch.setenv("_X_AMZN_TRACE_ID", "Root=1-11111111-111111111111111111111111;Parent=2222222222222222;Sampled=0")
    cliente = _cliente_lambda()
    vistas = _capturar(cliente)
    cliente.invoke(FunctionName="herramientas", Payload=b"{}")
    assert vistas[0]["X-Amzn-Trace-Id"].startswith("Root=1-11111111-")


class Envio:
    def __init__(self):
        self.lotes = []

    def enviar(self, spans, *, recurso):
        self.lotes.append((spans, recurso))
        return True


def test_el_exportador_manda_los_spans_con_ids_al_envio():
    t = _trazado()
    envio = Envio()
    trazar = t.exportador(envio, recurso={"service.name": "x"})
    trazar([{"name": "invoke_agent copiloto", "tipo": "invoke_agent", "attrs": {"lab.run.steps": 1}}])
    [(spans, recurso)] = envio.lotes
    assert recurso == {"service.name": "x"} and spans[0]["span"] == "00f067aa0ba902b7"
