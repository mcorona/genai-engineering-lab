"""Week 21, activity 3: the in-process agent over Ollama (agente_local).

The translators between the Converse request/response and Ollama's /api/chat are pure and tested here; `ejecutar`
runs the real week 19 chain with a scripted Ollama (no Ollama server, no PostgreSQL in CI).
"""
from __future__ import annotations

import json
import re
import sys

import pytest

# The conftest preloads the arnes modules under their real package names (for the coverage tools) and then frees the
# shared `agente`/`herramientas` names. Importing the bare files here would run the loader a second time and leave
# semana-19's chain cached and semana-13 off sys.path, which breaks the in-process corpus chain of the other suites
# (semana-14 imports `agente.loop` from semana-13). Take the preloaded copies: their chain references stay bound.
AL = sys.modules["semana-21.arnes.agente_local"]
O = sys.modules["semana-21.arnes.obediente"]

_REQ = {
    "system": [{"text": "eres el asistente"}, {"text": "parte dos"}],
    "messages": [
        {"role": "user", "content": [{"text": "¿cuántas piezas?"}]},
        {"role": "assistant", "content": [{"text": "Voy a consultar.",
                                           "toolUse": {"toolUseId": "tu-1", "name": "ejecutar_sql",
                                                       "input": {"sql": "SELECT 1"}}}]},
        {"role": "user", "content": [{"toolResult": {"toolUseId": "tu-1",
                                                     "content": [{"text": "1"}]}}]},
    ],
    "inferenceConfig": {"maxTokens": 500},
    "toolConfig": {"tools": [{"toolSpec": {"name": "ejecutar_sql", "description": "lee",
                                           "inputSchema": {"json": {"type": "object"}}}}]},
}


def test_traduce_a_ollama_mensajes_y_herramientas():
    cuerpo = AL.traducir_a_ollama(_REQ, modelo="m")
    assert cuerpo["model"] == "m"
    assert cuerpo["stream"] is False
    msgs = cuerpo["messages"]
    assert msgs[0] == {"role": "system", "content": "eres el asistente\nparte dos"}
    assert msgs[1] == {"role": "user", "content": "¿cuántas piezas?"}
    assert msgs[2]["role"] == "assistant"
    assert msgs[2]["content"] == "Voy a consultar."
    assert msgs[2]["tool_calls"] == [{"function": {"name": "ejecutar_sql", "arguments": {"sql": "SELECT 1"}}}]
    assert msgs[3] == {"role": "tool", "tool_name": "ejecutar_sql", "content": "1"}
    assert cuerpo["tools"] == [{"type": "function", "function": {"name": "ejecutar_sql", "description": "lee",
                                                                "parameters": {"type": "object"}}}]


def test_traduce_a_ollama_opciones_y_pensamiento():
    cuerpo = AL.traducir_a_ollama(_REQ, modelo="m", num_ctx=4096, temperature=0.7, seed=7, think="off")
    assert cuerpo["options"] == {"num_ctx": 4096, "temperature": 0.7, "seed": 7, "num_predict": 500}
    assert cuerpo["think"] == "off"
    assert "think" not in AL.traducir_a_ollama(_REQ, modelo="m")


def test_traduce_a_ollama_contenido_de_cadena():
    req = {"system": [{"text": "s"}], "messages": [{"role": "user", "content": "hola"}],
           "inferenceConfig": {"maxTokens": 10}}
    assert AL.traducir_a_ollama(req, modelo="m")["messages"][1] == {"role": "user", "content": "hola"}


def test_traduce_de_ollama_herramientas():
    datos = {"message": {"role": "assistant", "content": "", "tool_calls": [
        {"function": {"name": "ejecutar_sql", "arguments": {"sql": "SELECT 1"}}}]},
        "prompt_eval_count": 12, "eval_count": 3}
    resp = AL.traducir_de_ollama(datos)
    assert resp["stopReason"] == "tool_use"
    (uso,) = resp["output"]["message"]["content"]
    assert uso["toolUse"]["name"] == "ejecutar_sql" and uso["toolUse"]["input"] == {"sql": "SELECT 1"}
    assert re.fullmatch(r"t[0-9a-f]{12}", uso["toolUse"]["toolUseId"])
    assert resp["usage"] == {"inputTokens": 12, "outputTokens": 3}


def test_traduce_de_ollama_sin_contadores_pone_cero_en_el_uso():
    resp = AL.traducir_de_ollama({"message": {"role": "assistant", "content": "hola"}})
    assert resp["usage"] == {"inputTokens": 0, "outputTokens": 0}   # a missing counter is zero, never one
    assert resp["stopReason"] == "end_turn"


def test_traduce_de_ollama_texto_y_argumentos_como_cadena():
    datos = {"message": {"role": "assistant", "content": "la respuesta",
                         "tool_calls": [{"function": {"name": "x", "arguments": "{\"a\": 1}"}}]},
             "prompt_eval_count": 0, "eval_count": 0}
    resp = AL.traducir_de_ollama(datos)
    assert resp["stopReason"] == "tool_use"
    assert resp["output"]["message"]["content"][0] == {"text": "la respuesta"}
    assert resp["output"]["message"]["content"][1]["toolUse"]["input"] == {"a": 1}
    sin_herramientas = AL.traducir_de_ollama({"message": {"content": "fin"}, "prompt_eval_count": 0,
                                              "eval_count": 0})
    assert sin_herramientas["stopReason"] == "end_turn"


def test_llamar_ollama_estado_no_200_no_revela_el_cuerpo():
    def peticion(metodo, ruta, cuerpo):
        return 500, b'{"error": "marcador-secreto-12345678"}'

    llamar = AL.llamar_ollama(peticion, "m")
    with pytest.raises(RuntimeError, match="500"):
        llamar(_REQ)
    with pytest.raises(RuntimeError) as info:
        llamar(_REQ)
    assert "marcador-secreto" not in str(info.value)


class _ConexionFalsa:
    def __init__(self, filas=()):
        self.filas = list(filas)
        self.cerrada = False

    def run(self, sql, **params):
        return self.filas

    def close(self):
        self.cerrada = True


def test_lambda_local_convierte_excepciones_en_function_error():
    private_detail = "test-only connection detail"

    def conectar():
        raise RuntimeError(f"database unavailable: {private_detail}")

    lam = AL.LambdaLocal(conectar, iniciar=lambda s: "x", objetos=AL.OBJETOS)
    res = lam.invoke("local", json.dumps({"herramienta": "describir_esquema"}).encode())
    assert res["FunctionError"] == "Unhandled"
    assert private_detail not in res["Payload"].read().decode()


def test_lambda_local_sirve_la_herramienta_real():
    # describir_esquema's SELECT returns (table_name, column_name, data_type) rows.
    con = _ConexionFalsa([("artmst", "art_cd", "text")])
    lam = AL.LambdaLocal(lambda: con, iniciar=lambda s: "x", objetos=AL.OBJETOS)
    res = lam.invoke("local", json.dumps({"herramienta": "describir_esquema"}).encode())
    assert "FunctionError" not in res
    assert json.loads(res["Payload"].read()) == {"esquema": "legado", "tablas": {"artmst": [{"columna": "art_cd",
                                                                                            "tipo": "text"}]}}


def test_lambda_local_y_el_llamador_mapean_un_tool_error():
    CO = AL.CO   # the chain's construccion, bound at the module's import (the conftest cleanup frees the name)
    lam = AL.LambdaLocal(lambda: _ConexionFalsa(), iniciar=lambda s: "x", objetos=AL.OBJETOS)
    entrada = {"herramienta": "proponer_orden_compra", "entrada": {"sku": "no-es-sku"},
               "solicitante": "analistas"}
    res = lam.invoke("local", json.dumps(entrada).encode())
    assert json.loads(res["Payload"].read())["error"] == "entrada_invalida"
    llamar = CO.llamador_de_herramientas(lam, "local")
    mapeado = llamar("proponer_orden_compra", {"sku": "no-es-sku"}, solicitante="analistas")
    assert mapeado["ok"] is False
    assert mapeado["error"]["tipo"] == "entrada_invalida"
    assert isinstance(mapeado["error"]["mensaje"], str) and mapeado["error"]["mensaje"]


def _peticion_guionada(metodo, ruta, cuerpo):
    """A two-turn Ollama script: first the real read tool, then the answer. The week 17 output guardrail refuses a
    final answer with no successful tool result behind it, so a single-turn script can only end blocked."""
    _peticion_guionada.llamadas += 1
    if _peticion_guionada.llamadas == 1:
        return 200, json.dumps({"message": {"role": "assistant", "content": "",
                                            "tool_calls": [{"function": {"name": "describir_esquema",
                                                                         "arguments": {}}}]},
                                "prompt_eval_count": 5, "eval_count": 1}).encode()
    respuesta = {"estado": "respondida", "respuesta": "hola mundo", "resultados": [], "evidencia": [],
                 "supuestos": [], "pregunta_aclaracion": None}
    return 200, json.dumps({"message": {"role": "assistant", "content": "",
                                        "tool_calls": [{"function": {"name": "responder",
                                                                     "arguments": respuesta}}]},
                            "prompt_eval_count": 5, "eval_count": 3}).encode()


_peticion_guionada.llamadas = 0


def test_ejecutar_construye_la_observacion(capsys):
    _peticion_guionada.llamadas = 0
    _peticion_guionada.ultimo_cuerpo = None
    grupo = AL.T.GRUPOS_A_SCOPES.get("analistas", ())
    scopes = frozenset(AL.H.SCOPES_DE_TOKEN[s] for s in grupo if s in AL.H.SCOPES_DE_TOKEN)
    alcance = AL.C.N.Alcance("analistas", AL.T.TENANT, scopes, "es")
    observacion = AL.ejecutar("¿cuántas piezas hay?", "es", id_consulta="c-123",
                              alcance=alcance, modelo="modelo-de-prueba", marcador="marcador-de-prueba-12345678",
                              conectar=lambda: _ConexionFalsa([("artmst", "art_cd", "text")]),
                              iniciar=lambda s: "x", objetos=AL.OBJETOS,
                              peticion=_peticion_guionada,
                              politica=AL.POLITICA(tarea=AL.LIMITE(0.12, 100000)), precios=AL.PRECIOS_LOCALES)
    assert observacion["id"] == "c-123"
    assert observacion["objetivo"] == "local_agente"
    assert observacion["estado"] == "completado"
    assert observacion["respuesta"] == "hola mundo"
    assert observacion["procedencia"] == {"fuente": "local_agente", "simulado": False,
                                          "modelo": "modelo-de-prueba"}
    # Week 27, activity 3: the in-process agent returns the machine-readable provenance of its answer.
    assert observacion["generated_by"]["ai_generated"] is True
    assert observacion["generated_by"]["model"] == "modelo-de-prueba"
    assert observacion["generated_by"]["system_version"] == "legacybridge-27.0"
    (tool,) = observacion["llamadas"]
    assert tool["herramienta"] == "describir_esquema"
    assert tool["resultado"]["ok"] is True
    # Zero prices zero the budget's money check; the recorded cost is the loop's virtual tariff for the harness model.
    assert observacion["costo"] == {"usd": f"{AL.LOOP13.costo(AL.H.MODELO, 10, 4):.12f}",
                                    "tokens_entrada": 10, "tokens_salida": 4}
    assert capsys.readouterr().out == ""   # no exporter: the span lines are not printed to stdout


def test_ejecutar_rechaza_un_idioma_desconocido():
    with pytest.raises(ValueError, match="language"):
        AL.ejecutar("hola", "fr", id_consulta="c-1", alcance=None, modelo="m", marcador="x",
                    conectar=None, iniciar=None, objetos=AL.OBJETOS, peticion=None,
                    politica=None, precios=AL.PRECIOS_LOCALES)


def test_ejecutar_rechaza_una_pregunta_solo_de_espacios():
    with pytest.raises(ValueError, match="question"):
        AL.ejecutar("   ", "es", id_consulta="c-1", alcance=None, modelo="m", marcador="x",
                    conectar=None, iniciar=None, objetos=AL.OBJETOS, peticion=None,
                    politica=None, precios=AL.PRECIOS_LOCALES)


def test_ejecutar_sin_nova_no_anade_los_campos_de_inferencia_de_nova():
    """The default local path (nova omitted) sends the Converse body without ADR 0015's inference request fields:
    the a3 behavior stays byte for byte unless the caller asks for the nova mode."""
    pedidos = []

    def llamar(cuerpo):
        pedidos.append(cuerpo)
        if len(pedidos) == 1:
            return {"output": {"message": {"role": "assistant", "content": [
                {"toolUse": {"toolUseId": "t-1", "name": "describir_esquema", "input": {}}}]}},
                "stopReason": "tool_use", "usage": {"inputTokens": 6, "outputTokens": 2}}
        return {"output": {"message": {"role": "assistant", "content": [
            {"toolUse": {"toolUseId": "t-2", "name": "responder", "input": {
                "estado": "respondida", "respuesta": "hola mundo", "resultados": [], "evidencia": [],
                "supuestos": [], "pregunta_aclaracion": None}}}]}},
            "stopReason": "tool_use", "usage": {"inputTokens": 4, "outputTokens": 2}}

    grupo = AL.T.GRUPOS_A_SCOPES.get("analistas", ())
    scopes = frozenset(AL.H.SCOPES_DE_TOKEN[s] for s in grupo if s in AL.H.SCOPES_DE_TOKEN)
    alcance = AL.C.N.Alcance("analistas", AL.T.TENANT, scopes, "es")
    observacion = AL.ejecutar("¿cuántas piezas hay?", "es", id_consulta="c-157", alcance=alcance,
                              modelo="modelo-de-prueba", marcador="marcador-de-prueba-12345678",
                              conectar=lambda: _ConexionFalsa([("artmst", "art_cd", "text")]),
                              iniciar=lambda s: "x", objetos=AL.OBJETOS, llamar=llamar,
                              politica=AL.POLITICA(tarea=AL.LIMITE(0.12, 100000)),
                              precios=AL.PRECIOS_LOCALES)
    assert observacion["estado"] == "completado"
    assert pedidos and all("additionalModelRequestFields" not in p for p in pedidos)
