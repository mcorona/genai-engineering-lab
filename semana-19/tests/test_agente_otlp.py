"""Week 20, activity 7 (ADR 0019): the agent's spans as one OTLP/JSON request, signed with SigV4. Offline ($0): the
transport is a stub and the credentials are fake."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from botocore.credentials import Credentials

S19 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S19))

from agente import otlp as O  # noqa: E402

ROOT = "5759e988bd862e3fe1be46a994272793"
CREDENCIALES = Credentials("AKIDEXAMPLE", "secreto-de-prueba", "token-de-sesion-de-prueba")
RECURSO = {"service.name": "legacybridge-agente", "cloud.region": "us-east-1"}


def _span(nombre="invoke_agent copiloto", tipo="invoke_agent", attrs=None, span="00f067aa0ba902b7", padre=None,
          inicio=1_765_000_000_000_000_000, fin=1_765_000_001_500_000_000):
    return {"name": nombre, "tipo": tipo, "attrs": attrs if attrs is not None else {"lab.run.steps": 3},
            "trace": ROOT, "span": span, "padre": padre, "inicio_ns": inicio, "fin_ns": fin}


def _unico(peticion: dict) -> list[dict]:
    [rs] = peticion["resourceSpans"]
    [ss] = rs["scopeSpans"]
    return ss["spans"]


def test_la_peticion_lleva_ids_padres_tiempos_y_recurso():
    hijo = _span("chat haiku", "chat", {"gen_ai.usage.input_tokens": 10}, span="b7ad6b7169203331",
                 padre="00f067aa0ba902b7", inicio=1_765_000_000_100_000_000, fin=1_765_000_000_900_000_000)
    p = O.peticion([_span(padre="53995c3f42cd8ad8"), hijo], recurso=RECURSO)
    [rs] = p["resourceSpans"]
    assert {a["key"]: a["value"] for a in rs["resource"]["attributes"]} == {
        "service.name": {"stringValue": "legacybridge-agente"}, "cloud.region": {"stringValue": "us-east-1"}}
    agente, chat = _unico(p)
    assert agente["traceId"] == ROOT and agente["spanId"] == "00f067aa0ba902b7"
    assert agente["parentSpanId"] == "53995c3f42cd8ad8" and chat["parentSpanId"] == "00f067aa0ba902b7"
    assert chat["startTimeUnixNano"] == "1765000000100000000" and chat["endTimeUnixNano"] == "1765000000900000000"
    assert agente["kind"] == O.KIND_INTERNAL and chat["kind"] == O.KIND_CLIENT


def test_un_span_raiz_no_lleva_padre():
    [agente] = _unico(O.peticion([_span(padre=None)], recurso=RECURSO))
    assert "parentSpanId" not in agente


def test_cada_tipo_de_valor_va_en_su_campo_otlp():
    attrs = {"a.texto": "ok", "a.bool": True, "a.entero": 7, "a.real": 0.25}
    [s] = _unico(O.peticion([_span(attrs=attrs)], recurso=RECURSO))
    assert {a["key"]: a["value"] for a in s["attributes"]} == {
        "a.texto": {"stringValue": "ok"}, "a.bool": {"boolValue": True}, "a.entero": {"intValue": "7"},
        "a.real": {"doubleValue": 0.25}}


@pytest.mark.parametrize("valor", [["lista"], {"d": 1}, None, b"bytes"])
def test_un_valor_que_el_esquema_no_permite_se_rechaza(valor):
    with pytest.raises(O.SpanInvalido):
        O.peticion([_span(attrs={"a": valor})], recurso=RECURSO)


def test_un_error_marca_el_estado_del_span():
    [s] = _unico(O.peticion([_span(attrs={"error.type": "timeout"})], recurso=RECURSO))
    assert s["status"] == {"code": O.STATUS_ERROR}
    [s] = _unico(O.peticion([_span()], recurso=RECURSO))
    assert s["status"] == {"code": O.STATUS_UNSET}


@pytest.mark.parametrize("cambio", [
    {"trace": "abc"}, {"span": "0" * 16}, {"padre": "53995c3f42cd8ad8\r\n"}, {"inicio_ns": 5, "fin_ns": 4},
    {"inicio_ns": -1}, {"fin_ns": "1"}, {"tipo": "otro"},
])
def test_un_span_con_ids_o_tiempos_invalidos_se_rechaza(cambio):
    span = {**_span(), **cambio}
    with pytest.raises(O.SpanInvalido):
        O.peticion([span], recurso=RECURSO)


def test_la_url_sale_solo_de_una_region_valida():
    assert O.url("us-east-1") == "https://xray.us-east-1.amazonaws.com/v1/traces"
    for mala in ["", "us-east-1.evil.com/x?", "US-EAST-1", "us-east-1/", "localhost", "us-east-1 "]:
        with pytest.raises(ValueError):
            O.url(mala)


def test_la_firma_es_sigv4_para_xray_en_la_region():
    cuerpo = b'{"resourceSpans": []}'
    cab = O.firmar(cuerpo, region="us-east-1", credenciales=CREDENCIALES)
    assert cab["Content-Type"] == "application/json"
    assert cab["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/")
    assert "/us-east-1/xray/aws4_request" in cab["Authorization"]
    assert cab["X-Amz-Security-Token"] == "token-de-sesion-de-prueba"
    assert "secreto-de-prueba" not in json.dumps(cab)


class Transporte:
    def __init__(self, estado=200, error=None):
        self.estado, self.error, self.llamadas = estado, error, []

    def __call__(self, url, cuerpo, cabeceras, timeout):
        self.llamadas.append({"url": url, "cuerpo": cuerpo, "cabeceras": cabeceras, "timeout": timeout})
        if self.error:
            raise self.error
        return self.estado


def _envio(transporte, **kw):
    return O.EnvioOtlp(region="us-east-1", credenciales=lambda: CREDENCIALES, post=transporte, **kw)


def test_el_envio_hace_una_sola_peticion_firmada_con_tope_de_tiempo():
    t = Transporte()
    envio = _envio(t)
    assert envio.enviar([_span()], recurso=RECURSO) is True
    [llamada] = t.llamadas
    assert llamada["url"] == "https://xray.us-east-1.amazonaws.com/v1/traces"
    assert llamada["timeout"] == O.TIMEOUT_S == 3
    assert json.loads(llamada["cuerpo"])["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["spanId"] == "00f067aa0ba902b7"
    assert envio.enviados == 1 and not envio.descartes


def test_sobre_el_tope_de_spans_no_se_envia_nada_y_se_cuenta():
    t = Transporte()
    envio = _envio(t, max_spans=2)
    assert envio.enviar([_span(span=f"{i + 1:016x}") for i in range(3)], recurso=RECURSO) is False
    assert t.llamadas == [] and envio.descartes == {"spans": 1}


def test_sobre_el_tope_de_bytes_no_se_envia_nada_y_se_cuenta():
    t = Transporte()
    envio = _envio(t, max_bytes=200)
    assert envio.enviar([_span()], recurso=RECURSO) is False
    assert t.llamadas == [] and envio.descartes == {"bytes": 1}


def test_los_topes_por_omision_estan_bajo_los_limites_del_endpoint():
    assert O.MAX_SPANS == 256 <= 10_000 and O.MAX_BYTES == 512 * 1024 <= 5 * 1024 * 1024


@pytest.mark.parametrize("transporte,motivo", [
    (Transporte(estado=403), "http_403"), (Transporte(estado=500), "http_500"),
    (Transporte(error=TimeoutError("lento")), "TimeoutError"), (Transporte(error=OSError("red")), "OSError"),
])
def test_un_fallo_del_envio_nunca_sube_y_se_cuenta_sin_reintento(transporte, motivo):
    envio = _envio(transporte)
    assert envio.enviar([_span()], recurso=RECURSO) is False
    assert len(transporte.llamadas) == 1 and envio.descartes == {motivo: 1}


def test_un_span_invalido_se_cuenta_y_no_se_envia():
    t = Transporte()
    envio = _envio(t)
    assert envio.enviar([{**_span(), "trace": "malo"}], recurso=RECURSO) is False
    assert t.llamadas == [] and envio.descartes == {"span_invalido": 1}


def test_sin_credenciales_no_se_envia():
    t = Transporte()
    envio = O.EnvioOtlp(region="us-east-1", credenciales=lambda: None, post=t)
    assert envio.enviar([_span()], recurso=RECURSO) is False
    assert t.llamadas == [] and envio.descartes == {"sin_credenciales": 1}


def test_una_lista_vacia_no_llama_al_endpoint():
    t = Transporte()
    assert _envio(t).enviar([], recurso=RECURSO) is True and t.llamadas == []


def test_el_transporte_real_solo_habla_https_y_usa_la_sesion_de_botocore(monkeypatch):
    with pytest.raises(ValueError):
        O.post_https("http://xray.us-east-1.amazonaws.com/v1/traces", b"{}", {}, 3)
    with pytest.raises(ValueError):
        O.post_https("file:///etc/passwd", b"{}", {}, 3)
    vistas = []

    class Sesion:
        def __init__(self, timeout):
            vistas.append(timeout)

        def send(self, req):
            vistas.append((req.method, req.url, req.body, req.headers["Content-Type"]))
            return type("R", (), {"status_code": 403})()

    monkeypatch.setattr(O, "URLLib3Session", Sesion)
    estado = O.post_https(O.url("us-east-1"), b"{}", {"Content-Type": "application/json"}, 3)
    assert estado == 403
    assert vistas == [3, ("POST", "https://xray.us-east-1.amazonaws.com/v1/traces", b"{}", "application/json")]


def test_los_bordes_de_tiempo_valen_cero_y_un_span_instantaneo():
    [s] = _unico(O.peticion([_span(inicio=0, fin=0)], recurso=RECURSO))
    assert s["startTimeUnixNano"] == s["endTimeUnixNano"] == "0"


def test_justo_en_el_tope_de_spans_y_de_bytes_si_se_envia():
    spans = [_span(span=f"{i + 1:016x}") for i in range(2)]
    t = Transporte()
    assert _envio(t, max_spans=2).enviar(spans, recurso=RECURSO) is True
    tamano = len(json.dumps(O.peticion(spans, recurso=RECURSO), separators=(",", ":")).encode("utf-8"))
    assert _envio(t, max_bytes=tamano).enviar(spans, recurso=RECURSO) is True
    envio = _envio(t, max_bytes=tamano - 1)
    assert envio.enviar(spans, recurso=RECURSO) is False and envio.descartes == {"bytes": 1}


@pytest.mark.parametrize("estado,ok", [(199, False), (200, True), (299, True), (300, False)])
def test_solo_un_2xx_cuenta_como_enviado(estado, ok):
    envio = _envio(Transporte(estado=estado))
    assert envio.enviar([_span()], recurso=RECURSO) is ok
    assert envio.descartes == ({} if ok else {f"http_{estado}": 1})
