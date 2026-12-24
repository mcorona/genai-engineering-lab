"""Week 22, activity 4: the Firestore state store behind week 19's callables, and the rate-limit bucket ($0, doubles).

The adapter takes the callables semana-19/consultas/api.py and worker.py already receive (`guardar`, `obtener`,
`actualizar`), so the unchanged handlers run over a fake Firestore client. A document past its `expira` reads as
missing; conditional writes and the per-route token bucket read first inside a transaction.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))

from adaptadores import estado  # noqa: E402
from consultas import api, worker  # noqa: E402


class Instantanea:
    def __init__(self, existe, datos):
        self.exists, self._datos = existe, datos

    def to_dict(self):
        return None if self._datos is None else copy.deepcopy(self._datos)


class Documento:
    def __init__(self, db, coleccion, id_):
        self.db, self.coleccion, self.id = db, coleccion, id_

    def set(self, datos):
        self.db.docs[(self.coleccion, self.id)] = copy.deepcopy(dict(datos))

    def update(self, datos):
        if (self.coleccion, self.id) not in self.db.docs:
            raise KeyError(self.id)
        self.db.docs[(self.coleccion, self.id)].update(copy.deepcopy(dict(datos)))

    def get(self, transaction=None):
        if transaction is not None:
            transaction.leido.append((self.coleccion, self.id))
        clave = (self.coleccion, self.id)
        return Instantanea(clave in self.db.docs, self.db.docs.get(clave))


class Coleccion:
    def __init__(self, db, nombre):
        self.db, self.nombre = db, nombre

    def document(self, id_):
        return Documento(self.db, self.nombre, id_)


class Transaccion:
    def __init__(self, db):
        self.db, self.escritas, self.leido = db, [], []

    def update(self, documento, datos):
        self.escritas.append(("update", documento, copy.deepcopy(dict(datos))))

    def set(self, documento, datos):
        self.escritas.append(("set", documento, copy.deepcopy(dict(datos))))

    def commit(self):
        for operacion, documento, datos in self.escritas:
            clave = (documento.coleccion, documento.id)
            if operacion == "set":
                self.db.docs[clave] = datos
            else:
                self.db.docs[clave].update(datos)


class BaseFalsa:
    def __init__(self):
        self.docs, self.transacciones = {}, []

    def collection(self, nombre):
        return Coleccion(self, nombre)

    def transaction(self):
        self.transacciones.append(1)
        return Transaccion(self)


def _transaccion(cliente, cuerpo):
    tx = Transaccion(cliente)
    resultado = cuerpo(tx)
    tx.commit()
    return resultado


def _estado(db, ahora=1000.0):
    return estado.EstadoFirestore(db, ahora=lambda: ahora, transaccion=_transaccion)


# ---------- the config value and the factory ----------

def test_el_proveedor_por_omision_es_aws_y_uno_desconocido_falla():
    assert estado.proveedor({}) == "aws"
    assert estado.proveedor({"PROVEEDOR_ESTADO": "firestore"}) == "firestore"
    with pytest.raises(RuntimeError):
        estado.proveedor({"PROVEEDOR_ESTADO": "otro"})
    assert estado.crear("aws") is None
    with pytest.raises(ValueError):
        estado.crear("firestore")
    with pytest.raises(ValueError):
        estado.crear("otro")
    assert isinstance(estado.crear("firestore", cliente=BaseFalsa()), estado.EstadoFirestore)


# ---------- documents ----------

def test_guardar_obtener_y_actualizar_como_los_manejadores_de_la_semana_19():
    db = BaseFalsa()
    e = _estado(db)
    item = {"id": "q1", "dueno": "h", "estado": "en_curso", "creada": 900, "expira": 2000}
    e.guardar(item)
    assert e.obtener("q1") == item
    e.actualizar_estado("q1", "error", "arranque")
    assert e.obtener("q1")["estado"] == "error" and e.obtener("q1")["motivo"] == "arranque"
    e.actualizar("q1", {"respuesta": "hola", "resultados_json": "[]"})
    assert e.obtener("q1")["respuesta"] == "hola"
    assert e.obtener("no-existe") is None


def test_expira_se_guarda_como_fecha_y_hora_para_que_el_ttl_borre_el_documento():
    """Firestore's TTL ignores a document whose field is not a date and time (an epoch number, for example)."""
    from datetime import datetime, timezone
    db = BaseFalsa()
    e = _estado(db)
    e.guardar({"id": "q1", "estado": "en_curso", "creada": 900, "expira": 2000})
    assert db.docs[("consultas", "q1")]["expira"] == datetime.fromtimestamp(2000, timezone.utc)
    assert db.docs[("consultas", "q1")]["creada"] == 900
    assert e.obtener("q1")["expira"] == 2000          # the handlers keep reading week 19's number


def test_un_documento_vencido_se_lee_como_inexistente():
    db = BaseFalsa()
    e = _estado(db, ahora=1000.0)
    e.guardar({"id": "q1", "estado": "respondida", "expira": 1000.0})
    assert e.obtener("q1") is None
    e.guardar({"id": "q2", "estado": "respondida", "expira": 1000.5})
    assert e.obtener("q2") is not None
    e.guardar({"id": "q3", "estado": "respondida"})          # without expira, no date has passed
    assert e.obtener("q3") is not None


def test_condicional_escribe_solo_si_sigue_en_curso_y_lee_en_la_transaccion():
    db = BaseFalsa()
    e = _estado(db)
    e.guardar({"id": "q1", "estado": "en_curso", "expira": 2000})
    ok = e.actualizar_si_en_curso("q1", {"estado": "respondida", "respuesta": "ok"})
    assert ok is True and e.obtener("q1")["estado"] == "respondida"
    assert e.actualizar_si_en_curso("q1", {"estado": "error"}) is False
    assert e.obtener("q1")["estado"] == "respondida"
    assert e.actualizar_si_en_curso("no-existe", {"estado": "error"}) is False


def test_una_consulta_se_toma_una_sola_vez():
    """Cloud Tasks delivers at least once: the second delivery of a question must not pay for a second run."""
    db = BaseFalsa()
    e = _estado(db, ahora=1000.0)
    e.guardar({"id": "q1", "dueno": "d", "estado": "en_curso", "creada": 990, "expira": 5000})
    tomada = e.tomar("q1")
    assert tomada["creada"] == 990 and db.docs[("consultas", "q1")]["tomada"] == 1000.0
    assert db.docs[("consultas", "q1")]["estado"] == "en_curso"
    assert e.tomar("q1") is None and e.tomar("no-existe") is None
    e.guardar({"id": "q2", "dueno": "d", "estado": "error", "creada": 990, "expira": 5000})
    assert e.tomar("q2") is None and "tomada" not in db.docs[("consultas", "q2")]


def test_sin_ejecutor_propio_la_transaccion_es_la_de_la_libreria_y_se_repite_si_choca():
    """The real decorator over a double of its Transaction: a commit that collides is run again from the read."""
    from google.api_core.exceptions import Aborted
    pasos = []

    class Real:
        _read_only, _max_attempts, _id = False, 5, b"1"
        _clean_up = _rollback = lambda self: None

        def _begin(self, retry_id=None):
            pasos.append("begin")

        def _commit(self):
            pasos.append("commit")
            if pasos.count("commit") == 1:
                raise Aborted("collision")

    class Cliente:
        def transaction(self):
            return Real()

    assert estado.EstadoFirestore(Cliente())._transaccion(Cliente(), lambda tx: pasos.append("cuerpo") or "ok") == "ok"
    assert pasos == ["begin", "cuerpo", "commit"] * 2


# ---------- per-route token bucket ----------

def test_reponer_llena_hasta_la_rafaga_y_no_gasta_sin_ficha():
    assert estado.reponer(None, tasa=1.0, rafaga=2.0, ahora=10.0) == (True, {"tokens": 1.0, "marca": 10.0})
    assert estado.reponer({"tokens": 1.0, "marca": 10.0}, tasa=1.0, rafaga=2.0, ahora=11.0)[0] is True
    assert estado.reponer({"tokens": 0.0, "marca": 10.0}, tasa=1.0, rafaga=2.0, ahora=10.5)[0] is False
    assert estado.reponer({"tokens": 0.0, "marca": 0.0}, tasa=10.0, rafaga=2.0, ahora=100.0)[1]["tokens"] == 1.0


def test_el_limite_por_ruta_gasta_la_rafaga_y_se_repone_con_el_tiempo():
    db = BaseFalsa()
    limite = estado.LimiteTasa(db, ahora=lambda: 100.0, transaccion=_transaccion)
    assert [limite.permitir_ruta("POST /consultas") for _ in range(5)] == [True, True, True, True, False]
    assert ("limites", "post_consultas") in db.docs
    assert limite.permitir_ruta("GET /consultas/{id}") is True
    assert ("limites", "get_consultas_id") in db.docs
    lento = estado.LimiteTasa(db, ahora=lambda: 120.0, transaccion=_transaccion)
    assert lento.permitir_ruta("POST /consultas") is True           # 20 s * 0.066 = 1.32 fichas
    assert estado.LimiteTasa(db, ahora=lambda: 115.0, transaccion=_transaccion).permitir_ruta("POST /consultas") is False


def test_el_limite_valida_rutas_y_claves():
    db = BaseFalsa()
    limite = estado.LimiteTasa(db, transaccion=_transaccion)
    with pytest.raises(ValueError):
        limite.permitir_ruta("DELETE /consultas")
    with pytest.raises(ValueError):
        limite.permitir("...", tasa=1.0, rafaga=1.0)
    assert estado._id_documento("POST /consultas") == "post_consultas"
    assert limite.permitir("ruta/rara", tasa=1.0, rafaga=1.0, ahora=1.0) is True
    assert ("limites", "ruta_rara") in db.docs


# ---------- the unchanged week 19 handlers over Firestore ----------

def _evento(metodo: str, ruta: str, pregunta: str = "¿Cuánto stock hay?", id_="q1") -> dict:
    evento = {"routeKey": ruta, "requestContext": {"authorizer": {"jwt": {"claims": {
        "sub": "usuario-1", "tenant": "t1", "scope": "legado/leer"}}}},
        "headers": {"authorization": "Bearer tok"}}
    if metodo == "POST":
        evento["body"] = json.dumps({"pregunta": pregunta})
    else:
        evento["pathParameters"] = {"id": id_}
    return evento


def test_api_crear_y_leer_sobre_firestore_y_la_respuesta_vencida():
    db = BaseFalsa()
    e = estado.EstadoFirestore(db, ahora=lambda: 100.0, transaccion=_transaccion)
    invocados = []
    r = api.crear(_evento("POST", "POST /consultas"), guardar=e.guardar, invocar=invocados.append,
                  actualizar=e.actualizar_estado, ahora=lambda: 100.0, nuevo_id=lambda: "q1", traza=lambda: None)
    assert r["statusCode"] == 202 and json.loads(r["body"]) == {"id": "q1", "estado": "en_curso"}
    assert invocados and invocados[0]["id"] == "q1" and invocados[0]["pregunta"] == "¿Cuánto stock hay?"
    doc = db.docs[("consultas", "q1")]
    assert doc["expira"].timestamp() == 100.0 + 7 * 24 * 3600 and doc["dueno"] != "usuario-1"
    ok = api.leer(_evento("GET", "GET /consultas/{id}"), obtener=e.obtener, ahora=lambda: 100.0, vencimiento_s=210)
    assert ok["statusCode"] == 200 and json.loads(ok["body"])["estado"] == "en_curso"
    e.actualizar("q1", {"estado": "respondida", "respuesta": "20"})
    leido = api.leer(_evento("GET", "GET /consultas/{id}"), obtener=e.obtener, ahora=lambda: 200.0, vencimiento_s=210)
    assert json.loads(leido["body"]) == {"id": "q1", "estado": "respondida", "respuesta": "20",
                                         "decisiones": [], "resultados": []}
    otro = _evento("GET", "GET /consultas/{id}")
    otro["requestContext"]["authorizer"]["jwt"]["claims"]["sub"] = "usuario-2"
    assert api.leer(otro, obtener=e.obtener, ahora=lambda: 200.0)["statusCode"] == 404
    vencido = estado.EstadoFirestore(db, ahora=lambda: 100.0 + 7 * 24 * 3600 + 1, transaccion=_transaccion)
    assert vencido.obtener("q1") is None


def test_api_si_el_arranque_falla_deja_error_arranque_en_firestore():
    db = BaseFalsa()
    e = estado.EstadoFirestore(db, ahora=lambda: 100.0, transaccion=_transaccion)

    def invocar(_):
        raise RuntimeError("the queue does not answer")

    r = api.crear(_evento("POST", "POST /consultas"), guardar=e.guardar, invocar=invocar,
                  actualizar=e.actualizar_estado, ahora=lambda: 100.0, nuevo_id=lambda: "q2", traza=lambda: None)
    assert r["statusCode"] == 503 and db.docs[("consultas", "q2")]["estado"] == "error"
    assert db.docs[("consultas", "q2")]["motivo"] == "arranque"


def test_worker_procesar_escribe_el_resultado_con_el_actualizar_de_firestore():
    db = BaseFalsa()
    e = estado.EstadoFirestore(db, ahora=lambda: 100.0, transaccion=_transaccion)
    e.guardar({"id": "q3", "estado": "en_curso", "expira": 2000})
    hecho = worker.procesar({"id": "q3", "claims": {"sub": "u", "tenant": "t"}, "pregunta": "p"},
                            correr=lambda ev: {"estado": "respondida", "respuesta": "r", "decisiones": [{"a": 1}],
                                               "resultados": []},
                            actualizar=e.actualizar, plazo_s=98)
    assert hecho == {"id": "q3", "estado": "respondida"}
    assert db.docs[("consultas", "q3")]["respuesta"] == "r"
    assert json.loads(db.docs[("consultas", "q3")]["decisiones_json"]) == [{"a": 1}]
