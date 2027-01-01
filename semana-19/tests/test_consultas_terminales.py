"""Week 20, activity 6 (H4, ADR 0018): every question reaches a terminal state, offline ($0, no AWS).

The agent can fail where the worker's `except` never runs (timeout, crash, import error). Three pieces close that:
the on-failure destination (`consultas/fallo.py`), the worker's own deadline, and the read's safety net. A forced
failure for the live test exists only in the lab profile.
"""
from __future__ import annotations

import json
import logging
import sys
from decimal import Decimal
from pathlib import Path

import pytest

S19 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S19))

from consultas import api, fallo, worker  # noqa: E402

ID = "0f8fad5b-d9cb-469f-a165-70867728950e"
TOKEN = "eyJ.token-del-usuario.firma"            # gitleaks:allow -- synthetic canary, not a token
PREGUNTA = "PREGUNTA-CANARIO-4412"
PLAZO, MARGEN, VENCIMIENTO = 98, 22, 210


def registro(condicion="RetriesExhausted", mensaje="2026-12-02T18:00:00.000Z abc Task timed out after 120.00 seconds",
             id_consulta=ID):
    """An asynchronous invocation record as Lambda sends it to the destination: the original event in full."""
    return {"version": "1.0", "timestamp": "2026-12-02T18:00:00.000Z",
            "requestContext": {"requestId": "r-1", "functionArn": "arn:aws:lambda:us-east-1:123456789012:function:x:$LATEST",
                               "condition": condicion, "approximateInvokeCount": 1},
            "requestPayload": {"id": id_consulta, "claims": {"sub": "u"}, "pregunta": PREGUNTA, "token": TOKEN},
            "responseContext": {"statusCode": 200, "executedVersion": "$LATEST", "functionError": "Unhandled"},
            "responsePayload": {"errorMessage": mensaje}}


class Tabla:
    """The questions table with DynamoDB's conditional update: only a row still en_curso changes."""

    def __init__(self, filas=None):
        self.filas = filas if filas is not None else {ID: {"id": ID, "estado": "en_curso", "creada": 1000}}

    def marcar(self, id_consulta, motivo):
        fila = self.filas.get(id_consulta)
        if not fila or fila["estado"] != "en_curso":
            return False
        fila.update({"estado": "error", "motivo": motivo})
        return True


# (a) The on-failure destination

@pytest.mark.parametrize("reg, motivo", [
    (registro(), "timeout"),
    (registro(mensaje="RequestId: r-1 Error: Runtime exited with error: exit status 1"), "crash"),
    (registro(condicion="EventAgeExceeded", mensaje=""), "vencida"),
    (registro(condicion=None, mensaje=""), "vencida"),
])
def test_el_destino_marca_la_consulta_con_su_motivo(reg, motivo):
    t = Tabla()
    assert fallo.marcar(reg, actualizar=t.marcar) == {"id_corto": ID[:8], "motivo": motivo, "marcada": True}
    assert t.filas[ID] == {"id": ID, "estado": "error", "motivo": motivo, "creada": 1000}


def test_una_respuesta_ya_guardada_no_se_pisa_y_una_segunda_entrega_no_cambia_nada():
    t = Tabla({ID: {"id": ID, "estado": "respondida", "creada": 1000}})
    assert fallo.marcar(registro(), actualizar=t.marcar)["marcada"] is False
    assert t.filas[ID]["estado"] == "respondida"
    t = Tabla()
    fallo.marcar(registro(), actualizar=t.marcar)
    assert fallo.marcar(registro(mensaje="otro"), actualizar=t.marcar)["marcada"] is False
    assert t.filas[ID]["motivo"] == "timeout"


@pytest.mark.parametrize("malo", [None, "", 7, "c-1", ID + "x", "../" + ID[3:], ID.upper() + "'"])
def test_un_registro_sin_id_valido_no_toca_la_tabla(malo):
    llamadas = []
    r = fallo.marcar(registro(id_consulta=malo), actualizar=lambda *a: llamadas.append(a) or True)
    assert r == {"id_corto": None, "motivo": None, "marcada": False} and llamadas == []


@pytest.mark.parametrize("roto", [{}, {"requestPayload": None}, {"requestPayload": "x"}, {"requestContext": 5}])
def test_un_registro_roto_no_rompe_el_destino(roto):
    assert fallo.marcar(roto, actualizar=lambda *a: True)["marcada"] is False


def test_el_destino_no_escribe_en_el_log_el_token_la_pregunta_ni_el_mensaje(caplog):
    mensaje = "Task timed out MENSAJE-CANARIO-9921"
    with caplog.at_level(logging.DEBUG):
        fallo.marcar(registro(mensaje=mensaje), actualizar=Tabla().marcar)
        fallo.marcar(registro(id_consulta="no-es-un-id"), actualizar=Tabla().marcar)
    assert "timeout" in caplog.text and ID[:8] in caplog.text
    for secreto in (TOKEN, PREGUNTA, "MENSAJE-CANARIO-9921", ID):
        assert secreto not in caplog.text


# (b) The worker's own deadline

@pytest.mark.parametrize("restante, esperado", [(120.0, 98), (100.0, 78), (30.0, 8), (22.0, 0), (5.0, 0)])
def test_el_plazo_del_bucle_es_el_menor_entre_el_configurado_y_lo_que_queda(restante, esperado):
    assert worker.plazo_del_bucle(PLAZO, restante, MARGEN) == esperado


def test_el_trabajador_pasa_el_plazo_al_agente():
    vistos = []
    worker.procesar({"id": ID, "claims": {}, "pregunta": "hola"},
                    correr=lambda ev: vistos.append(ev) or {"estado": "respondida", "respuesta": "ok"},
                    actualizar=lambda i, c: None, plazo_s=41.5)
    assert vistos[0]["max_segundos"] == 41.5


def test_si_el_bucle_se_corta_por_tiempo_la_consulta_es_error_por_tiempo_sin_respuesta_parcial():
    guardado = {}
    worker.procesar({"id": ID, "claims": {}, "pregunta": "hola"},
                    correr=lambda ev: {"estado": "limite_alcanzado", "motivo": "max_segundos",
                                       "respuesta": "parcial", "resultados": [{"clave": "k"}]},
                    actualizar=lambda i, c: guardado.update(c), plazo_s=50)
    assert guardado == {"estado": "error", "motivo": "tiempo", "respuesta": "", "decisiones_json": "[]",
                        "resultados_json": "[]"}


def test_otro_limite_del_presupuesto_sigue_siendo_limite_alcanzado():
    guardado = {}
    worker.procesar({"id": ID, "claims": {}, "pregunta": "hola"},
                    correr=lambda ev: {"estado": "limite_alcanzado", "motivo": "presupuesto_tarea", "respuesta": "x"},
                    actualizar=lambda i, c: guardado.update(c), plazo_s=50)
    assert guardado["estado"] == "limite_alcanzado" and guardado["motivo"] == ""


def test_sin_tiempo_para_el_bucle_no_se_llama_al_agente():
    llamadas, guardado = [], {}
    worker.procesar({"id": ID, "claims": {}, "pregunta": "hola"}, correr=lambda ev: llamadas.append(ev),
                    actualizar=lambda i, c: guardado.update(c), plazo_s=0)
    assert llamadas == [] and guardado["estado"] == "error" and guardado["motivo"] == "tiempo"


def test_una_excepcion_capturada_es_error_por_crash():
    guardado = {}

    def fallar(ev):
        raise RuntimeError("detalle interno")
    worker.procesar({"id": ID, "claims": {}, "pregunta": "hola"}, correr=fallar,
                    actualizar=lambda i, c: guardado.update(c), plazo_s=50)
    assert guardado["estado"] == "error" and guardado["motivo"] == "crash"
    assert "detalle interno" not in json.dumps(guardado)


# (c) The read's safety net, and the reasons the client sees

EXPIRA = 1000 + api.VIGENCIA_SEGUNDOS


def pedir(fila: dict, ahora: float, *, id_consulta: str = ID) -> dict:
    tabla = {ID: {"dueno": api.dueno_de({"sub": "u"}), **fila}}
    e = {"routeKey": "GET /consultas/{id}", "pathParameters": {"id": id_consulta},
         "requestContext": {"authorizer": {"jwt": {"claims": {"sub": "u"}}}}}
    return api.manejar(e, guardar=None, obtener=tabla.get, invocar=None, actualizar=None, ahora=lambda: ahora,
                       vencimiento_s=VENCIMIENTO)


def leer(fila: dict, ahora: float) -> dict:
    r = pedir({"expira": EXPIRA, **fila}, ahora)
    assert r["statusCode"] == 200
    return json.loads(r["body"])


@pytest.mark.parametrize("expira", [EXPIRA, Decimal(EXPIRA)])
def test_an_expired_answer_reads_as_a_missing_one_even_before_dynamodb_deletes_it(expira):
    fila = {"id": ID, "estado": "respondida", "respuesta": "Stock: 4", "creada": 1000, "expira": expira}
    assert json.loads(pedir(fila, EXPIRA - 1)["body"])["respuesta"] == "Stock: 4"
    inexistente = pedir(fila, EXPIRA - 1, id_consulta="no-existe")
    assert inexistente["statusCode"] == 404
    assert pedir(fila, EXPIRA) == pedir(fila, EXPIRA + 1) == inexistente


@pytest.mark.parametrize("campos", [{}, {"expira": None}])
def test_a_row_without_an_expiry_date_is_not_readable(campos):
    fila = {"id": ID, "estado": "respondida", "respuesta": "Stock: 4", "creada": 1000, **campos}
    assert pedir(fila, 1001)["statusCode"] == 404


def test_una_consulta_en_curso_vencida_se_lee_como_error_vencida_sin_escribir():
    fila = {"id": ID, "estado": "en_curso", "creada": 1000}
    assert leer(fila, 1000 + VENCIMIENTO)["estado"] == "en_curso"
    cuerpo = leer(fila, 1000 + VENCIMIENTO + 1)
    assert (cuerpo["estado"], cuerpo["motivo"]) == ("error", "vencida")
    assert fila["estado"] == "en_curso"


def test_el_motivo_de_un_error_llega_al_cliente_y_nada_mas_interno():
    cuerpo = leer({"id": ID, "estado": "error", "motivo": "timeout", "creada": 1000}, 1001)
    assert cuerpo["motivo"] == "timeout" and "expira" not in cuerpo and "dueno" not in cuerpo
    assert "motivo" not in leer({"id": ID, "estado": "respondida", "motivo": "", "creada": 1000}, 1001)


def test_si_el_agente_no_arranca_el_error_es_por_arranque():
    filas = {}

    def invocar(_):
        raise RuntimeError("throttled")
    e = {"routeKey": "POST /consultas", "body": json.dumps({"pregunta": "hola"}),
         "requestContext": {"authorizer": {"jwt": {"claims": {"sub": "u"}}}}}
    r = api.manejar(e, guardar=lambda i: filas.update({i["id"]: i}), obtener=filas.get, invocar=invocar,
                    actualizar=lambda i, estado, motivo: filas[i].update({"estado": estado, "motivo": motivo}),
                    ahora=lambda: 1000, nuevo_id=lambda: ID, vencimiento_s=VENCIMIENTO)
    assert r["statusCode"] == 503
    assert (filas[ID]["estado"], filas[ID]["motivo"]) == ("error", "arranque")


@pytest.mark.parametrize("escenario", ["timeout", "crash", "sin_reporte", "plazo"])
def test_ningun_camino_deja_la_consulta_en_curso_despues_del_vencimiento(escenario):
    """Whatever fails, after timeout + event age + margin the client reads a terminal state."""
    fila = {"id": ID, "estado": "en_curso", "creada": 1000}
    if escenario == "timeout":
        fallo.marcar(registro(), actualizar=Tabla({ID: fila}).marcar)
    elif escenario == "crash":
        fallo.marcar(registro(mensaje="Runtime exited"), actualizar=Tabla({ID: fila}).marcar)
    elif escenario == "plazo":
        worker.procesar({"id": ID, "claims": {}, "pregunta": "x"},
                        correr=lambda ev: {"estado": "limite_alcanzado", "motivo": "max_segundos"},
                        actualizar=lambda i, c: fila.update(c), plazo_s=10)
    assert leer(fila, 1000 + VENCIMIENTO + 1)["estado"] != "en_curso"


# The forced failure of the live test: lab only

@pytest.mark.parametrize("valor", ["timeout", "crash"])
def test_la_falla_forzada_solo_existe_en_lab(valor):
    assert worker.falla_forzada({"S19_PERFIL": "lab", "S19_FORZAR_FALLO": valor}) == valor
    with pytest.raises(RuntimeError):
        worker.falla_forzada({"S19_PERFIL": "prod", "S19_FORZAR_FALLO": valor})
    with pytest.raises(RuntimeError):
        worker.falla_forzada({"S19_FORZAR_FALLO": valor})


def test_sin_la_variable_no_hay_falla_y_un_valor_desconocido_se_rechaza():
    assert worker.falla_forzada({"S19_PERFIL": "lab"}) is None
    assert worker.falla_forzada({}) is None
    with pytest.raises(RuntimeError):
        worker.falla_forzada({"S19_PERFIL": "lab", "S19_FORZAR_FALLO": "borrar"})


# The destination's Lambda entry point, with the table replaced (no AWS)

class TablaDynamo:
    """Stands in for boto3's Table: applies the condition like DynamoDB and raises its ClientError."""

    def __init__(self, estado):
        self.estado, self.llamadas = estado, []

    def update_item(self, **kw):
        from botocore.exceptions import ClientError
        self.llamadas.append(kw)
        if self.estado == "falla":
            raise ClientError({"Error": {"Code": "AccessDeniedException"}}, "UpdateItem")
        if self.estado != kw["ExpressionAttributeValues"][":c"]:
            raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "UpdateItem")
        self.estado = kw["ExpressionAttributeValues"][":e"]


@pytest.fixture
def tabla_dynamo(monkeypatch):
    import boto3
    tablas = {}

    def recurso(nombre):
        assert nombre == "dynamodb"
        return type("R", (), {"Table": lambda self, n: tablas.setdefault(n, TablaDynamo("en_curso"))})()
    monkeypatch.setattr(boto3, "resource", recurso)
    monkeypatch.setenv("TABLA_CONSULTAS", "semana19-consultas")
    return tablas


def test_el_handler_del_destino_actualiza_con_condicion_y_solo_el_estado_y_el_motivo(tabla_dynamo):
    assert fallo.handler_lambda(registro(), None)["marcada"] is True
    (llamada,) = tabla_dynamo["semana19-consultas"].llamadas
    assert llamada == {"Key": {"id": ID}, "UpdateExpression": "SET estado = :e, motivo = :m",
                       "ConditionExpression": "estado = :c",
                       "ExpressionAttributeValues": {":e": "error", ":m": "timeout", ":c": "en_curso"}}
    assert fallo.handler_lambda(registro(), None)["marcada"] is False


def test_otro_error_de_dynamo_no_se_traga(tabla_dynamo):
    from botocore.exceptions import ClientError
    tabla_dynamo["semana19-consultas"] = TablaDynamo("falla")
    with pytest.raises(ClientError):
        fallo.handler_lambda(registro(), None)


# The worker's edges and its Lambda entry point, with every AWS client replaced

def test_un_plazo_positivo_aunque_corto_si_corre_el_agente():
    llamadas = []
    worker.procesar({"id": ID, "claims": {}, "pregunta": "hola"},
                    correr=lambda ev: llamadas.append(ev) or {"estado": "respondida"},
                    actualizar=lambda i, c: None, plazo_s=0.5)
    assert len(llamadas) == 1


def test_el_log_del_crash_lleva_la_posicion_donde_fallo(caplog):
    def funcion_que_revienta(ev):
        raise RuntimeError("x")
    with caplog.at_level(logging.ERROR):
        worker.procesar({"id": ID, "claims": {}, "pregunta": "hola"}, correr=funcion_que_revienta,
                        actualizar=lambda i, c: None, plazo_s=50)
    assert "funcion_que_revienta" in caplog.text


class Contexto:
    def __init__(self, restante_ms):
        self.restante_ms = restante_ms

    def get_remaining_time_in_millis(self):
        return self.restante_ms


def test_la_falla_forzada_crash_termina_el_proceso(monkeypatch):
    salidas = []
    monkeypatch.setattr(worker.os, "_exit", lambda codigo: salidas.append(codigo))
    worker._fallar("crash", Contexto(120_000))
    assert salidas == [1]


def test_la_falla_forzada_timeout_duerme_mas_alla_del_tiempo_que_queda(monkeypatch):
    dormido = []
    monkeypatch.setattr(worker.time, "sleep", dormido.append)
    worker._fallar("timeout", Contexto(119_000))
    assert dormido == [124.0]


@pytest.fixture
def lambda_del_trabajador(monkeypatch):
    """worker.handler_lambda with the table and the agent replaced: what it passes and what it stores."""
    import boto3

    from agente import handler as agente_handler
    vistos, guardados = [], []
    tabla = type("T", (), {"update_item": lambda self, **kw: guardados.append(kw)})()
    monkeypatch.setattr(boto3, "resource", lambda nombre: type("R", (), {"Table": lambda self, n: tabla})())
    monkeypatch.setattr(agente_handler, "handler", lambda ev, ctx: vistos.append(ev) or {"estado": "respondida",
                                                                                          "respuesta": "ok"})
    for k, v in {"TABLA_CONSULTAS": "t", "PLAZO_BUCLE_S": "98", "MARGEN_PLAZO_S": "22"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("S19_FORZAR_FALLO", raising=False)
    return vistos, guardados


@pytest.mark.parametrize("restante_ms, plazo", [(120_000, 98.0), (60_000, 38.0)])
def test_el_handler_del_trabajador_da_al_agente_el_plazo_de_lo_que_queda(lambda_del_trabajador, restante_ms, plazo):
    vistos, guardados = lambda_del_trabajador
    r = worker.handler_lambda({"id": ID, "claims": {}, "pregunta": "hola", "token": "t"}, Contexto(restante_ms))
    assert r == {"id": ID, "estado": "respondida"} and vistos[0]["max_segundos"] == plazo
    (g,) = guardados
    assert g["Key"] == {"id": ID} and g["ExpressionAttributeValues"][":m"] == ""


def test_fuera_de_lab_la_falla_forzada_detiene_el_handler_antes_del_agente(lambda_del_trabajador, monkeypatch):
    vistos, guardados = lambda_del_trabajador
    monkeypatch.setenv("S19_FORZAR_FALLO", "timeout")
    monkeypatch.setenv("S19_PERFIL", "prod")
    with pytest.raises(RuntimeError):
        worker.handler_lambda({"id": ID, "claims": {}, "pregunta": "hola"}, Contexto(120_000))
    assert vistos == [] and guardados == []


def test_en_lab_la_falla_forzada_no_llama_al_agente(lambda_del_trabajador, monkeypatch):
    vistos, guardados = lambda_del_trabajador

    def salir(codigo):                   # like the real one: it does not return
        raise SystemExit(codigo)
    monkeypatch.setattr(worker.os, "_exit", salir)
    monkeypatch.setenv("S19_FORZAR_FALLO", "crash")
    monkeypatch.setenv("S19_PERFIL", "lab")
    with pytest.raises(SystemExit) as fin:
        worker.handler_lambda({"id": ID, "claims": {}, "pregunta": "hola"}, Contexto(120_000))
    assert fin.value.code == 1 and vistos == [] and guardados == []
