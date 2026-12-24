"""Week 22, activity 4: the model adapters behind `modelo.invocar`, tested with doubles ($0, no cloud, no model).

The AWS default is week 19's path byte for byte; Claude on Vertex and Gemini on the `us` multi-region endpoint
translate the loop's body and response, map token counts to the four usage fields the loop and the budget read, and
turn SDK errors (throttling included) into the ErrorModelo the loop stops on. No adapter reads or writes a key file.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))

from adaptadores import errores, modelo, modelo_gemini, modelo_vertex  # noqa: E402
from agente import modelo as modelo_aws  # noqa: E402
from agente.presupuesto import Politica, Precios, Presupuesto  # noqa: E402
from presupuestos.politica import Limite  # noqa: E402

GUARD = {"guardrailIdentifier": "gid", "guardrailVersion": "3"}
CUERPO = {
    "model": "claude-haiku-4-5-20251001", "max_tokens": 900, "system": "SISTEMA",
    "output_config": {"effort": "low"},
    "tools": [{"name": "describir_esquema", "description": "d",
               "input_schema": {"type": "object", "properties": {"x": {"type": "string"}}}}],
    "messages": [
        {"role": "user", "content": "pregunta"},
        {"role": "assistant", "content": [{"type": "text", "text": "voy"},
                                          {"type": "tool_use", "id": "t1", "name": "describir_esquema",
                                           "input": {"x": "a"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1",
                                      "content": "{\"ok\": true}", "is_error": False}]},
    ],
}


class ClienteSdk:
    """A double of an SDK's client: it records each request, then answers or raises."""

    def __init__(self, respuesta=None, error=None):
        self.pedidos, self.respuesta, self.error = [], respuesta, error

    def _pedir(self, **req):
        self.pedidos.append(copy.deepcopy(req))
        if self.error is not None:
            raise self.error
        return self.respuesta


class ClienteVertex(ClienteSdk):      # AnthropicVertex: client.messages.create(...)
    messages = property(lambda self: SimpleNamespace(create=self._pedir))


class ClienteGemini(ClienteSdk):      # genai.Client: client.models.generate_content(...)
    models = property(lambda self: SimpleNamespace(generate_content=self._pedir))


class ErrorHttp(Exception):
    def __init__(self, codigo, mensaje="detalle que cita la pregunta secreta"):
        super().__init__(mensaje)
        self.status_code = codigo


# ---------- the config value and the AWS default ----------

def test_aws_es_exactamente_el_camino_de_la_semana_19():
    resp = {"output": {"message": {"role": "assistant", "content": [{"text": "ok"}]}}, "stopReason": "end_turn",
            "usage": {"inputTokens": 10, "outputTokens": 2}}
    pedidos = []

    def llamar(req):
        pedidos.append(copy.deepcopy(req))
        return resp

    cfg = modelo_aws.ConfigModelo(modelo_id="m", guardrail=GUARD)
    nuevo = modelo.crear("aws", cliente=llamar, config_aws=cfg)(CUERPO)
    viejo = modelo_aws.api(llamar, config=cfg)(CUERPO)
    assert nuevo == viejo and pedidos[0] == pedidos[1] and len(pedidos) == 2
    with pytest.raises(ValueError):
        modelo.crear("otro", cliente=llamar, config_aws=cfg)


# ---------- Claude on Vertex AI ----------

def _respuesta_vertex():
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text="hola"),
                 SimpleNamespace(type="tool_use", id="t2", name="ejecutar_sql", input={"sql": "SELECT 1"}),
                 SimpleNamespace(type="thinking", thinking="no viaja")],
        stop_reason="tool_use",
        usage=SimpleNamespace(input_tokens=120, output_tokens=30, cache_read_input_tokens=4,
                              cache_creation_input_tokens=5))


def test_vertex_pone_el_modelo_y_quita_effort_para_haiku_4_5_sin_tocar_el_cuerpo():
    original = copy.deepcopy(CUERPO)
    cliente = ClienteVertex(respuesta=_respuesta_vertex())
    d = modelo_vertex.api(cliente, modelo_id="claude-haiku-4-5")(CUERPO)
    req = cliente.pedidos[0]
    assert req["model"] == "claude-haiku-4-5" and "output_config" not in req
    assert req["max_tokens"] == 900 and req["system"] == "SISTEMA" and req["tools"] == CUERPO["tools"]
    assert CUERPO == original
    assert d["content"] == [{"type": "text", "text": "hola"},
                            {"type": "tool_use", "id": "t2", "name": "ejecutar_sql", "input": {"sql": "SELECT 1"}}]
    assert d["stop_reason"] == "tool_use"
    assert d["usage"] == {"input_tokens": 120, "output_tokens": 30, "cache_read_input_tokens": 4,
                          "cache_creation_input_tokens": 5}


def test_vertex_conserva_effort_para_haiku_5_5():
    cliente = ClienteVertex(respuesta=_respuesta_vertex())
    modelo_vertex.api(cliente, modelo_id="claude-haiku-5-5")(CUERPO)
    assert cliente.pedidos[0]["output_config"] == {"effort": "low"}
    assert modelo_vertex.acepta_esfuerzo("claude-haiku-5-5@20251001") is True
    assert modelo_vertex.acepta_esfuerzo("claude-haiku-4-5") is False


@pytest.mark.parametrize("parada, esperado", [(None, "end_turn"), ("max_tokens", "max_tokens"),
                                              ("stop_sequence", "end_turn"), ("rara", "end_turn")])
def test_vertex_mapea_stop_reasons_y_completa_usage(parada, esperado):
    resp = SimpleNamespace(content=[], stop_reason=parada, usage=None)
    d = modelo_vertex.respuesta(resp)
    assert d["stop_reason"] == esperado
    assert d["usage"] == {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0,
                          "cache_creation_input_tokens": 0}


@pytest.mark.parametrize("excepcion, tipo, codigo", [
    (ErrorHttp(429), errores.CUOTA, 429),
    (ErrorHttp(529), errores.CUOTA, 529),
    (ErrorHttp(500), errores.SERVIDOR, 500),
    (ErrorHttp(400), errores.PETICION, 400),
    (TimeoutError("tarde"), errores.CONEXION, None),
    (RuntimeError("otra cosa"), errores.PETICION, None),
])
def test_errores_y_cuota_se_traducen_sin_el_mensaje_de_la_sdk(excepcion, tipo, codigo):
    with pytest.raises(errores.ErrorModelo) as fin:
        modelo_vertex.api(ClienteVertex(error=excepcion))(CUERPO)
    assert (fin.value.tipo, fin.value.codigo) == (tipo, codigo)
    assert "pregunta secreta" not in str(fin.value)
    assert str(fin.value) == (f"{tipo} ({codigo})" if codigo is not None else tipo)


@pytest.mark.parametrize("valor, codigo", [(503, 503), ("503", None), (True, None), (None, None)])
def test_error_del_sdk_con_response_status_code(valor, codigo):
    e = Exception("x")
    e.response = SimpleNamespace(status_code=valor)
    assert errores.codigo_http(e) == codigo
    assert errores.traducir(e).tipo == (errores.SERVIDOR if codigo else errores.PETICION)


def test_vertex_construye_el_cliente_en_us_east5_sin_llave(monkeypatch):
    visto = {}

    class FalsoVertex:
        def __init__(self, **kw):
            visto.update(kw)

    import anthropic
    monkeypatch.setattr(anthropic, "AnthropicVertex", FalsoVertex)
    modelo_vertex.cliente("proyecto-prueba")
    assert visto == {"region": "us-east5", "project_id": "proyecto-prueba"}
    assert "credentials" not in visto and "access_token" not in visto


# ---------- Gemini on the `us` multi-region endpoint ----------

def _respuesta_gemini():
    partes = [SimpleNamespace(thought=True, text="pienso", function_call=None),
              SimpleNamespace(thought=False, text="hola", function_call=None),
              SimpleNamespace(thought=False, text=None, function_call=SimpleNamespace(name="ejecutar_sql",
                                                                                       args={"sql": "SELECT 1"},
                                                                                       id=None))]
    return SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=partes), finish_reason="STOP")],
        usage_metadata=SimpleNamespace(prompt_token_count=100, candidates_token_count=20, thoughts_token_count=30,
                                       cached_content_token_count=5))


def test_gemini_traduce_sistema_mensajes_herramientas_y_tool_result():
    cliente = ClienteGemini(respuesta=_respuesta_gemini())
    modelo_gemini.api(cliente, modelo_id="gemini-3.5-flash")(CUERPO)
    req = cliente.pedidos[0]
    assert req["model"] == "gemini-3.5-flash"
    assert [c["role"] for c in req["contents"]] == ["user", "model", "user"]
    assert req["contents"][0]["parts"] == [{"text": "pregunta"}]
    assert req["contents"][1]["parts"][0] == {"text": "voy"}
    assert req["contents"][1]["parts"][1] == {"function_call": {"name": "describir_esquema", "args": {"x": "a"}}}
    assert req["contents"][2]["parts"] == [{"function_response": {"name": "describir_esquema",
                                                                  "response": {"result": "{\"ok\": true}"}}}]
    assert req["config"]["system_instruction"] == "SISTEMA"
    assert req["config"]["max_output_tokens"] == 900
    declaracion = req["config"]["tools"][0]["function_declarations"][0]
    assert declaracion == {"name": "describir_esquema", "description": "d",
                           "parameters_json_schema": CUERPO["tools"][0]["input_schema"]}
    assert "output_config" not in str(req) and "effort" not in str(req)
    assert req["config"]["thinking_config"] == {"thinking_level": "LOW"}


def test_gemini_traduce_el_esfuerzo_del_bucle_a_su_nivel_de_razonamiento():
    """Gemini 3.5 Flash thinks at MEDIUM unless it is told otherwise, and thinking is billed as output."""
    from google.genai import types
    for esfuerzo, nivel in (("low", "LOW"), ("medium", "MEDIUM"), ("high", "HIGH")):
        cfg = modelo_gemini.config({**CUERPO, "output_config": {"effort": esfuerzo}})
        assert cfg["thinking_config"] == {"thinking_level": nivel}
        assert types.GenerateContentConfig(**cfg).thinking_config.thinking_level.name == nivel
    assert "thinking_config" not in modelo_gemini.config({"messages": []})
    with pytest.raises(ValueError, match="effort"):
        modelo_gemini.config({"messages": [], "output_config": {"effort": "extremo"}})


def test_gemini_respuesta_convierte_funciones_y_suma_thoughts_a_la_salida():
    d = modelo_gemini.api(ClienteGemini(respuesta=_respuesta_gemini()))(CUERPO)
    assert d["content"][0] == {"type": "text", "text": "hola"}
    assert d["content"][1]["type"] == "tool_use" and d["content"][1]["name"] == "ejecutar_sql"
    assert d["content"][1]["input"] == {"sql": "SELECT 1"}
    assert d["content"][1]["id"].startswith("toolu_") and len(d["content"][1]["id"]) == 22
    assert d["stop_reason"] == "tool_use"
    # Gemini's prompt count (100) includes the 5 read from the cache; the loop and its budget price them apart.
    assert d["usage"] == {"input_tokens": 95, "output_tokens": 50, "cache_read_input_tokens": 5,
                          "cache_creation_input_tokens": 0}


def test_gemini_devuelve_la_firma_de_cada_llamada_en_su_misma_parte():
    """Gemini 3 answers 400 when a function call goes back without its thought signature; in parallel calls only the
    first part carries one. The loop returns the blocks as it got them, so the signature travels in the block."""
    partes = [SimpleNamespace(function_call=SimpleNamespace(name="a", args={}, id="1"), thought_signature=b"firma"),
              SimpleNamespace(function_call=SimpleNamespace(name="b", args={}, id="2"), thought_signature=None)]
    resp = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=partes), finish_reason="STOP")],
                           usage_metadata=None)
    bloques = modelo_gemini.respuesta(resp)["content"]
    resultados = [{"type": "tool_result", "tool_use_id": b["id"], "content": "{}"} for b in bloques]
    historia = {"max_tokens": 9, "messages": [{"role": "assistant", "content": bloques},
                                              {"role": "user", "content": resultados}]}
    enviado = modelo_gemini.contents(historia)
    assert enviado[0]["parts"] == [{"function_call": {"name": "a", "args": {}}, "thought_signature": b"firma"},
                                   {"function_call": {"name": "b", "args": {}}}]
    assert [p["function_response"]["name"] for p in enviado[1]["parts"]] == ["a", "b"]


def test_gemini_respeta_el_id_de_la_llamada_si_lo_trae():
    resp = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[
        SimpleNamespace(function_call=SimpleNamespace(name="f", args={}, id="call-7"))]),
        finish_reason="STOP")], usage_metadata=None)
    assert modelo_gemini.respuesta(resp)["content"][0]["id"] == "call-7"


@pytest.mark.parametrize("resp, parada", [
    (SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[{"text": "x"}]),
                                                 finish_reason="MAX_TOKENS")]), "max_tokens"),
    (SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[]), finish_reason="SAFETY")]),
     "end_turn"),
    (SimpleNamespace(candidates=[], usage_metadata=None), "end_turn"),
])
def test_gemini_mapea_fin_de_respuesta_y_respuesta_vacia(resp, parada):
    d = modelo_gemini.respuesta(resp)
    assert d["stop_reason"] == parada and set(d["usage"].values()) == {0}


def test_gemini_un_tool_result_sin_su_tool_use_falla_cerrado():
    cuerpo = dict(CUERPO, messages=[{"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "no-existe", "content": "{}"}]}])
    with pytest.raises(ValueError):
        modelo_gemini.peticion(cuerpo, modelo_id="gemini-3.5-flash")


def test_gemini_un_bloque_que_no_conoce_se_rechaza_como_en_converse():
    with pytest.raises(ValueError):
        modelo_gemini.contents({"messages": [{"role": "user", "content": [{"type": "image"}]}]})


@pytest.mark.parametrize("proveedor, cliente, respuesta, modelo_por_omision", [
    ("vertex", "ClienteVertex", _respuesta_vertex, "claude-haiku-4-5"),
    ("gemini", "ClienteGemini", _respuesta_gemini, "gemini-3.5-flash"),
])
def test_cada_proveedor_usa_su_modelo_por_omision_o_el_que_se_le_da(proveedor, cliente, respuesta, modelo_por_omision):
    doble = globals()[cliente](respuesta=respuesta())
    assert modelo.crear(proveedor, cliente=doble)(CUERPO)["stop_reason"] == "tool_use"
    modelo.crear(proveedor, cliente=doble, modelo_id="otro")(CUERPO)
    assert [p["model"] for p in doble.pedidos] == [modelo_por_omision, "otro"]


def test_gemini_tool_result_en_lista_y_cuerpo_sin_herramientas_ni_sistema():
    cuerpo = {"max_tokens": 50, "tools": [], "messages": [
        {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "f", "input": {}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1",
                                      "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}]},
        {"role": "user", "content": []}]}
    req = modelo_gemini.peticion(cuerpo, modelo_id="gemini-3.5-flash")
    assert req["contents"][1]["parts"] == [{"function_response": {"name": "f", "response": {"result": "ab"}}}]
    assert req["config"] == {"max_output_tokens": 50} and len(req["contents"]) == 2
    assert modelo_gemini._texto_tool_result(None) == "" and modelo_gemini._texto_tool_result(7) == "7"


def test_gemini_traduce_cuota_agotada():
    with pytest.raises(errores.ErrorModelo) as fin:
        modelo_gemini.api(ClienteGemini(error=ErrorHttp(429)))(CUERPO)
    assert (fin.value.tipo, fin.value.codigo) == (errores.CUOTA, 429)


def test_gemini_construye_el_cliente_vertex_en_la_region_us(monkeypatch):
    visto = {}

    class FalsoGenai:
        @staticmethod
        def Client(**kw):  # noqa: N802 — the SDK's name
            visto.update(kw)
            return object()

    import google.genai
    monkeypatch.setattr(google.genai, "Client", FalsoGenai.Client)
    modelo_gemini.cliente("proyecto-prueba")
    assert visto == {"vertexai": True, "project": "proyecto-prueba", "location": "us"}
    assert "api_key" not in visto and "credentials" not in visto


# ---------- the loop's budget reads the same fields ----------

def test_el_presupuesto_de_la_semana_19_lee_los_tokens_del_adaptador():
    from agente.presupuesto import Presupuesto as P
    pol = Politica(tarea=Limite(usd=1.0, tokens=100_000), min_salida=1, max_salida=4000)
    precios = Precios(entrada_1m=1.1, salida_1m=5.5)
    p = P(pol, "claude-haiku-4-5-20251001", precios)   # week 19's MODELO, the one prices.json knows
    cliente = ClienteVertex(respuesta=_respuesta_vertex())
    resp = p.envolver(modelo_vertex.api(cliente, modelo_id="claude-haiku-4-5"))(CUERPO)
    assert resp["usage"]["input_tokens"] == 120 and resp["usage"]["output_tokens"] == 30
    assert p.por_llamada[0]["entrada"] == 120 and p.por_llamada[0]["salida"] == 30
    assert p.cache_lectura == 4 and p.cache_escritura == 5 and p.costo_cache > 0 and p.gastado.tokens > 0


# ---------- no key file is read or written ----------

PROHIBIDO = ("from_service_account_file", "from_service_account_info", "GOOGLE_APPLICATION_CREDENTIALS",
             "api_key=", "private_key")


def test_ningun_adaptador_lee_ni_escribe_un_archivo_de_llave():
    fuentes = sorted((RAIZ / "semana-22" / "adaptadores").glob("*.py"))
    assert len(fuentes) >= 8
    malos = [(f.name, p) for f in fuentes for p in PROHIBIDO if p in f.read_text(encoding="utf-8")]
    assert malos == []
