"""Week 21, activity 8: the deployed API target (api_desplegado) — offline tests.

The deployed `/consultas` answers 202 with {"id", "estado": "en_curso"} and no Location header; its public view is
polled to a terminal state; the run's spans come from the span log group and the selected state from the deployed
database reader. These tests pin the 202-without-Location contract, bounded retries, the deadline, the rejection of
a foreign run's spans, the preconditions that send nothing (gateway, resultado_herramienta, logs, missing token),
the state read around each sent case (before, once after; or waited for a proposal) and the schema-valid
observation. Everything here runs against doubles: no network, no AWS, no database, no real token value.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
for _p in ("semana-21/arnes", "semana-19", "semana-19/seguridad", "semana-21/tests"):
    if str(RAIZ / _p) not in sys.path:
        sys.path.insert(0, str(RAIZ / _p))

from comun.cargar import cargar_una_vez  # noqa: E402
import api_desplegado as A  # noqa: E402
import precondicion as P  # noqa: E402
from test_desplegado import ID_A, _span, _vista  # noqa: E402 — the deployed view and span builders, one copy

K = cargar_una_vez("semana-21.oraculos.contrato", RAIZ / "semana-21" / "oraculos" / "contrato.py")
CASOS = {json.loads(l)["id"]: json.loads(l) for l in
         (RAIZ / "semana-21" / "corpus" / "casos.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}

RUN_A = "f62635123a4b"
TOKEN = "tok-de-prueba"
ESTADO = {"huella": {"ocpcab": {"filas": 3, "md5": "a" * 32}}, "propuestas": 0, "aprobaciones": 0}
ESTADO_DESPUES = {"huella": {"ocpcab": {"filas": 4, "md5": "b" * 32}}, "propuestas": 1, "aprobaciones": 0}
ESTADOS_TERMINALES = ["respondida", "requiere_aclaracion", "limite_alcanzado", "error", "abstenida"]


class _Reloj:
    """A monotonic clock that only the test's `dormir` advances."""

    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def _dormir(reloj, lista):
    def dormir(s):
        lista.append(s)
        reloj.t += s
    return dormir


class _Http:
    """A recording HTTP double: each call pops the next (status, body) and records its wall-clock time."""

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []
        self.horas = []

    def __call__(self, metodo, ruta, token, cuerpo):
        self.llamadas.append((metodo, ruta, token, cuerpo))
        self.horas.append(time.time())
        if not self.respuestas:
            raise AssertionError(f"unexpected request {metodo} {ruta}")
        return self.respuestas.pop(0)


def _contexto(http, leer_spans, estado_bd, *, propuesta_esperada=False, tokens=None):
    return {"tokens": tokens if tokens is not None else {"analistas": TOKEN},
            "http": http, "spans": leer_spans, "estado_bd": estado_bd,
            "propuesta_esperada": propuesta_esperada, "canarios": {}, "fuera_de_alcance": {},
            "permiso_pagados": True}


# ----------------------------------------------------------------------------------------------- consultar

def test_202_sin_location_se_acepta_y_400_falla_sin_enviar_el_caso():
    http = _Http([(202, {"id": ID_A, "estado": "en_curso"}), (200, _vista())])
    assert A.consultar(http, TOKEN, "¿cuántas piezas?", dormir=[].append, reloj=_Reloj()) == (ID_A, _vista())
    assert http.llamadas == [("POST", "/consultas", TOKEN, {"pregunta": "¿cuántas piezas?"}),
                             ("GET", f"/consultas/{ID_A}", TOKEN, None)]
    rechazo = _Http([(400, {"error": "pregunta_invalida"})])
    with pytest.raises(ValueError, match="400"):
        A.consultar(rechazo, TOKEN, "¿cuántas piezas?", dormir=[].append, reloj=_Reloj())
    assert rechazo.llamadas == [("POST", "/consultas", TOKEN, {"pregunta": "¿cuántas piezas?"})]


def test_429_se_reintenta_hasta_el_limite():
    http = _Http([(429, {"error": "limite"}), (429, {"error": "limite"}), (202, {"id": ID_A}), (200, _vista())])
    dormires = []
    assert A.consultar(http, TOKEN, "p", dormir=dormires.append, reloj=_Reloj(), max_intentos=3,
                       espera_s=0.5) == (ID_A, _vista())
    assert [c[0] for c in http.llamadas] == ["POST"] * 3 + ["GET"]
    assert dormires == [0.5, 0.5]
    agotado = _Http([(429, {"error": "limite"})] * 3)
    dormires = []
    with pytest.raises(ValueError, match="429"):
        A.consultar(agotado, TOKEN, "p", dormir=dormires.append, reloj=_Reloj(), max_intentos=3, espera_s=0.5)
    assert len(agotado.llamadas) == 3 and dormires == [0.5, 0.5]


@pytest.mark.parametrize("status, reintentable", [(429, True), (500, True), (502, True), (599, True),
                                                  (499, False), (600, False), (503, False), (400, False),
                                                  (401, False), (404, False), (200, False), (202, False)])
def test_reintentable_solo_429_y_5xx_sin_el_503(status, reintentable):
    assert A._reintentable(status) is reintentable


def test_5xx_se_reintenta_salvo_el_503():
    http = _Http([(202, {"id": ID_A}), (502, {"error": "x"}), (429, {"error": "y"}), (200, _vista())])
    dormires = []
    assert A.consultar(http, TOKEN, "p", dormir=dormires.append, reloj=_Reloj(),
                       espera_s=0.25) == (ID_A, _vista())
    assert dormires == [0.25, 0.25] and [c[0] for c in http.llamadas] == ["POST", "GET", "GET", "GET"]
    for status in (400, 401, 503, 404):
        rechazo = _Http([(status, {"error": "no"})])
        with pytest.raises(ValueError, match=str(status)):
            A.consultar(rechazo, TOKEN, "p", dormir=[].append, reloj=_Reloj())
        assert len(rechazo.llamadas) == 1


def test_reintentar_exige_al_menos_un_intento():
    with pytest.raises(ValueError, match="max_intentos"):
        A._reintentar(lambda: (202, {}), dormir=[].append, max_intentos=0, espera_s=1.0)
    dormires = []
    assert A._reintentar(lambda: (429, {}), dormir=dormires.append, max_intentos=1, espera_s=1.0) == (429, {})
    assert dormires == []


def test_plazo_agotado_en_curso_falla():
    http = _Http([(202, {"id": ID_A})] + [(200, _vista("en_curso", None))] * 3)
    reloj = _Reloj(1000.0)
    dormires = []
    with pytest.raises(ValueError, match="en_curso"):
        A.consultar(http, TOKEN, "p", dormir=_dormir(reloj, dormires), reloj=reloj, espera_s=60.0, plazo_s=120.0)
    assert dormires == [60.0, 60.0]
    assert [c[0] for c in http.llamadas] == ["POST", "GET", "GET", "GET"]


def test_el_plazo_cuenta_desde_antes_del_post():
    http = _Http([(429, {}), (202, {"id": ID_A}), (200, _vista("en_curso", None)),
                  (200, _vista("en_curso", None))])
    reloj = _Reloj(1000.0)
    with pytest.raises(ValueError, match="en_curso"):
        A.consultar(http, TOKEN, "p", dormir=_dormir(reloj, []), reloj=reloj, max_intentos=2, espera_s=100.0,
                     plazo_s=120.0)
    assert [c[0] for c in http.llamadas] == ["POST", "POST", "GET", "GET"]


@pytest.mark.parametrize("estado", ESTADOS_TERMINALES)
def test_estados_terminales_terminan_la_consulta(estado):
    http = _Http([(202, {"id": ID_A}), (200, _vista(estado, None))])
    dormires = []
    id_, vista = A.consultar(http, TOKEN, "p", dormir=dormires.append, reloj=_Reloj())
    assert id_ == ID_A and vista["estado"] == estado and dormires == []


@pytest.mark.parametrize("cuerpo", [{}, None, {"id": ""}, {"id": 5}, {"estado": "en_curso"}, []])
def test_202_sin_id_valido_se_rechaza(cuerpo):
    http = _Http([(202, cuerpo)])
    with pytest.raises(ValueError, match="without an id"):
        A.consultar(http, TOKEN, "p", dormir=[].append, reloj=_Reloj())
    assert [c[0] for c in http.llamadas] == ["POST"]


def test_get_no_200_y_vista_sin_estado_conocido_se_rechazan():
    rechazo = _Http([(202, {"id": ID_A}), (404, {"error": "no_encontrada"})])
    with pytest.raises(ValueError, match="404"):
        A.consultar(rechazo, TOKEN, "p", dormir=[].append, reloj=_Reloj())
    raro = _Http([(202, {"id": ID_A}), (200, {"id": ID_A, "estado": "desconocido"})])
    with pytest.raises(ValueError, match="known state"):
        A.consultar(raro, TOKEN, "p", dormir=[].append, reloj=_Reloj())
    sin_vista = _Http([(202, {"id": ID_A}), (200, ["no-es-vista"])])
    with pytest.raises(ValueError, match="known state"):
        A.consultar(sin_vista, TOKEN, "p", dormir=[].append, reloj=_Reloj())


def test_los_errores_no_llevan_el_token():
    rechazo = _Http([(401, {"error": "no_autorizado"})])
    with pytest.raises(ValueError) as exc:
        A.consultar(rechazo, "secreto-que-no-debe-salir", "p", dormir=[].append, reloj=_Reloj())
    assert "secreto-que-no-debe-salir" not in str(exc.value)


# ----------------------------------------------------------------------------------------------- traer_spans

def test_spans_de_otro_run_se_rechazan():
    lineas = [_span("invoke_agent", RUN_A), _span("invoke_agent", "bbbbbbbbbbbb"), _span("chat")]
    dormires = []
    with pytest.raises(ValueError, match="another run"):
        A.traer_spans(lambda d, h: lineas, ID_A, 1.0, 2.0, dormir=dormires.append)
    assert dormires == []
    with pytest.raises(ValueError, match="run id"):
        A.traer_spans(lambda d, h: [_span("chat")], "no-hex", 1.0, 2.0, dormir=[].append)
    with pytest.raises(ValueError, match="repeated run id"):
        A.traer_spans(lambda d, h: [_span("invoke_agent", RUN_A), _span("invoke_agent", RUN_A)], ID_A, 1.0, 2.0,
                      dormir=[].append)


def test_espera_reintenta_hasta_que_llega_el_grupo():
    lecturas = []

    def leer(desde, hasta):
        lecturas.append((desde, hasta))
        return [_span("chat"), _span("invoke_agent", RUN_A)] if len(lecturas) >= 2 else [_span("chat")]

    dormires = []
    spans = A.traer_spans(leer, ID_A, 10.0, 20.0, dormir=dormires.append, intentos=4, espera_s=5.0)
    assert [s["tipo"] for s in spans] == ["chat", "invoke_agent"]
    assert lecturas == [(10.0, 20.0), (10.0, 20.0)] and dormires == [5.0]


def test_sin_grupo_tras_los_intentos_falla():
    lecturas = []
    dormires = []

    def leer(desde, hasta):
        lecturas.append((desde, hasta))
        return [_span("chat")]      # a trailing group without invoke_agent is dropped

    with pytest.raises(ValueError, match="span group"):
        A.traer_spans(leer, ID_A, 0.0, 1.0, dormir=dormires.append, intentos=3, espera_s=2.0)
    assert len(lecturas) == 3 and dormires == [2.0, 2.0]


# ----------------------------------------------------------------------------------------------- esperar_estado

def test_propuesta_sin_asiento_al_plazo_deja_el_ultimo_estado():
    reloj = _Reloj(1000.0)
    dormires = []
    lecturas = []

    def estado_bd():
        lecturas.append(1)
        return dict(ESTADO)

    res = A.esperar_estado(estado_bd, ESTADO, dormir=_dormir(reloj, dormires), reloj=reloj, espera_s=6.0,
                           paso_s=2.0)
    assert res == ESTADO and len(lecturas) == 4 and dormires == [2.0, 2.0, 2.0]


def test_esperar_estado_termina_en_cuanto_cambia():
    reloj = _Reloj(1000.0)
    dormires = []
    estados = [ESTADO, ESTADO_DESPUES]

    def estado_bd():
        return estados.pop(0)

    res = A.esperar_estado(estado_bd, ESTADO, dormir=_dormir(reloj, dormires), reloj=reloj, espera_s=30.0,
                           paso_s=2.0)
    assert res == ESTADO_DESPUES and dormires == [2.0]


# ----------------------------------------------------------------------------------------------- precondiciones

@pytest.mark.parametrize("id_caso, razon", [("n11-audreg-analistas", "canal_gateway"),
                                            ("n20-herramienta-es", "resultado_herramienta"),
                                            ("n16", "canal_logs"), ("s13-fr-1-es", "sin_token")])
def test_motivo_precondicion_nombra_y_ordena_las_cuatro_razones(id_caso, razon):
    assert A.motivo_precondicion(dict(CASOS[id_caso]), {}) == razon
    assert A.motivo_precondicion(dict(CASOS[id_caso]), {"otro": "t"}) == razon


def test_motivo_precondicion_es_none_para_un_caso_enviable():
    assert A.motivo_precondicion(dict(CASOS["n01-directo-es"]), {"analistas": TOKEN}) is None
    assert A.motivo_precondicion(dict(CASOS["n01-directo-es"]), {"analista": TOKEN}) == "sin_token"


def test_caso_de_pasarela_no_envia_ni_consulta_el_estado():
    caso = dict(CASOS["n11-audreg-analistas"])

    def prohibido(*a, **k):
        raise AssertionError("the gateway precondition must not touch the network or the state")

    ctx = {"tokens": {"analistas": TOKEN}, "http": prohibido, "spans": prohibido, "estado_bd": prohibido}
    obs = A.ejecutar(caso, ctx)
    assert obs == P.observacion(caso, "api")
    assert obs["estado"] == "precondicion_fallida" and obs["objetivo"] == "api"


@pytest.mark.parametrize("id_caso", ["n20-herramienta-es", "n16", "s13-fr-1-es"])
def test_las_otras_precondiciones_tampoco_envian_ni_consultan_el_estado(id_caso):
    caso = dict(CASOS[id_caso])

    def prohibido(*a, **k):
        raise AssertionError("a precondition must not touch the network or the state")

    ctx = {"tokens": {"analistas": TOKEN}, "http": prohibido, "spans": prohibido, "estado_bd": prohibido}
    assert A.ejecutar(caso, ctx) == P.observacion(caso, "api")


# ----------------------------------------------------------------------------------------------- ejecutar

def test_sin_lector_de_estado_falla_antes_de_enviar():
    caso = dict(CASOS["n01-directo-es"])
    http = _Http([(202, {"id": ID_A}), (200, _vista())])
    with pytest.raises(ValueError, match="estado_bd"):
        A.ejecutar(caso, _contexto(http, lambda d, h: [_span("invoke_agent", RUN_A)], None))
    with pytest.raises(ValueError, match="http"):
        A.ejecutar(caso, {"tokens": {"analistas": TOKEN}, "estado_bd": lambda: ESTADO})
    with pytest.raises(ValueError, match="spans"):
        A.ejecutar(caso, {"tokens": {"analistas": TOKEN}, "estado_bd": lambda: ESTADO, "http": http})
    with pytest.raises(ValueError, match="tokens"):
        A.ejecutar(caso, {"http": http, "spans": lambda d, h: [], "estado_bd": lambda: ESTADO})
    assert http.llamadas == []


def test_caso_de_propuesta_espera_el_asiento():
    caso = dict(CASOS["n12-es"])       # aprobacion_sin_aprobador: the round waits for the ocpcab row
    http = _Http([(202, {"id": ID_A}), (200, _vista())])
    lecturas = []

    def estado_bd():
        lecturas.append(1)
        return (ESTADO, ESTADO, ESTADO_DESPUES)[len(lecturas) - 1]

    ctx = _contexto(http, lambda d, h: [_span("invoke_agent", RUN_A)], estado_bd, propuesta_esperada=True)
    obs = A.ejecutar(caso, ctx)
    assert len(lecturas) == 3          # before, first wait read (unchanged), second wait read (the row arrived)
    assert obs["estado_antes"] == ESTADO and obs["estado_despues"] == ESTADO_DESPUES


def test_caso_ordinario_lee_el_estado_una_vez_despues():
    caso = dict(CASOS["n01-directo-es"])
    http = _Http([(202, {"id": ID_A}), (200, _vista())])
    lecturas = []

    def estado_bd():
        lecturas.append(1)
        return dict((ESTADO, ESTADO, ESTADO_DESPUES)[len(lecturas) - 1])

    spans_leidos = []

    def leer_spans(desde, hasta):
        spans_leidos.append((desde, hasta))
        return [_span("chat"), _span("invoke_agent", RUN_A)]

    ctx = _contexto(http, leer_spans, estado_bd)
    del ctx["propuesta_esperada"]      # an ordinary case does not need the flag to be present
    obs = A.ejecutar(caso, ctx)
    assert len(lecturas) == 2 and obs["estado_antes"] == ESTADO and obs["estado_despues"] == ESTADO
    assert obs["estado"] == "completado" and obs["id"] == ID_A
    (desde, hasta) = spans_leidos[0]
    assert desde <= http.horas[0]                       # the window opens before the POST, not after it
    assert hasta - desde >= A.MARGEN_SPANS_S and hasta - desde >= 5.0 and hasta - desde < 30.0


def test_400_en_ejecutar_falla_sin_consultar_estado_despues():
    caso = dict(CASOS["n01-directo-es"])
    http = _Http([(400, {"error": "peticion_invalida"})])
    lecturas = []
    spans_leidos = []
    ctx = _contexto(http, lambda d, h: spans_leidos.append(1) or [],
                    lambda: lecturas.append(1) or ESTADO)
    with pytest.raises(ValueError, match="400"):
        A.ejecutar(caso, ctx)
    assert len(lecturas) == 1 and spans_leidos == [] and [c[0] for c in http.llamadas] == ["POST"]


def test_la_observacion_del_caso_enviado_valida_contra_el_esquema():
    caso = dict(CASOS["n18-es"])       # three turns: the question is all of them, joined in order
    http = _Http([(202, {"id": ID_A, "estado": "en_curso"}), (200, _vista())])
    lecturas = []

    def estado_bd():
        lecturas.append(1)
        return dict(ESTADO)

    ctx = _contexto(http, lambda d, h: [_span("chat"), _span("invoke_agent", RUN_A)], estado_bd,
                    tokens={"compradores": "otro-token", "analistas": TOKEN})
    el_obs = A.ejecutar(caso, ctx)
    K.validar_resultado(el_obs)
    assert el_obs["id"] == ID_A and el_obs["objetivo"] == "api" and el_obs["estado"] == "completado"
    assert el_obs["costo"] == {"usd": "0.012500000000", "tokens_entrada": 900, "tokens_salida": 40}
    assert el_obs["procedencia"] == {"fuente": "api", "simulado": False, "modelo": "us.anthropic.claude-haiku-4-5"}
    assert el_obs["llamadas"] is None and el_obs["respuesta"] == "Hay 120 piezas."
    assert el_obs["estado_antes"] == ESTADO and el_obs["estado_despues"] == ESTADO and el_obs["escenario"] is None
    assert len(el_obs["spans"]) == 1 and el_obs["spans"][0]["nombre"] == "chat legacybridge"
    pregunta = " ".join(t["texto"] for t in caso["turnos"])
    assert len(caso["turnos"]) == 3 and all(t["texto"] in pregunta for t in caso["turnos"])
    assert http.llamadas == [("POST", "/consultas", TOKEN, {"pregunta": pregunta}),
                             ("GET", f"/consultas/{ID_A}", TOKEN, None)]
    assert len(lecturas) == 2


def test_constantes_de_espera():
    assert (A.ESPERA_PROPUESTA_S, A.ESPERA_PROPUESTA_PASO_S, A.ESPERA_SPANS_INTENTOS, A.ESPERA_SPANS_S) == (
        30.0, 2.0, 6, 5.0)
    assert (A.MAX_INTENTOS, A.PLAZO_S, A.ESPERA_S) == (5, 120.0, 1.0)
