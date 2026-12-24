"""Week 22, activity 6: the api service end to end, over doubles ($0, no network except a loopback test).

The Cognito keys are generated here and the JWKS is a double that counts its fetches. Firestore is a fake whose every read
and write is recorded, so a refused request can be shown to leave no trace: no read, no write, no rate-limit bucket and no
enqueue. The enqueue is captured where it leaves for Cloud Tasks.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import hmac
import json
import sys
import threading
import time
import http.client
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

RAIZ = Path(__file__).absolute().parents[2]
for _ruta in (RAIZ / "semana-19", RAIZ / "semana-22" / "api", RAIZ / "semana-22"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

import identidad  # noqa: E402
import principal  # noqa: E402
from adaptadores import estado  # noqa: E402
from servicio import servidor  # noqa: E402

REGION_COGNITO = "us-east-1"
POOL = "_".join((REGION_COGNITO, "PRUEBA0001"))
EMISOR = f"https://cognito-idp.{REGION_COGNITO}.amazonaws.com/{POOL}"
EMISOR_OTRO = "https://cognito-idp.us-west-2.amazonaws.com/" + "_".join(("us-west-2", "OTRAPRUEBA"))
CLIENTE = "clienteprueba0001"
CUENTA = "@".join(("tareas-prueba", "proyecto-prueba.iam.gserviceaccount.com"))
TOKEN_SERVICIO = "token-de-servicio-prueba"
KID = "kid-prueba-1"
ALCANCE = "legacybridge/consultas"
SUB = "sub-usuario-prueba"
TENANT = "legacybridge-lab"
PREGUNTA = "¿Cuál fue la venta total de la semana pasada?"
ENTORNO = {
    "PROYECTO": "proyecto-prueba", "REGION": "us-central1", "PROVEEDOR_ESTADO": "firestore",
    "VENCIMIENTO_EN_CURSO_S": "210", "COLA_TAREAS": "consultas-prueba",
    "URL_WORKER": "https://worker-prueba.run.app", "CUENTA_TAREAS": CUENTA, "EMISOR_JWT": EMISOR,
    "CLIENTE_JWT": CLIENTE,
}
MOTIVOS_DE_RECHAZO = {"sin_cabecera", "forma", "tamano", "alg", "kid", "firma", "vencido", "emisor", "audiencia",
                      "reclamacion_falta", "token_use", "cliente", "reclamacion", "invalido", "alcance"}
_SIN = object()


@pytest.fixture(scope="module")
def llaves():
    return {"firma": rsa.generate_private_key(public_exponent=65537, key_size=3072),
            "otra": rsa.generate_private_key(public_exponent=65537, key_size=3072)}


def jwk_de(clave_privada) -> dict:
    """The public half of a key, as the pool's JWKS publishes it."""
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(clave_privada.public_key()))
    return {**jwk, "kid": KID, "use": "sig", "alg": "RS256"}


def carga(**cambios) -> dict:
    base = {"iss": EMISOR, "client_id": CLIENTE, "token_use": "access", "sub": SUB, "tenant": TENANT,
            "scope": f"{ALCANCE} legado/leer", "exp": int(time.time()) + 300, "username": "usuario-prueba"}
    return {k: v for k, v in {**base, **cambios}.items() if v is not _SIN}


def firmar(clave, *, kid=KID, **cambios) -> str:
    return jwt.encode(carga(**cambios), clave, algorithm="RS256", headers={"kid": kid})


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def sin_firma(alg: str, cambios: dict) -> str:
    cabecera = _b64(json.dumps({"alg": alg, "typ": "JWT", "kid": KID}).encode())
    return f"{cabecera}.{_b64(json.dumps(carga(**cambios)).encode())}."


def hs256_con_clave_publica(llaves_, cambios: dict) -> str:
    """The classic confusion: the public key's PEM used as an HMAC secret."""
    pem = llaves_["firma"].public_key().public_bytes(serialization.Encoding.PEM,
                                                    serialization.PublicFormat.SubjectPublicKeyInfo)
    cabecera = _b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": KID}).encode())
    cuerpo = _b64(json.dumps(carga(**cambios)).encode())
    firma = hmac.new(pem, f"{cabecera}.{cuerpo}".encode("ascii"), hashlib.sha256).digest()
    return f"{cabecera}.{cuerpo}.{_b64(firma)}"


class ClienteJwks:
    """The JWKS endpoint as PyJWKClient exposes it: every fetch is recorded; `falla` makes it fail."""

    def __init__(self, claves: list[dict]):
        self.claves, self.llamadas, self.falla = claves, [], False

    def get_signing_keys(self, refresh: bool = False):
        self.llamadas.append(refresh)
        if self.falla:
            raise OSError("connection refused (double)")
        return [jwt.PyJWK(jwk) for jwk in self.claves]


class Firestore:
    """Documents by (collection, id), and every read and write in order."""

    def __init__(self):
        self.documentos, self.actividad = {}, []

    def collection(self, nombre):
        return _Coleccion(self, nombre)


class _Coleccion:
    def __init__(self, db, nombre):
        self.db, self.nombre = db, nombre

    def document(self, id_):
        return _Documento(self.db, (self.nombre, id_))


class _Instantanea:
    def __init__(self, datos):
        self.exists, self._datos = datos is not None, datos

    def to_dict(self):
        return None if self._datos is None else copy.deepcopy(self._datos)


class _Documento:
    def __init__(self, db, clave):
        self.db, self.clave = db, clave

    def get(self, transaction=None):
        self.db.actividad.append(("leer", self.clave))
        return _Instantanea(copy.deepcopy(self.db.documentos.get(self.clave)))

    def set(self, datos):
        self.db.actividad.append(("escribir", self.clave))
        self.db.documentos[self.clave] = copy.deepcopy(dict(datos))

    def update(self, campos):
        self.db.actividad.append(("escribir", self.clave))
        self.db.documentos[self.clave] = {**self.db.documentos.get(self.clave, {}), **copy.deepcopy(dict(campos))}


class _Transaccion:
    def __init__(self, db):
        self.db = db

    def set(self, documento, datos):
        documento.set(datos)

    def update(self, documento, campos):
        documento.update(campos)


def transaccion_doble(db, cuerpo):
    return cuerpo(_Transaccion(db))


class Captura:
    """The POST that carries the task to Cloud Tasks: records each call and answers with `estado`."""

    def __init__(self):
        self.llamadas, self.estado = [], 200

    def __call__(self, direccion, cuerpo, cabeceras, timeout):
        self.llamadas.append((direccion, cuerpo, cabeceras, timeout))
        return self.estado, b"{}"


class Sistema:
    def __init__(self, llaves_):
        self.db, self.reloj = Firestore(), [1_000_000.0]
        self.jwks = ClienteJwks([jwk_de(llaves_["firma"])])
        self.envios, self.log = Captura(), []
        self.fuente = identidad.FuenteClaves(self.jwks, ahora=self.ahora)
        self.cfg = principal.configuracion(ENTORNO)
        invocar = principal.invocador(self.cfg.destino, escribir=self.log.append, token=lambda: TOKEN_SERVICIO,
                                      post=self.envios)
        self.atender = principal.construir(
            self.cfg, almacen=estado.EstadoFirestore(self.db, ahora=self.ahora, transaccion=transaccion_doble),
            limites=estado.LimiteTasa(self.db, ahora=self.ahora, transaccion=transaccion_doble), fuente=self.fuente,
            invocar=invocar, escribir=self.log.append)

    def ahora(self) -> float:
        """The clock the tests move: the key set's life, the fetch interval and the rate-limit bucket read it."""
        return self.reloj[0]

    def pedir(self, metodo, ruta, *, cabeceras=None, cuerpo=b""):
        return self.atender(servidor.Peticion(metodo, ruta, cabeceras or {}, cuerpo))

    def crear(self, token, pregunta=PREGUNTA):
        cabeceras = {"x-forwarded-authorization": f"Bearer {token}"}
        return self.pedir("POST", "/consultas", cabeceras=cabeceras,
                          cuerpo=json.dumps({"pregunta": pregunta}).encode("utf-8"))

    def escrituras_de_consultas(self):
        return [clave for accion, clave in self.db.actividad if accion == "escribir" and clave[0] == "consultas"]

    def rechazos(self):
        return [linea["rechazo"] for linea in self.log if "rechazo" in linea]


@pytest.fixture
def sistema(llaves):
    return Sistema(llaves)


def afirmar_sin_efectos(s: Sistema) -> None:
    """A refused request leaves no read, no write, no rate-limit bucket and no enqueue."""
    assert s.db.actividad == []
    assert s.envios.llamadas == []


def texto_de(*datos) -> str:
    """Everything a test may find in a log or a document, as text (document keys are tuples, not JSON)."""
    return " ".join(str(dato) for dato in datos)


# Configuration

def test_la_configuracion_completa_se_acepta():
    cfg = principal.configuracion(ENTORNO)
    assert cfg.emisor == EMISOR and cfg.cliente == CLIENTE and cfg.vencimiento_s == 210.0
    assert cfg.destino.url_tareas.endswith("/queues/consultas-prueba/tasks")


@pytest.mark.parametrize("variable", sorted(ENTORNO))
def test_una_variable_ausente_o_vacia_detiene_el_arranque_y_solo_nombra_la_variable(variable):
    for valor in (None, ""):
        entorno = {**ENTORNO, variable: valor} if valor is not None else {k: v for k, v in ENTORNO.items()
                                                                          if k != variable}
        with pytest.raises(RuntimeError) as caso:
            principal.configuracion(entorno)
        assert str(caso.value) == f"missing environment variable: {variable}"


@pytest.mark.parametrize("proveedor", ["aws", "postgres", "FIRESTORE"])
def test_un_proveedor_de_estado_distinto_de_firestore_se_rechaza(proveedor):
    with pytest.raises(RuntimeError):
        principal.configuracion({**ENTORNO, "PROVEEDOR_ESTADO": proveedor})


@pytest.mark.parametrize("emisor", [
    EMISOR + "/",
    EMISOR.replace("https://", "http://"),
    f"https://cognito-idp.{REGION_COGNITO}.amazonaws.com/",
    f"https://cognito-idp.{REGION_COGNITO}.example.com/{POOL}",
    EMISOR + "/extra",
    EMISOR + "?x=1",
])
def test_un_emisor_fuera_de_la_forma_de_cognito_se_rechaza(emisor):
    with pytest.raises(RuntimeError):
        principal.configuracion({**ENTORNO, "EMISOR_JWT": emisor})


@pytest.mark.parametrize("vencimiento", ["0", "-5", "abc", "2.5"])
def test_un_vencimiento_que_no_es_entero_positivo_se_rechaza(vencimiento):
    with pytest.raises(RuntimeError):
        principal.configuracion({**ENTORNO, "VENCIMIENTO_EN_CURSO_S": vencimiento})


def test_un_vencimiento_de_un_segundo_es_valido():
    assert principal.configuracion({**ENTORNO, "VENCIMIENTO_EN_CURSO_S": "1"}).vencimiento_s == 1.0


@pytest.mark.parametrize("url", ["http://worker-prueba.run.app", "https://worker-prueba.run.app/consultas",
                                 "https://worker-prueba.run.app/"])
def test_la_url_del_worker_con_ruta_o_sin_https_se_rechaza(url):
    with pytest.raises(ValueError):
        principal.configuracion({**ENTORNO, "URL_WORKER": url})


def test_el_arranque_con_configuracion_mala_no_crea_el_cliente_de_firestore():
    with pytest.raises(RuntimeError):
        principal.fabricar({k: v for k, v in ENTORNO.items() if k != "CLIENTE_JWT"})


# Routes

def test_crear_y_leer_con_un_token_valido(sistema, llaves):
    token = firmar(llaves["firma"])
    alta = sistema.crear(token)
    assert alta.estado == 202 and alta.cuerpo["estado"] == "en_curso"
    lectura = sistema.pedir("GET", f"/consultas/{alta.cuerpo['id']}",
                            cabeceras={"x-forwarded-authorization": f"Bearer {token}"})
    assert lectura.estado == 200 and lectura.cuerpo["estado"] == "en_curso"


@pytest.mark.parametrize(("metodo", "ruta"), [
    ("GET", "/consultas/"),
    ("GET", "/consultas/no-es-un-uuid"),
    ("GET", "/consultas/6F1C2A9E-0D4B-4C3A-8E7F-2B9D1A5C4E60"),
    ("GET", "/consultas/6f1c2a9e0d4b4c3a8e7f2b9d1a5c4e60"),
    ("GET", "/consultas/6f1c2a9e-0d4b-4c3a-8e7f-2b9d1a5c4e60/extra"),
    ("GET", "/otra"),
    ("GET", "/"),
    ("POST", "/consultas/"),
    ("POST", "/consultas/6f1c2a9e-0d4b-4c3a-8e7f-2b9d1a5c4e60"),
    ("PUT", "/consultas"),
    ("DELETE", "/consultas/6f1c2a9e-0d4b-4c3a-8e7f-2b9d1a5c4e60"),
])
def test_cualquier_otra_ruta_es_404_antes_de_mirar_el_token(sistema, llaves, metodo, ruta):
    respuesta = sistema.pedir(metodo, ruta, cabeceras={"x-forwarded-authorization": f"Bearer {firmar(llaves['firma'])}"})
    assert respuesta.estado == 404 and respuesta.cuerpo == {"error": "no_encontrada"}
    afirmar_sin_efectos(sistema)


def test_otro_usuario_ve_el_mismo_404_que_una_consulta_inexistente(sistema, llaves):
    alta = sistema.crear(firmar(llaves["firma"]))
    otro = firmar(llaves["firma"], sub="sub-otro-usuario-prueba")
    ajena = sistema.pedir("GET", f"/consultas/{alta.cuerpo['id']}",
                          cabeceras={"x-forwarded-authorization": f"Bearer {otro}"})
    ausente = sistema.pedir("GET", "/consultas/0a0a0a0a-0a0a-4a0a-8a0a-0a0a0a0a0a0a",
                            cabeceras={"x-forwarded-authorization": f"Bearer {otro}"})
    assert ajena.estado == ausente.estado == 404
    assert ajena.cuerpo == ausente.cuerpo == {"error": "no_encontrada"}


# Token: the refusals, each one 401 before any read, write, rate limit or enqueue

def cabeceras_invalidas(llaves_, nombre: str) -> dict:
    valida = firmar(llaves_["firma"])
    mapa = {
        "sin_cabecera": {},
        "dos_tokens": {"x-forwarded-authorization": f"Bearer {valida}, Bearer {valida}"},
        "otro_esquema": {"x-forwarded-authorization": f"Basic {valida}"},
        "solo_en_authorization": {"authorization": f"Bearer {valida}"},
        "vencido": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], exp=int(time.time()) - 1000)}"},
        "sin_exp": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], exp=_SIN)}"},
        "firmado_por_otra_clave_con_kid_conocido": {
            "x-forwarded-authorization": f"Bearer {firmar(llaves_['otra'])}"},
        "kid_desconocido": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], kid='kid-desconocido')}"},
        "otro_emisor": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], iss=EMISOR_OTRO)}"},
        "id_token": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], token_use='id', aud=CLIENTE)}"},
        "id_token_sin_aud": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], token_use='id')}"},
        "otro_cliente": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], client_id='otro-cliente')}"},
        "alg_none": {"x-forwarded-authorization": f"Bearer {sin_firma('none', {})}"},
        "hs256_con_clave_publica": {"x-forwarded-authorization": f"Bearer {hs256_con_clave_publica(llaves_, {})}"},
        "sub_ausente": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], sub=_SIN)}"},
        "sub_vacio": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], sub='')}"},
        "tenant_ausente": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], tenant=_SIN)}"},
        "tenant_vacio": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], tenant='   ')}"},
        "scope_ausente": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], scope=_SIN)}"},
        "scope_vacio": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], scope='')}"},
        "demasiado_grande": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], relleno='x' * 9000)}"},
        "cabecera_sobredimensionada": {"x-forwarded-authorization": "Bearer " + "a" * 8200},
        "forma_no_jwt": {"x-forwarded-authorization": "Bearer no-es-un-jwt"},
        "cabecera_no_json": {"x-forwarded-authorization": "Bearer aaaa.bbbb.cccc"},
        "sin_kid": {"x-forwarded-authorization": f"Bearer {jwt.encode(carga(), llaves_['firma'], algorithm='RS256')}"},
        "exp_no_numerico": {"x-forwarded-authorization": f"Bearer {firmar(llaves_['firma'], exp='manana')}"},
    }
    return mapa[nombre]


MOTIVO_ESPERADO = {
    "sin_cabecera": "sin_cabecera", "dos_tokens": "forma", "otro_esquema": "forma",
    "solo_en_authorization": "sin_cabecera", "vencido": "vencido", "sin_exp": "reclamacion_falta",
    "firmado_por_otra_clave_con_kid_conocido": "firma", "kid_desconocido": "kid", "otro_emisor": "emisor",
    "id_token": "audiencia", "id_token_sin_aud": "token_use", "otro_cliente": "cliente", "alg_none": "alg",
    "hs256_con_clave_publica": "alg", "sub_ausente": "reclamacion", "sub_vacio": "reclamacion",
    "tenant_ausente": "reclamacion", "tenant_vacio": "reclamacion", "scope_ausente": "reclamacion",
    "scope_vacio": "reclamacion", "demasiado_grande": "tamano", "cabecera_sobredimensionada": "tamano",
    "forma_no_jwt": "forma", "exp_no_numerico": "forma", "cabecera_no_json": "forma", "sin_kid": "kid",
}


@pytest.mark.parametrize("nombre", sorted(MOTIVO_ESPERADO))
def test_un_token_que_no_pasa_la_verificacion_es_401_sin_efectos_y_con_una_sola_linea(sistema, llaves, nombre):
    respuesta = sistema.pedir("POST", "/consultas", cabeceras=cabeceras_invalidas(llaves, nombre),
                              cuerpo=json.dumps({"pregunta": PREGUNTA}).encode("utf-8"))
    assert respuesta.estado == 401 and respuesta.cuerpo == {"error": "no_autorizado"}
    afirmar_sin_efectos(sistema)
    assert sistema.rechazos() == [MOTIVO_ESPERADO[nombre]]
    assert sistema.rechazos()[0] in MOTIVOS_DE_RECHAZO
    assert not sistema.escrituras_de_consultas()


def test_la_clave_de_un_token_valido_se_pide_una_sola_vez_al_jwks(sistema, llaves):
    assert sistema.crear(firmar(llaves["firma"])).estado == 202
    assert sistema.crear(firmar(llaves["firma"])).estado == 202
    assert sistema.jwks.llamadas == [True]   # one fetch of the key set, then the cache serves it


@pytest.mark.parametrize("scope", ["legado/leer", "legacybridge/consultas-otra", "legacybridge/consultaz",
                                   "legacybridge", "legacybridge/consultas-"])
def test_un_scope_que_no_es_el_de_la_ruta_es_403_sin_efectos(sistema, llaves, scope):
    token = firmar(llaves["firma"], scope=scope)
    respuesta = sistema.crear(token)
    assert respuesta.estado == 403 and respuesta.cuerpo == {"error": "prohibido"}
    afirmar_sin_efectos(sistema)
    assert sistema.rechazos() == ["alcance"]


def test_el_scope_se_compara_como_palabra_completa_no_como_subcadena(sistema, llaves):
    token = firmar(llaves["firma"], scope="legado/leer legacybridge/consultas")
    assert sistema.crear(token).estado == 202


# Rate limit: after the token and the scope, before any write

@pytest.mark.parametrize(("metodo", "ruta", "clave_del_limite"), [
    ("POST", "/consultas", "post_consultas"),
    ("GET", "/consultas/6f1c2a9e-0d4b-4c3a-8e7f-2b9d1a5c4e60", "get_consultas_id"),
])
def test_sin_fichas_la_ruta_responde_429_sin_escribir_la_consulta(sistema, llaves, metodo, ruta, clave_del_limite):
    sistema.db.documentos[("limites", clave_del_limite)] = {"tokens": 0.0, "marca": sistema.reloj[0]}
    cabeceras = {"x-forwarded-authorization": f"Bearer {firmar(llaves['firma'])}"}
    respuesta = sistema.pedir(metodo, ruta, cabeceras=cabeceras, cuerpo=json.dumps({"pregunta": PREGUNTA}).encode())
    assert respuesta.estado == 429 and respuesta.cuerpo == {"error": "limite_de_tasa"}
    assert sistema.escrituras_de_consultas() == []
    assert sistema.envios.llamadas == []


# The body: 400 from week 19's handler, with no write and no enqueue

@pytest.mark.parametrize(("cuerpo", "error"), [
    (b"", "cuerpo_invalido"),
    (b"no es json", "cuerpo_invalido"),
    (b"\xff\xfe", "cuerpo_invalido"),
    (b"[1, 2]", "pregunta_invalida"),
    (b'{"pregunta": 5}', "pregunta_invalida"),
    (b"{}", "pregunta_invalida"),
    (b'{"pregunta": "   "}', "pregunta_invalida"),
    (('{"pregunta": "' + "a" * 1001 + '"}').encode("utf-8"), "pregunta_invalida"),
])
def test_un_cuerpo_invalido_es_400_sin_escribir_ni_encolar(sistema, llaves, cuerpo, error):
    respuesta = sistema.pedir("POST", "/consultas", cabeceras={"x-forwarded-authorization": f"Bearer {firmar(llaves['firma'])}"},
                              cuerpo=cuerpo)
    assert respuesta.estado == 400 and respuesta.cuerpo == {"error": error}
    assert sistema.escrituras_de_consultas() == []
    assert sistema.envios.llamadas == []


def test_una_pregunta_de_mil_caracteres_se_acepta(sistema, llaves):
    assert sistema.crear(firmar(llaves["firma"]), pregunta="a" * 1000).estado == 202


# The enqueue: failure stores error/arranque and answers 503; the user's token never leaves

def test_si_el_encolado_falla_la_consulta_queda_en_error_arranque_y_responde_503(sistema, llaves):
    sistema.envios.estado = 500
    respuesta = sistema.crear(firmar(llaves["firma"]))
    assert respuesta.estado == 503 and respuesta.cuerpo == {"error": "no_disponible"}
    documento = sistema.db.documentos[sistema.escrituras_de_consultas()[-1]]
    assert documento["estado"] == "error" and documento["motivo"] == "arranque"
    arranques = [linea for linea in sistema.log if "arranque" in linea]
    assert arranques and arranques[0]["arranque"]["error"] == "ErrorCola" and arranques[0]["estado_cola"] == 500


def test_el_token_del_usuario_y_la_pregunta_no_aparecen_en_la_tarea_ni_en_el_documento_ni_en_el_log(sistema, llaves):
    token = firmar(llaves["firma"])
    alta = sistema.crear(token)
    assert alta.estado == 202
    ((direccion, envio, cabeceras, _),) = sistema.envios.llamadas
    assert token not in envio.decode("utf-8")
    tarea = json.loads(envio)["task"]
    cuerpo_de_la_tarea = json.loads(base64.b64decode(tarea["httpRequest"]["body"]))
    assert set(cuerpo_de_la_tarea) == {"id", "claims", "pregunta", "traza"}
    assert set(cuerpo_de_la_tarea["claims"]) == {"sub", "tenant", "scope"}
    assert cuerpo_de_la_tarea["pregunta"] == PREGUNTA and cuerpo_de_la_tarea["id"] == alta.cuerpo["id"]
    assert token not in texto_de(sistema.db.documentos, sistema.log, cuerpo_de_la_tarea)
    assert PREGUNTA not in texto_de(sistema.log)
    documento = sistema.db.documentos[("consultas", alta.cuerpo["id"])]
    assert documento["dueno"] == hashlib.sha256(SUB.encode("utf-8")).hexdigest()
    assert cabeceras["Authorization"] == f"Bearer {TOKEN_SERVICIO}"


def test_la_traza_de_un_traceparent_valido_conserva_su_raiz(sistema, llaves):
    raiz = "0af7651916cd43dd8448eb211c80319c"
    cabeceras = {"x-forwarded-authorization": f"Bearer {firmar(llaves['firma'])}",
                 "traceparent": f"00-{raiz}-b7ad6b7169203331-01"}
    sistema.pedir("POST", "/consultas", cabeceras=cabeceras, cuerpo=json.dumps({"pregunta": PREGUNTA}).encode())
    cuerpo = json.loads(base64.b64decode(json.loads(sistema.envios.llamadas[0][1])["task"]["httpRequest"]["body"]))
    assert cuerpo["traza"]["root"] == raiz and cuerpo["traza"]["muestreada"] is True


@pytest.mark.parametrize("traceparent", ["00-" + "0" * 32 + "-b7ad6b7169203331-01", "ff-bad", "00-XYZ-1-01", None])
def test_un_traceparent_mal_formado_abre_una_traza_nueva(sistema, llaves, traceparent):
    cabeceras = {"x-forwarded-authorization": f"Bearer {firmar(llaves['firma'])}"}
    if traceparent is not None:
        cabeceras["traceparent"] = traceparent
    sistema.pedir("POST", "/consultas", cabeceras=cabeceras, cuerpo=json.dumps({"pregunta": PREGUNTA}).encode())
    cuerpo = json.loads(base64.b64decode(json.loads(sistema.envios.llamadas[0][1])["task"]["httpRequest"]["body"]))
    assert len(cuerpo["traza"]["root"]) == 32 and cuerpo["traza"]["root"] != "0" * 32
    assert cuerpo["traza"]["root"] not in (traceparent or "")


# The JWKS: a failure is 503, never an accept; unknown key IDs cannot make the service fetch without a limit

def test_si_el_jwks_no_se_puede_pedir_la_respuesta_es_503_sin_efectos(sistema, llaves):
    sistema.jwks.falla = True
    respuesta = sistema.crear(firmar(llaves["firma"]))
    assert respuesta.estado == 503 and respuesta.cuerpo == {"error": "no_disponible"}
    afirmar_sin_efectos(sistema)
    assert [linea.get("jwks") for linea in sistema.log] == ["no_disponible"]


def test_con_el_jwks_caido_los_reintentos_quedan_acotados(sistema, llaves):
    sistema.jwks.falla = True
    for _ in range(20):
        sistema.reloj[0] += 0.01
        sistema.crear(firmar(llaves["firma"]))
    assert len(sistema.jwks.llamadas) == 1


def test_muchos_kid_desconocidos_no_hacen_muchas_peticiones_al_jwks(sistema, llaves):
    for indice in range(50):
        sistema.reloj[0] += 0.01
        respuesta = sistema.crear(firmar(llaves["firma"], kid=f"desconocido-{indice}"))
        assert respuesta.estado == 401
    assert len(sistema.jwks.llamadas) == 1
    sistema.reloj[0] += 61
    sistema.crear(firmar(llaves["firma"], kid="desconocido-final"))
    assert len(sistema.jwks.llamadas) == 2


def test_el_jwks_se_vuelve_a_pedir_al_cabo_de_su_vida_para_quitar_claves_retiradas(sistema, llaves):
    sistema.crear(firmar(llaves["firma"]))
    sistema.reloj[0] += identidad.VIDA_S - 1
    sistema.crear(firmar(llaves["firma"]))
    assert len(sistema.jwks.llamadas) == 1      # still fresh one second before its life ends
    sistema.reloj[0] += 1
    sistema.crear(firmar(llaves["firma"]))
    assert len(sistema.jwks.llamadas) == 2      # and fetched again exactly at its life


def test_una_clave_que_el_pool_retira_deja_de_servir(sistema, llaves):
    """The new key set replaces the old one: a retired key kept beside it would sign accepted tokens for good."""
    assert sistema.crear(firmar(llaves["firma"])).estado == 202
    sistema.jwks.claves = [{**jwk_de(llaves["otra"]), "kid": "clave-nueva"}]
    sistema.reloj[0] += identidad.VIDA_S
    assert sistema.crear(firmar(llaves["otra"], kid="clave-nueva")).estado == 202
    assert sistema.crear(firmar(llaves["firma"])).estado == 401 and sistema.rechazos() == ["kid"]


def test_el_jwks_se_vuelve_a_pedir_a_los_sesenta_segundos_exactos_y_no_antes(sistema, llaves):
    sistema.crear(firmar(llaves["firma"], kid="desconocido-1"))
    sistema.reloj[0] += identidad.INTERVALO_S - 0.5
    sistema.crear(firmar(llaves["firma"], kid="desconocido-2"))
    assert len(sistema.jwks.llamadas) == 1
    sistema.reloj[0] += 0.5
    sistema.crear(firmar(llaves["firma"], kid="desconocido-3"))
    assert len(sistema.jwks.llamadas) == 2


# Over real HTTP, with the service's own server

def _peticion(puerto: int, metodo: str, ruta: str, cabeceras: dict, cuerpo: bytes = b"") -> tuple[int, bytes]:
    """One request to the loopback server: (status, body)."""
    con = http.client.HTTPConnection("127.0.0.1", puerto, timeout=5)
    try:
        con.request(metodo, ruta, body=cuerpo, headers=cabeceras)
        respuesta = con.getresponse()
        return respuesta.status, respuesta.read()
    finally:
        con.close()


def test_por_http_real_el_servicio_crea_lee_y_rechaza_sin_token(sistema, llaves):
    token = firmar(llaves["firma"])
    servidor_http = servidor.crear(sistema.atender, servicio="api", puerto=0, direccion="127.0.0.1",
                                   escribir=sistema.log.append)
    hilo = threading.Thread(target=servidor_http.serve_forever, daemon=True)
    hilo.start()
    puerto = servidor_http.server_address[1]
    try:
        con_token = {"X-Forwarded-Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        estado_alta, cuerpo_alta = _peticion(puerto, "POST", "/consultas", con_token,
                                             json.dumps({"pregunta": PREGUNTA}).encode("utf-8"))
        assert estado_alta == 202
        identificador = json.loads(cuerpo_alta)["id"]
        estado_lectura, _ = _peticion(puerto, "GET", f"/consultas/{identificador}", con_token)
        assert estado_lectura == 200
        estado_sin_token, cuerpo_sin_token = _peticion(puerto, "GET", f"/consultas/{identificador}", {})
        assert estado_sin_token == 401
        assert json.loads(cuerpo_sin_token) == {"error": "no_autorizado"}
    finally:
        servidor_http.shutdown()
        servidor_http.server_close()
    assert token not in texto_de(sistema.log, sistema.db.documentos)
    assert PREGUNTA not in texto_de(sistema.log)


# The composition: the key source of a pool, the service of an environment, and the entry point

def test_la_fuente_de_un_emisor_apunta_al_jwks_del_pool_sin_pedirlo():
    cliente = identidad.fuente_de(EMISOR)._cliente
    assert cliente.uri == f"{EMISOR}/.well-known/jwks.json"
    assert cliente.timeout == identidad.JWKS_TIMEOUT_S and cliente.jwk_set_cache is None


def test_la_cabecera_de_exactamente_8_kib_pasa_el_limite_de_tamano_y_una_mas_no():
    relleno = "c" * (identidad.MAX_CABECERA - len("Bearer a.b."))
    cabecera = f"Bearer a.b.{relleno}"
    assert len(cabecera) == identidad.MAX_CABECERA
    assert identidad.extraer_bearer({identidad.CABECERA: cabecera}) == f"a.b.{relleno}"
    with pytest.raises(identidad.NoAutorizado) as caso:
        identidad.extraer_bearer({identidad.CABECERA: cabecera + "c"})
    assert caso.value.motivo == "tamano"


@pytest.mark.parametrize("cabecera_extra", [{}, {"kid": ""}])
def test_un_token_sin_kid_o_con_kid_vacio_se_rechaza_sin_pedir_el_jwks(sistema, llaves, cabecera_extra):
    token = jwt.encode(carga(), llaves["firma"], algorithm="RS256", headers=cabecera_extra)
    assert sistema.crear(token).estado == 401
    assert sistema.jwks.llamadas == []
    assert sistema.rechazos() == ["kid"]


def test_fabricar_crea_el_cliente_del_proyecto_y_atiende_sin_tocar_la_red(monkeypatch):
    from google.cloud import firestore
    creados = []

    class ClienteFalso:
        def __init__(self, project):
            creados.append(project)

    monkeypatch.setattr(firestore, "Client", ClienteFalso)
    atender = principal.fabricar(ENTORNO)
    assert creados == ["proyecto-prueba"]
    assert atender(servidor.Peticion("GET", "/otra", {}, b"")).estado == 404


def test_main_sirve_el_servicio_fabricado_con_el_entorno_del_proceso(monkeypatch):
    servido = []
    monkeypatch.setattr(principal, "fabricar", lambda entorno: ("atender", entorno))
    monkeypatch.setattr(principal.servidor, "servir", lambda atender, *, servicio: servido.append((atender, servicio)))
    monkeypatch.setattr(principal.os, "environ", ENTORNO)
    principal.main()
    assert servido == [(("atender", ENTORNO), "api")]
