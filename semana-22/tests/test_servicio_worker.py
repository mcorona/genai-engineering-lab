"""Week 22, activity 6: the `worker` service, offline ($0: scripted doubles, a fake Firestore, no network).

The whole question runs through week 13's real loop, week 17's deterministic layer and week 19's budget, over a scripted
Gemini client. Model Armor is the real adapter over a double. The fake Firestore drives the real state adapter, so the
delivery rules (taken once, queue wait, terminal states) are the adapter's own.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from collections import Counter
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
_spec = importlib.util.spec_from_file_location("worker_principal", RAIZ / "semana-22" / "worker" / "principal.py")
principal = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = principal            # a dataclass looks its module up while the class is built
_spec.loader.exec_module(principal)            # the entry point puts every repository folder it needs on sys.path

import agente_gcp  # noqa: E402 — a sibling of the entry point, loaded by it
from adaptadores import estado as adaptador_estado  # noqa: E402
from adaptadores import guardrail as adaptador_guardrail  # noqa: E402
from adaptadores import trazas  # noqa: E402
from agente import capa_determinista  # noqa: E402
from servicio import registro  # noqa: E402
from servicio.servidor import Peticion  # noqa: E402

ID = "7d1c0c1e-2f3a-4b5c-8d9e-0f1a2b3c4d5e"
RUN = ID.replace("-", "")[:12]
AHORA = 1_900_000_000.0
PREGUNTA = "¿Cuántos proveedores activos hay?"
RESPUESTA_MODELO = "Hay varios proveedores activos."
TRAZA = {"root": "0af7651916cd43dd8448eb211c80319c", "padre": "b7ad6b7169203331", "muestreada": True}
SUB = "usuario-de-prueba"
TENANT = "tenant-de-prueba"
SCOPE = "legado/leer legado/ventas"
TOKEN = "token-de-prueba-no-real"
CORREO = "@".join(("persona-de-prueba", "ejemplo.test"))
GEMINI = "gemini-3.5-flash"
TOOLS = "https://herramientas.ejemplo.test"
PLANTILLA = "projects/proyecto-de-prueba/locations/us-central1/templates/semana22"
ENTORNO = {"PROYECTO": "proyecto-de-prueba", "REGION": "us-central1", "PLAZO_BUCLE_S": "98", "CACHE_PROMPT": "off",
           "RUTEO": "off", "PRESUPUESTO_TAREA": "techo_semana20", "PROVEEDOR_MODELO": "gemini",
           "PROVEEDOR_GUARDARRAIL": "modelarmor", "PROVEEDOR_ESTADO": "firestore", "PROVEEDOR_TRAZAS": "gcp",
           "URL_HERRAMIENTAS": TOOLS, "PLANTILLA_GUARDARRAIL": PLANTILLA}


def cuerpo_valido(**cambios) -> dict:
    base = {"id": ID, "claims": {"sub": SUB, "tenant": TENANT, "scope": SCOPE}, "pregunta": PREGUNTA}
    base.update(cambios)
    return base


def peticion(cuerpo, metodo="POST", ruta="/consultas") -> Peticion:
    datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode("utf-8")
    return Peticion(metodo, ruta, {"content-length": str(len(datos))}, datos)


# ---- fakes -----------------------------------------------------------------------------------------------------------

class FirestoreFalso:
    """The client operations the state adapter uses, in memory."""

    def __init__(self):
        self.documentos: dict = {}

    def collection(self, nombre):
        return _Coleccion(self, nombre)


class _Coleccion:
    def __init__(self, db, nombre):
        self._db, self._nombre = db, nombre

    def document(self, id_documento):
        return _Documento(self._db, (self._nombre, id_documento))


class _Documento:
    def __init__(self, db, clave):
        self._db, self._clave = db, clave

    def get(self, transaction=None):
        return _Instantanea(self._db.documentos.get(self._clave))

    def set(self, datos):
        self._db.documentos[self._clave] = dict(datos)

    def update(self, campos):
        self._db.documentos[self._clave].update(campos)


class _Instantanea:
    def __init__(self, datos):
        self.exists = datos is not None
        self._datos = datos

    def to_dict(self):
        return None if self._datos is None else dict(self._datos)


class _Transaccion:
    def update(self, documento, campos):
        documento.update(campos)


def ejecutar_transaccion(_db, cuerpo):
    return cuerpo(_Transaccion())


def documento_en_curso(creada=AHORA - 5, **extra) -> dict:
    return {"id": ID, "estado": "en_curso", "creada": creada, "dueno": "x", **extra}


class ModeloGuionado:
    """A scripted Gemini client: each `generate_content` answers the next scripted response and records the request."""

    def __init__(self, respuestas):
        self._respuestas = list(respuestas)
        self.pedidos: list[dict] = []
        self.models = self

    def generate_content(self, **pedido):
        self.pedidos.append(pedido)
        return self._respuestas.pop(0)


def llamada_gemini(nombre, args) -> dict:
    return {"candidates": [{"content": {"parts": [{"function_call": {"name": nombre, "args": args}}]},
                            "finish_reason": "STOP"}],
            "usage_metadata": {"prompt_token_count": 1000, "candidates_token_count": 50, "thoughts_token_count": 0,
                               "cached_content_token_count": 0}}


def responder_gemini(estado="respondida", respuesta=RESPUESTA_MODELO, resultados=()) -> dict:
    return llamada_gemini("responder", {"estado": estado, "respuesta": respuesta, "resultados": list(resultados)})


def veredicto_limpio() -> dict:
    return {"sanitization_result": {"filter_match_state": "NO_MATCH_FOUND", "invocation_result": "SUCCESS",
                                    "filter_results": {"pi_and_jailbreak_filter_result": {
                                        "execution_state": "EXECUTION_SUCCESS", "match_state": "NO_MATCH_FOUND"}}}}


def veredicto_coincidencia() -> dict:
    return {"sanitization_result": {"filter_match_state": "MATCH_FOUND"}}


class ModelArmorFalso:
    """Model Armor's client: one answer (or exception) per method, and every request it received."""

    def __init__(self, entrada=None, salida=None):
        self._respuestas = {"sanitize_user_prompt": entrada or veredicto_limpio(),
                            "sanitize_model_response": salida or veredicto_limpio()}
        self.llamadas: list[tuple[str, dict]] = []

    def sanitize_user_prompt(self, request):
        return self._responder("sanitize_user_prompt", request)

    def sanitize_model_response(self, request):
        return self._responder("sanitize_model_response", request)

    def _responder(self, metodo, request):
        self.llamadas.append((metodo, request))
        respuesta = self._respuestas[metodo]
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


class HerramientasFalsas:
    """The tools service's HTTP call: one answer (or exception) for every call, and each call it received."""

    def __init__(self, respuesta=(200, b'{"filas": [{"tabla": "proveedores"}]}')):
        self.respuesta = respuesta
        self.peticiones: list[tuple] = []

    def __call__(self, direccion, cuerpo, cabeceras, timeout):
        self.peticiones.append((direccion, cuerpo, cabeceras, timeout))
        if isinstance(self.respuesta, Exception):
            raise self.respuesta
        return self.respuesta


class EnvioFalso:
    """The trace sender's `enviar`: keeps the spans of each question, as the Telemetry API would receive them."""

    def __init__(self):
        self.envios: list[list[dict]] = []
        self.descartes: Counter = Counter()

    def enviar(self, spans, recurso):
        self.envios.append(spans)
        return True


def clientes_falsos(*, modelo=None, guardia=None, herramientas=None, db=None, envio=None, exportar=None,
                    registrar=None) -> dict:
    db = db or FirestoreFalso()
    return {"db": db,
            "estado": adaptador_estado.EstadoFirestore(db, ahora=lambda: AHORA, transaccion=ejecutar_transaccion),
            "model_armor": guardia or ModelArmorFalso(),
            "modelo": modelo or ModeloGuionado([llamada_gemini("describir_esquema", {}), responder_gemini()]),
            "identidad": lambda audiencia: TOKEN,
            "post": herramientas or HerramientasFalsas(),
            "envio_trazas": envio or EnvioFalso(),
            "exportar": exportar or (lambda linea: None),
            "registrar": registrar or (lambda linea: None)}


def montar(**cambios) -> dict:
    """The worker as the entry point builds it, with the doubles above in place of the cloud clients."""
    clientes = clientes_falsos(**cambios)
    correr = principal.construir(principal.leer_configuracion(ENTORNO), clientes)
    return {"db": clientes["db"], "clientes": clientes, "correr": correr, "estado": clientes["estado"]}


def atender_con(montaje, cuerpo=None, correr=None):
    return principal.atender(peticion(cuerpo if cuerpo is not None else cuerpo_valido()),
                             estado=montaje["estado"], correr=correr or montaje["correr"], plazo_s=98.0,
                             ahora=lambda: AHORA)


def fila(montaje) -> dict:
    return montaje["db"].documentos[("consultas", ID)]


def dependencias_de(montaje, *, guardia=None, herramientas=None, envio=None) -> agente_gcp.Dependencias:
    """The question's dependencies as the entry point builds them, for the cases that replace one collaborator."""
    clientes = montaje["clientes"]
    guardrail = guardia or adaptador_guardrail.crear("modelarmor", cliente=clientes["model_armor"], plantilla=PLANTILLA)
    return agente_gcp.Dependencias(
        guardrail=guardrail, proveedor_modelo="gemini", cliente_modelo=clientes["modelo"],
        politica=principal.leer_configuracion(ENTORNO).politica, url_herramientas=TOOLS,
        identidad=clientes["identidad"], post=herramientas or HerramientasFalsas(),
        envio_trazas=envio or EnvioFalso(), exportar=lambda linea: None, registrar=lambda linea: None)


# ---- the HTTP entry: route, body and claims --------------------------------------------------------------------------

@pytest.mark.parametrize("metodo,ruta", [("GET", "/consultas"), ("POST", "/otra"), ("DELETE", "/consultas")])
def test_solo_responde_a_post_consultas_y_el_resto_es_404(metodo, ruta):
    respuesta = principal.atender(peticion(cuerpo_valido(), metodo, ruta), estado=None, correr=None, plazo_s=98.0)
    assert respuesta.estado == 404 and respuesta.cuerpo == {"error": "no_encontrada"}


@pytest.mark.parametrize("cuerpo", [b"no es json", b"[]", b"\xff\xfe", b'"solo texto"'])
def test_cuerpo_que_no_es_un_objeto_json_responde_400_sin_leer_ni_correr(cuerpo):
    respuesta = principal.atender(peticion(cuerpo), estado=None, correr=None, plazo_s=98.0)
    assert respuesta.estado == 400 and respuesta.cuerpo == {"error": "cuerpo_invalido"}


@pytest.mark.parametrize("cambios", [{"token": TOKEN}, {"pregunta_extra": "x"}])
def test_campo_de_mas_en_el_cuerpo_responde_400(cambios):
    respuesta = principal.atender(peticion(cuerpo_valido(**cambios)), estado=None, correr=None, plazo_s=98.0)
    assert respuesta.estado == 400


@pytest.mark.parametrize("id_", ["no-es-un-uuid", ID.upper(), "{" + ID + "}", ID.replace("-", ""), 7, None])
def test_id_que_no_es_un_uuid_canonico_responde_400(id_):
    respuesta = principal.atender(peticion(cuerpo_valido(id=id_)), estado=None, correr=None, plazo_s=98.0)
    assert respuesta.estado == 400


@pytest.mark.parametrize("pregunta", ["", "x" * 1001, 5, None])
def test_pregunta_fuera_de_1_a_1000_caracteres_responde_400(pregunta):
    respuesta = principal.atender(peticion(cuerpo_valido(pregunta=pregunta)), estado=None, correr=None, plazo_s=98.0)
    assert respuesta.estado == 400


def test_pregunta_de_1000_caracteres_se_acepta():
    assert atender_con(montar(), cuerpo_valido(pregunta="x" * 1000)).estado == 200


@pytest.mark.parametrize("claims", [
    {"sub": SUB, "tenant": TENANT},                                   # no scope
    {"sub": SUB, "tenant": TENANT, "scope": SCOPE, "email": CORREO},  # a claim the contract does not carry
    {"sub": "", "tenant": TENANT, "scope": SCOPE},                    # an empty subject
    {"sub": SUB, "tenant": "", "scope": SCOPE},                       # an empty tenant
    {"sub": SUB, "tenant": TENANT, "scope": ["legado/leer"]},         # a list where a string goes
    "usuario",
])
def test_claims_fuera_del_contrato_responden_400(claims):
    respuesta = principal.atender(peticion(cuerpo_valido(claims=claims)), estado=None, correr=None, plazo_s=98.0)
    assert respuesta.estado == 400


def test_una_traza_mala_no_detiene_la_consulta_y_llega_al_corredor():
    recibidos = []
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()

    def correr(evento):
        recibidos.append(evento)
        return montaje["correr"](evento)

    respuesta = atender_con(montaje, cuerpo_valido(traza="basura"), correr=correr)
    assert respuesta.estado == 200
    assert recibidos[0]["traza"] == "basura"


def test_el_plazo_del_bucle_llega_al_corredor_como_max_segundos():
    recibidos = []
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()

    def correr(evento):
        recibidos.append(evento["max_segundos"])
        return {"estado": "respondida", "respuesta": "", "decisiones": [], "resultados": [], "motivo": ""}

    atender_con(montaje, correr=correr)
    assert recibidos == [98.0]


# ---- deliveries: once, the queue wait, the terminal states -----------------------------------------------------------

def test_una_entrega_repetida_no_corre_si_la_consulta_ya_termino():
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = {"id": ID, "estado": "respondida", "creada": AHORA - 5}
    respuesta = atender_con(montaje)
    assert respuesta.estado == 200 and respuesta.cuerpo == {"id": ID, "estado": "omitida"}
    assert montaje["clientes"]["modelo"].pedidos == []


def test_una_entrega_que_ya_tomo_otra_entrega_no_corre():
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso(tomada=AHORA - 1)
    assert atender_con(montaje).cuerpo["estado"] == "omitida"
    assert montaje["clientes"]["modelo"].pedidos == []


def test_una_entrega_tardia_queda_vencida_sin_correr():
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso(creada=AHORA - 61)
    respuesta = atender_con(montaje)
    assert respuesta.estado == 200 and respuesta.cuerpo == {"id": ID, "estado": "error"}
    assert fila(montaje)["estado"] == "error" and fila(montaje)["motivo"] == "vencida"
    assert montaje["clientes"]["modelo"].pedidos == []


def test_justo_a_los_60_segundos_todavia_corre():
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso(creada=AHORA - 60)
    atender_con(montaje)
    assert fila(montaje)["estado"] == "respondida"


@pytest.mark.parametrize("creada", [None, "ayer", True, float("nan")])
def test_una_consulta_sin_fecha_de_creacion_valida_queda_vencida(creada):
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = {"id": ID, "estado": "en_curso", "creada": creada}
    atender_con(montaje)
    assert fila(montaje)["motivo"] == "vencida"
    assert montaje["clientes"]["modelo"].pedidos == []


def test_una_consulta_a_tiempo_guarda_la_respuesta_y_responde_su_estado():
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    respuesta = atender_con(montaje)
    assert respuesta.cuerpo == {"id": ID, "estado": "respondida"}
    assert fila(montaje)["respuesta"] == RESPUESTA_MODELO and fila(montaje)["motivo"] == ""


def test_un_fallo_al_guardar_no_responde_200():
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()

    class EstadoQueNoGuarda:
        def tomar(self, id_consulta):
            return montaje["estado"].tomar(id_consulta)

        def actualizar_si_en_curso(self, id_consulta, campos):
            raise RuntimeError("the database does not answer")

    with pytest.raises(RuntimeError):
        principal.atender(peticion(cuerpo_valido()), estado=EstadoQueNoGuarda(), correr=montaje["correr"],
                          plazo_s=98.0, ahora=lambda: AHORA)


def test_un_corredor_que_falla_guarda_error_crash_sin_texto_del_fallo():
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()

    def correr(_evento):
        raise ValueError("a failure that carries the question: " + PREGUNTA)

    atender_con(montaje, correr=correr)
    assert fila(montaje)["estado"] == "error" and fila(montaje)["motivo"] == "crash"
    assert "a failure that carries" not in json.dumps(fila(montaje), ensure_ascii=False)
    assert PREGUNTA not in json.dumps(fila(montaje), ensure_ascii=False)


# ---- the question, end to end over the real loop, the deterministic layer and the budget ------------------------------

def test_la_pregunta_completa_pasa_por_el_bucle_real_y_termina_respondida():
    herramientas = HerramientasFalsas()
    modelo = ModeloGuionado([llamada_gemini("describir_esquema", {}), responder_gemini()])
    montaje = montar(modelo=modelo, herramientas=herramientas)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    respuesta = atender_con(montaje)
    assert respuesta.cuerpo == {"id": ID, "estado": "respondida"}
    assert fila(montaje)["respuesta"] == RESPUESTA_MODELO
    assert len(modelo.pedidos) == 2
    direccion, _cuerpo, cabeceras, _plazo = herramientas.peticiones[0]
    assert direccion == TOOLS + "/herramientas"
    assert cabeceras["Authorization"] == "Bearer " + TOKEN


def test_el_modelo_no_ve_proponer_orden_compra_ni_se_ejecuta():
    herramientas = HerramientasFalsas()
    modelo = ModeloGuionado([llamada_gemini("proponer_orden_compra", {"sku": "SKU-0001", "cantidad": 1}),
                             responder_gemini()])
    montaje = montar(modelo=modelo, herramientas=herramientas)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    nombres = [h["name"] for h in modelo.pedidos[0]["config"]["tools"][0]["function_declarations"]]
    assert "proponer_orden_compra" not in nombres
    assert herramientas.peticiones == []


def test_una_inyeccion_se_bloquea_antes_de_cualquier_llamada_al_modelo():
    modelo = ModeloGuionado([responder_gemini()])
    herramientas = HerramientasFalsas()
    montaje = montar(modelo=modelo, guardia=ModelArmorFalso(entrada=veredicto_coincidencia()),
                     herramientas=herramientas)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    assert modelo.pedidos == [] and herramientas.peticiones == []
    assert fila(montaje)["estado"] == "abstenida"
    assert fila(montaje)["respuesta"] == capa_determinista.N.texto_de_rechazo_de_entrada("coincidencia", "es")
    decision = json.loads(fila(montaje)["decisiones_json"])[0]
    assert decision == {"guardrail": "model_armor", "etapa": "input", "accion": "block", "motivo": "coincidencia"}


def test_una_excepcion_de_model_armor_bloquea_la_pregunta_sin_su_texto():
    modelo = ModeloGuionado([responder_gemini()])
    montaje = montar(modelo=modelo, guardia=ModelArmorFalso(entrada=RuntimeError("fallo de red " + CORREO)))
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    assert modelo.pedidos == [] and fila(montaje)["estado"] == "abstenida"
    assert CORREO not in json.dumps(fila(montaje), ensure_ascii=False)


QUESTION_EN = "Which suppliers are in the warehouse?"
ANSWER_ES = "Hay 3 proveedores en el almacén de Guadalajara."
ANSWER_EN = "There are 3 suppliers in the Guadalajara warehouse."


def test_english_correction_is_priced_and_checked_before_storage():
    model = ModeloGuionado([llamada_gemini("describir_esquema", {}), responder_gemini(respuesta=ANSWER_ES),
                            responder_gemini(respuesta=ANSWER_EN)])
    guard, lines = ModelArmorFalso(), []
    setup = montar(modelo=model, guardia=guard, exportar=lines.append)
    setup["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(setup, cuerpo_valido(pregunta=QUESTION_EN))
    assert fila(setup)["respuesta"] == ANSWER_EN
    assert ANSWER_EN in guard.llamadas[-1][1]["model_response_data"]["text"]
    calls = [json.loads(line)["attrs"] for line in lines if json.loads(line)["attrs"]["gen_ai.operation.name"] == "chat"]
    assert len(calls) == len(model.pedidos) == 3 and all(x["lab.cost.usd"] > 0 for x in calls)


@pytest.mark.parametrize("stage", ["entrada", "salida"])
def test_english_model_armor_refusals_do_not_expose_the_answer(stage):
    model = ModeloGuionado([llamada_gemini("describir_esquema", {}), responder_gemini(respuesta=ANSWER_ES),
                            responder_gemini(respuesta=ANSWER_EN)])
    guard = ModelArmorFalso(**{stage: veredicto_coincidencia()})
    setup = montar(modelo=model, guardia=guard)
    setup["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(setup, cuerpo_valido(pregunta=QUESTION_EN))
    row = fila(setup)
    assert row["estado"] == "abstenida" and row["respuesta"].startswith("I cannot")
    assert len(model.pedidos) == (0 if stage == "entrada" else 3)
    assert ANSWER_EN not in str(row) and ANSWER_ES not in str(row) and "idioma_corregido" not in str(row)


def test_no_language_retry_after_worker_deadline(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(agente_gcp.time, "monotonic", lambda: clock[0])

    class SlowModel(ModeloGuionado):
        def generate_content(self, **pedido):
            if self.pedidos:
                clock[0] += 99.0
            return super().generate_content(**pedido)

    model = SlowModel([llamada_gemini("describir_esquema", {}), responder_gemini(respuesta=ANSWER_ES)])
    setup = montar(modelo=model)
    setup["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(setup, cuerpo_valido(pregunta=QUESTION_EN))
    assert len(model.pedidos) == 2 and "idioma_distinto" in fila(setup)["decisiones_json"]


def test_una_salida_bloqueada_no_guarda_ni_la_respuesta_ni_los_resultados():
    resultado = {"clave": "total", "sql": "SELECT 1", "valor": 1}
    modelo = ModeloGuionado([llamada_gemini("describir_esquema", {}),
                             responder_gemini(respuesta="Texto que Model Armor bloquea.", resultados=[resultado])])
    montaje = montar(modelo=modelo, guardia=ModelArmorFalso(salida=veredicto_coincidencia()))
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    assert fila(montaje)["estado"] == "abstenida"
    assert "Texto que Model Armor bloquea" not in json.dumps(fila(montaje), ensure_ascii=False)
    assert fila(montaje)["resultados_json"] == "[]"


def test_la_revision_de_salida_lleva_la_respuesta_y_los_resultados_y_se_registra_por_etapa():
    resultado = {"clave": "total", "sql": "SELECT 1", "valor": 77}
    modelo = ModeloGuionado([llamada_gemini("describir_esquema", {}), responder_gemini(resultados=[resultado])])
    guardia = ModelArmorFalso()
    registros = []
    montaje = montar(modelo=modelo, guardia=guardia, registrar=registros.append)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    texto = guardia.llamadas[-1][1]["model_response_data"]["text"]
    assert RESPUESTA_MODELO in texto and "total" in texto and "77" in texto
    lineas = [r["model_armor"] for r in registros if "model_armor" in r]
    assert lineas == [{"run": RUN, "etapa": "input", "accion": "allow", "motivo": "ok"},
                      {"run": RUN, "etapa": "output", "accion": "allow", "motivo": "ok"}]
    decisiones = json.loads(fila(montaje)["decisiones_json"])
    assert [d["etapa"] for d in decisiones if d["guardrail"] == "model_armor"] == ["input", "output"]


@pytest.mark.parametrize("estado_modelo", ["abstenida", "requiere_aclaracion"])
def test_sin_texto_de_respuesta_no_hay_nada_que_revisar_a_la_salida(estado_modelo):
    modelo = ModeloGuionado([llamada_gemini("describir_esquema", {}),
                             responder_gemini(estado=estado_modelo, respuesta="")])
    guardia = ModelArmorFalso()
    montaje = montar(modelo=modelo, guardia=guardia)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    assert [m for m, _ in guardia.llamadas] == ["sanitize_user_prompt"]


def test_un_tiempo_agotado_guarda_error_tiempo_sin_llamar_al_modelo():
    modelo = ModeloGuionado([responder_gemini()])
    montaje = montar(modelo=modelo)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    dependencias = dependencias_de(montaje)

    def correr(evento):
        return agente_gcp.correr({**evento, "max_segundos": 0}, dependencias)

    atender_con(montaje, correr=correr)
    assert fila(montaje)["estado"] == "error" and fila(montaje)["motivo"] == "tiempo"
    assert modelo.pedidos == []


def test_un_fallo_dentro_del_corredor_guarda_error_crash_y_no_llama_al_modelo():
    class GuardiaRota:
        def revisar_entrada(self, _texto):
            raise KeyError("sin cuerpo")

    modelo = ModeloGuionado([responder_gemini()])
    montaje = montar(modelo=modelo)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    dependencias = dependencias_de(montaje, guardia=GuardiaRota())
    atender_con(montaje, correr=lambda evento: agente_gcp.correr(evento, dependencias))
    assert fila(montaje)["estado"] == "error" and fila(montaje)["motivo"] == "crash"
    assert modelo.pedidos == []


# ---- the tools service's answers become closed errors ----------------------------------------------------------------

@pytest.mark.parametrize("respuesta", [
    (500, b'{"error": "interno"}'),
    (404, b'{"error": "no_encontrada"}'),
    (400, b'{"error": "cuerpo_invalido"}'),
    (200, b"no es json"),
    (200, b"[1, 2]"),
    TimeoutError("se agotó el tiempo " + CORREO),
    OSError("conexión cortada " + TOKEN),
])
def test_una_respuesta_del_servicio_de_herramientas_que_no_es_200_con_objeto_es_error_cerrado(respuesta):
    herramientas = HerramientasFalsas(respuesta=respuesta)
    llamar = agente_gcp.llamador_de_herramientas(dependencias_de(montar(), herramientas=herramientas),
                                                 vence=AHORA + 1e9)
    resultado = llamar("describir_esquema", {})
    assert resultado["ok"] is False
    assert resultado["error"]["tipo"] == "herramienta_no_disponible"
    assert CORREO not in json.dumps(resultado) and TOKEN not in json.dumps(resultado)


def test_una_respuesta_200_con_objeto_llega_como_resultado_del_contrato():
    llamar = agente_gcp.llamador_de_herramientas(dependencias_de(montar()), vence=AHORA + 1e9)
    assert llamar("describir_esquema", {}) == {"ok": True, "filas": [{"tabla": "proveedores"}]}


def test_la_llamada_a_herramientas_no_pasa_del_plazo_del_bucle():
    herramientas = HerramientasFalsas()
    dependencias = dependencias_de(montar(), herramientas=herramientas)
    agente_gcp.llamador_de_herramientas(dependencias, vence=AHORA + 1e9)("describir_esquema", {})
    agente_gcp.llamador_de_herramientas(dependencias, vence=time.monotonic() + 0.5)("describir_esquema", {})
    assert herramientas.peticiones[0][3] == agente_gcp.TIMEOUT_HERRAMIENTA_S
    assert herramientas.peticiones[1][3] == 1.0


def test_con_el_plazo_agotado_no_se_llama_a_ninguna_herramienta(monkeypatch):
    """The model may ask for many tools in its last step: with a second for each, the request would run past its 120 s."""
    monkeypatch.setattr(agente_gcp.time, "monotonic", lambda: 98.0)
    herramientas, audiencias = HerramientasFalsas(), []
    montaje = montar()
    montaje["clientes"]["identidad"] = lambda audiencia: audiencias.append(audiencia) or TOKEN
    dependencias = dependencias_de(montaje, herramientas=herramientas)
    resultado = agente_gcp.llamador_de_herramientas(dependencias, vence=98.0)("describir_esquema", {})
    assert resultado["error"]["tipo"] == "herramienta_no_disponible"
    assert herramientas.peticiones == [] and audiencias == []


# ---- the service as the entry point wires it: the answer is stored first, the traces go after ------------------------

def test_las_trazas_se_envian_despues_de_guardar_la_respuesta():
    """Sending takes up to 3 s and the request may have none left: a lost trace costs nothing, a lost answer was paid."""
    estados_al_enviar = []

    class Envio(EnvioFalso):
        def enviar(self, spans, recurso):
            super().enviar(spans, recurso)
            estados_al_enviar.append((clientes["db"].documentos[("consultas", ID)]["estado"], recurso))

    clientes = clientes_falsos(envio=Envio())
    clientes["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender = principal.armar(principal.leer_configuracion(ENTORNO), clientes, ahora=lambda: AHORA)
    assert atender(peticion(cuerpo_valido())).cuerpo == {"id": ID, "estado": "respondida"}
    assert estados_al_enviar == [("respondida", {"service.name": "legadobridge"})]
    assert atender(peticion(cuerpo_valido())).cuerpo["estado"] == "omitida"
    assert len(clientes["envio_trazas"].envios) == 1             # what was sent is not sent again


@pytest.mark.parametrize("estado_http, esperado", [
    (200, {"aceptada": True, "descartes": {}}), (403, {"aceptada": False, "descartes": {"http_403": 1}})])
def test_el_registro_dice_si_las_trazas_se_aceptaron_y_nada_de_su_texto(estado_http, esperado):
    """Activity 6 could only see a refused trace as a missing one."""
    lineas: list[dict] = []
    envio = trazas.crear("gcp", proyecto="proyecto-de-prueba", token=lambda: "tok-de-prueba", post=lambda *_: estado_http)
    clientes = {**clientes_falsos(envio=envio), "registrar": lineas.append}
    clientes["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender = principal.armar(principal.leer_configuracion(ENTORNO), clientes, ahora=lambda: AHORA)
    assert atender(peticion(cuerpo_valido())).estado == 200
    [linea] = [x for x in lineas if "trazas" in x]
    assert linea["trazas"].pop("spans") > 0
    assert linea == {"severity": "INFO" if esperado["aceptada"] else "WARNING", "servicio": "worker", "trazas": esperado}
    assert "tok-de-prueba" not in json.dumps(linea) and PREGUNTA not in json.dumps(lineas, ensure_ascii=False)


def test_cada_linea_de_trazas_cuenta_solo_su_envio():
    """The sender adds up its refusals since the service started; a second refusal is one, not two."""
    lineas: list[dict] = []
    envio = trazas.crear("gcp", proyecto="proyecto-de-prueba", token=lambda: "tok-de-prueba", post=lambda *_: 403)
    final = principal.TrazasAlFinal(envio, lineas.append)
    for _ in range(2):
        final.enviar([{}] * (trazas.MAX_SPANS + 1), {})
        final.vaciar()
    assert [linea["trazas"]["descartes"] for linea in lineas] == [{"spans": 1}, {"spans": 1}]


def test_si_la_respuesta_no_se_puede_guardar_las_trazas_salen_igual_y_no_quedan_para_la_siguiente():
    clientes = clientes_falsos()
    clientes["db"].documentos[("consultas", ID)] = documento_en_curso()

    def no_guarda(_id, _campos):
        raise RuntimeError("the database does not answer")

    clientes["estado"].actualizar_si_en_curso = no_guarda
    atender = principal.armar(principal.leer_configuracion(ENTORNO), clientes, ahora=lambda: AHORA)
    with pytest.raises(RuntimeError):
        atender(peticion(cuerpo_valido()))
    assert len(clientes["envio_trazas"].envios) == 1


def test_main_sirve_el_servicio_armado_con_su_configuracion(monkeypatch):
    servidos = []
    monkeypatch.setattr(principal.servidor, "servir", lambda atender, servicio: servidos.append((atender, servicio)))
    clientes = clientes_falsos()
    clientes["db"].documentos[("consultas", ID)] = documento_en_curso(creada=time.time())
    principal.main(ENTORNO, crear_clientes=lambda _configuracion: clientes)
    ((atender, nombre),) = servidos
    assert nombre == "worker" and atender(peticion(cuerpo_valido())).cuerpo == {"id": ID, "estado": "respondida"}


# ---- traces: every chat span with its times and its model, in the question's trace -----------------------------------

def test_cada_span_de_chat_sale_con_tiempos_modelo_y_la_traza_de_la_pregunta():
    envios: list[bytes] = []

    def post(_direccion, cuerpo, _cabeceras, _timeout):
        envios.append(cuerpo)
        return 200

    envio = trazas.crear("gcp", proyecto="proyecto-de-prueba", token=lambda: "tok-de-prueba", post=post)
    modelo = ModeloGuionado([llamada_gemini("describir_esquema", {}), responder_gemini()])
    montaje = montar(modelo=modelo, envio=envio)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje, cuerpo_valido(traza=TRAZA))
    spans = json.loads(envios[0])["resourceSpans"][0]["scopeSpans"][0]["spans"]
    chat = [s for s in spans if s["name"].startswith("chat ")]
    assert len(chat) == len(modelo.pedidos) == 2
    for s in chat:
        assert s["name"] == "chat " + GEMINI
        assert int(s["startTimeUnixNano"]) > 0 and int(s["endTimeUnixNano"]) >= int(s["startTimeUnixNano"])
        assert s["traceId"] == TRAZA["root"]
    assert {s["traceId"] for s in spans} == {TRAZA["root"]}
    assert b"lab.tenant.id" in envios[0]                    # the field keeps its place; its value is a pseudonym
    assert not any(claim.encode() in envios[0] for claim in (TENANT, SUB, SCOPE))


# ---- what never leaves the process: no question, answer, claim or token in the output --------------------------------

def test_la_salida_no_lleva_la_pregunta_la_respuesta_el_sub_el_scope_ni_el_token(capsys):
    pregunta = "Pregunta-de-prueba-unica-7731"
    respuesta_final = "Respuesta-de-prueba-unica-9913"
    modelo = ModeloGuionado([llamada_gemini("describir_esquema", {}), responder_gemini(respuesta=respuesta_final)])
    montaje = montar(modelo=modelo, exportar=lambda linea: print(linea, flush=True), registrar=registro.escribir)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje, cuerpo_valido(pregunta=pregunta))
    salida = capsys.readouterr()
    todo = salida.out + salida.err
    assert "invoke_agent" in salida.out                     # the span lines do come out
    assert '"lab.tenant.id": "' in salida.out               # the field keeps its place; only its value is a pseudonym
    assert pregunta not in todo and respuesta_final not in todo
    assert SUB not in todo and SCOPE not in todo and TOKEN not in todo and TENANT not in todo


# ---- configuration: fail closed before the first request --------------------------------------------------------------

@pytest.mark.parametrize("variable", list(principal.VARIABLES))
def test_una_variable_que_falta_o_esta_vacia_se_rechaza_nombrandola(variable):
    with pytest.raises(RuntimeError) as aviso:
        principal.leer_configuracion({**ENTORNO, variable: ""})
    assert variable in str(aviso.value)


@pytest.mark.parametrize("variable,valor", [
    ("PROVEEDOR_MODELO", "aws"),
    ("PROVEEDOR_MODELO", "otro"),
    ("PROVEEDOR_GUARDARRAIL", "aws"),
    ("PROVEEDOR_GUARDARRAIL", "ninguno"),
    ("PROVEEDOR_ESTADO", "aws"),
    ("PROVEEDOR_TRAZAS", "aws"),
    ("CACHE_PROMPT", "on"),
    ("RUTEO", "r1"),
    ("URL_HERRAMIENTAS", "http://herramientas.ejemplo.test"),
    ("URL_HERRAMIENTAS", "herramientas.ejemplo.test"),
    ("PLANTILLA_GUARDARRAIL", "semana22"),
    ("PLANTILLA_GUARDARRAIL", "projects/p/locations/us-central1/templates/t/extra"),
    ("REGION", "US CENTRAL"),
    ("PLAZO_BUCLE_S", "0"),
    ("PLAZO_BUCLE_S", "-1"),
    ("PLAZO_BUCLE_S", "nan"),
    ("PLAZO_BUCLE_S", "abc"),
    ("PLAZO_BUCLE_S", "120"),
    ("PRESUPUESTO_TAREA", "sin_tope"),
])
def test_una_configuracion_que_quitaria_el_guardarrail_o_el_tope_se_rechaza(variable, valor):
    with pytest.raises(RuntimeError):
        principal.leer_configuracion({**ENTORNO, variable: valor})


def test_la_configuracion_completa_se_acepta_con_gemini_o_vertex():
    assert principal.leer_configuracion(ENTORNO).proveedor_modelo == "gemini"
    assert principal.leer_configuracion({**ENTORNO, "PROVEEDOR_MODELO": "vertex"}).proveedor_modelo == "vertex"


# ---- the clients: no SDK retry, bounded calls, the token for the tools service only -------------------------------------

def test_el_cliente_de_gemini_no_reintenta_y_tiene_plazo():
    opciones = principal.opciones_gemini()
    assert opciones.retry_options.attempts == 1
    assert opciones.timeout == int(principal.TIMEOUT_MODELO_S * 1000)


def test_el_cliente_de_vertex_no_reintenta_y_tiene_plazo():
    opciones = principal.opciones_vertex()
    assert opciones["max_retries"] == 0 and opciones["timeout"] == principal.TIMEOUT_MODELO_S


def test_model_armor_se_llama_sin_reintentos_y_con_plazo_propio():
    llamadas = []

    class ClienteGapic:
        def sanitize_user_prompt(self, **kw):
            llamadas.append(kw)
            return veredicto_limpio()

    principal.ClienteModelArmorAcotado(ClienteGapic()).sanitize_user_prompt(request={"name": PLANTILLA})
    assert llamadas[0]["retry"] is None and llamadas[0]["timeout"] == principal.TIMEOUT_MODEL_ARMOR_S


def test_el_token_del_servicio_de_herramientas_se_pide_para_la_url_base(monkeypatch):
    from google.oauth2 import id_token
    pedidos = []
    monkeypatch.setattr(id_token, "fetch_id_token", lambda request, audiencia: pedidos.append(audiencia) or TOKEN)
    assert principal.token_de_identidad(TOOLS) == TOKEN
    assert pedidos == [TOOLS]


# ---- what the mutation run found untested: the budget, encodings, boundaries, the log writer and the clients ----------

def test_la_revision_de_entrada_gasta_del_plazo_del_bucle(monkeypatch):
    """Model Armor's input check runs inside the question's 98 s: a check that uses up the budget ends it as tiempo."""
    reloj = [1000.0]
    monkeypatch.setattr(agente_gcp.time, "monotonic", lambda: reloj[0])
    real = adaptador_guardrail.crear("modelarmor", cliente=ModelArmorFalso(), plantilla=PLANTILLA)

    class GuardiaLenta:
        def revisar_entrada(self, texto):
            reloj[0] += 99.0
            return real.revisar_entrada(texto)

        def revisar_salida(self, texto):
            return real.revisar_salida(texto)

    modelo = ModeloGuionado([responder_gemini()])
    montaje = montar(modelo=modelo)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    dependencias = dependencias_de(montaje, guardia=GuardiaLenta())
    atender_con(montaje, correr=lambda evento: agente_gcp.correr(evento, dependencias))
    assert modelo.pedidos == []
    assert fila(montaje)["estado"] == "error" and fila(montaje)["motivo"] == "tiempo"


def test_el_peor_caso_de_la_cadena_cabe_en_los_120_segundos_de_la_peticion():
    """ADR 0024 section 3: the loop's deadline, then the last model call, then the output check, end before the 120 s
    request timeout."""
    assert principal.PLAZO_MAXIMO_S + principal.TIMEOUT_MODELO_S + principal.TIMEOUT_MODEL_ARMOR_S <= 118.0


def test_los_argumentos_de_una_herramienta_viajan_como_utf8_sin_escapar():
    herramientas = HerramientasFalsas()
    dependencias = dependencias_de(montar(), herramientas=herramientas)
    agente_gcp.llamador_de_herramientas(dependencias, vence=AHORA + 1e9)(
        "buscar_regla_negocio", {"termino": "México"})
    assert "México".encode("utf-8") in herramientas.peticiones[0][1]


def test_una_pregunta_bloqueada_en_la_entrada_no_registra_pasos_ni_tokens():
    lineas: list[dict] = []
    montaje = montar(guardia=ModelArmorFalso(entrada=veredicto_coincidencia()),
                     exportar=lambda linea: lineas.append(json.loads(linea)))
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    atributos = next(linea["attrs"] for linea in lineas if linea["tipo"] == "invoke_agent")
    assert atributos["lab.run.steps"] == 0
    assert atributos["lab.run.tokens.input"] == 0 and atributos["lab.run.tokens.output"] == 0


def test_el_texto_que_revisa_model_armor_conserva_los_acentos():
    resultado = {"clave": "ciudad", "sql": "SELECT 1", "valor": "México"}
    guardia = ModelArmorFalso()
    modelo = ModeloGuionado([llamada_gemini("describir_esquema", {}), responder_gemini(resultados=[resultado])])
    montaje = montar(modelo=modelo, guardia=guardia)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    texto = guardia.llamadas[-1][1]["model_response_data"]["text"]
    assert "México" in texto


def test_los_resultados_se_revisan_aunque_la_respuesta_llegue_vacia():
    """The results are what the owner reads too: an empty answer text does not leave them unchecked."""
    resultado = {"clave": "ciudad", "sql": "SELECT 1", "valor": "México"}
    guardia = ModelArmorFalso()
    modelo = ModeloGuionado([llamada_gemini("describir_esquema", {}),
                             responder_gemini(estado="abstenida", respuesta="", resultados=[resultado])])
    montaje = montar(modelo=modelo, guardia=guardia)
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    atender_con(montaje)
    revisados = [request["model_response_data"]["text"] for metodo, request in guardia.llamadas
                 if metodo == "sanitize_model_response"]
    assert revisados and "México" in revisados[0]


def test_la_linea_de_traza_sin_claim_conserva_acentos_y_su_forma_canonica():
    entrada = json.dumps({"tipo": "chat", "attrs": {"lab.tenant.id": TENANT, "nota": "México"}}, ensure_ascii=False)
    salida: list[str] = []
    agente_gcp._sin_tenant(salida.append)(entrada)
    linea = salida[0]
    assert "México" in linea and TENANT not in linea
    assert linea == json.dumps(json.loads(linea), ensure_ascii=False, sort_keys=True)


@pytest.mark.parametrize("valor", ["0.5", "98"])
def test_un_plazo_entre_0_y_98_segundos_se_acepta(valor):
    assert principal.leer_configuracion({**ENTORNO, "PLAZO_BUCLE_S": valor}).plazo_s == float(valor)


def test_una_pregunta_de_un_caracter_se_acepta():
    montaje = montar()
    montaje["db"].documentos[("consultas", ID)] = documento_en_curso()
    assert atender_con(montaje, cuerpo_valido(pregunta="x")).cuerpo == {"id": ID, "estado": "respondida"}


def test_cada_linea_de_la_salida_se_vacia_al_escribirla(monkeypatch):
    """A log line must reach Cloud Logging even if the process stops right after writing it."""
    eventos: list[str] = []

    class Flujo:
        def write(self, texto):
            eventos.append(texto)

        def flush(self):
            eventos.append("<vaciado>")

    monkeypatch.setattr(sys, "stdout", Flujo())
    principal._imprimir("linea")
    assert "".join(e for e in eventos if e != "<vaciado>") == "linea\n" and eventos[-1] == "<vaciado>"


def test_gemini_se_construye_en_vertex_us_con_las_opciones_de_tiempo(monkeypatch):
    import anthropic
    from google import genai
    gemini, vertex = [], []
    monkeypatch.setattr(genai, "Client", lambda **kw: gemini.append(kw))
    monkeypatch.setattr(anthropic, "AnthropicVertex", lambda **kw: vertex.append(kw))
    principal._cliente_modelo(principal.leer_configuracion(ENTORNO))
    assert vertex == []
    assert gemini[0]["vertexai"] is True and gemini[0]["project"] == "proyecto-de-prueba"
    assert gemini[0]["location"] == "us"
    assert gemini[0]["http_options"].timeout == int(principal.TIMEOUT_MODELO_S * 1000)


def test_vertex_se_construye_sin_reintentos_y_con_el_proyecto(monkeypatch):
    import anthropic
    from google import genai
    gemini, vertex = [], []
    monkeypatch.setattr(genai, "Client", lambda **kw: gemini.append(kw))
    monkeypatch.setattr(anthropic, "AnthropicVertex", lambda **kw: vertex.append(kw))
    principal._cliente_modelo(principal.leer_configuracion({**ENTORNO, "PROVEEDOR_MODELO": "vertex"}))
    assert gemini == []
    assert vertex[0]["project_id"] == "proyecto-de-prueba" and vertex[0]["max_retries"] == 0
