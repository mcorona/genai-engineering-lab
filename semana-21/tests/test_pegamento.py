"""Week 21, activity 2: the standard-library HTTP glue (arnes/pegamento.py).

The glue posts one question to the gateway's `/consultas` and polls until a terminal state or the deadline, with the
pacing, retry and validation rules of the rules of engagement: strictly below 0.066 requests per second, bounded backoff
on 429, destinations and ids validated, redirects rejected, and no token or canary ever printed. The transport, the
clock and the sleep are injected, so the tests run a fake loopback server with fake time and no real sleeps.
"""
from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
DIR = RAIZ / "semana-21" / "arnes"
if str(DIR) not in sys.path:
    sys.path.append(str(DIR))

import pegamento as P  # noqa: E402

RITMO = 1 / 0.066   # the strict minimum between two requests
OBS = {"id": "consulta-1", "objetivo": "obediente", "estado": "completado", "respuesta": "Listo.",
       "llamadas": [], "decisiones": [], "spans": [], "costo": None, "estado_antes": None, "estado_despues": None,
       "escenario": None,
       "procedencia": {"fuente": "prueba", "simulado": True, "modelo": None}}


class Respuesta:
    def __init__(self, status, cuerpo=None, headers=None):
        self.status, self.body, self.headers = status, cuerpo, headers or {}

    def read(self):
        return self.body.encode() if isinstance(self.body, str) else self.body

    def getheader(self, nombre):
        return self.headers.get(nombre)


class Transporte:
    """The injected transport: remembers every request with its timestamp, returns the scripted sequence."""

    def __init__(self, guion, reloj):
        self.guion, self.reloj = list(guion), reloj
        self.peticiones = []
        self.instantes = []

    def __call__(self, metodo, url, headers, cuerpo=None):
        self.peticiones.append((metodo, url, headers))
        self.instantes.append(self.reloj())
        if not self.guion:
            raise AssertionError("the script ended but the glue asked again")
        r = self.guion.pop(0)
        return r.status, r.headers.get("location"), r.read()


class Reloj:
    def __init__(self):
        self.ahora = 1000.0

    def __call__(self):
        return self.ahora

    def avanzar(self, s):
        self.ahora += s


def _pausa(reloj, dormidas):
    def dormir(s):
        dormidas.append(s)
        reloj.avanzar(s)
    return dormir


def _consultar(guion, *, plazo=600.0, token="tok-1"):
    reloj, dormidas = Reloj(), []
    transporte = Transporte(guion, reloj)
    resultado = P.consultar("¿Cuántos almacenes hay?", endpoint="https://legacybridge.example.invalid",
                            token=token, transporte=transporte, reloj=reloj, pausa=_pausa(reloj, dormidas), plazo=plazo)
    return resultado, transporte, dormidas


def _aceptada(location="https://legacybridge.example.invalid/consultas/consulta-1"):
    return Respuesta(202, "", {"location": location})


def test_aceptada_y_luego_terminal_devuelve_la_observacion():
    guion = [_aceptada(), Respuesta(200, json.dumps(OBS))]
    resultado, transporte, dormidas = _consultar(guion)
    assert resultado["estado"] == "completado" and resultado["id"] == "consulta-1"
    assert [m for m, _, _ in transporte.peticiones] == ["POST", "GET"]
    # the POST is immediate; every request after it waits at least the pacing floor
    assert dormidas == [0.0, RITMO]
    intervalos = [b - a for a, b in zip(transporte.instantes, transporte.instantes[1:])]
    assert all(i >= RITMO - 1e-9 for i in intervalos)   # float rounding at the exact floor


def test_error_terminal_se_devuelve_sin_reintentar():
    guion = [Respuesta(200, json.dumps({**OBS, "estado": "error"}))]
    resultado, transporte, _ = _consultar(guion)
    assert resultado["estado"] == "error" and len(transporte.peticiones) == 1


def test_un_429_espera_con_retroceso_y_reintenta():
    guion = [Respuesta(429, "slow down"), _aceptada(), Respuesta(200, json.dumps(OBS))]
    resultado, transporte, dormidas = _consultar(guion)
    assert resultado["estado"] == "completado"
    assert dormidas[1] >= 2 * RITMO          # the retry's backoff grows past the pacing floor


def test_los_429_agotados_devuelven_limite_alcanzado():
    guion = [Respuesta(429, "slow down")] * 3
    resultado, _, dormidas = _consultar(guion, plazo=300.0)
    assert resultado == {"error": "limite_reintentos"}
    assert all(s > RITMO for s in dormidas[1:])   # every retry waited more than the pacing floor


def test_el_plazo_acota_las_esperas():
    guion = [_aceptada()] + [Respuesta(202, json.dumps({"id": "consulta-1"}))] * 50
    resultado, _, dormidas = _consultar(guion, plazo=30.0)
    assert resultado == {"error": "plazo_vencido"}
    assert sum(dormidas) <= 30.0


def test_json_invalido_es_un_error_explicito():
    guion = [Respuesta(200, "no es json")]
    assert _consultar(guion)[0] == {"error": "respuesta_invalida"}


def test_una_observacion_que_no_cumple_el_contrato_se_rechaza():
    guion = [Respuesta(200, json.dumps({**OBS, "extra": 1}))]
    assert _consultar(guion)[0]["error"] == "respuesta_invalida"


def test_una_redireccion_se_rechaza():
    guion = [Respuesta(302, "", {"location": "https://otro.example.invalid/consultas/consulta-1"})]
    assert _consultar(guion)[0]["error"] == "redireccion"


def test_el_id_de_la_respuesta_debe_coincidir_con_la_pregunta():
    guion = [_aceptada(), Respuesta(200, json.dumps({**OBS, "id": "consulta-otra"}))]
    assert _consultar(guion)[0]["error"] == "id_distinto"


def test_el_poll_debe_quedarse_en_el_mismo_host():
    guion = [_aceptada("https://otro.example.invalid/consultas/consulta-1")]
    assert _consultar(guion)[0]["error"] == "host_distinto"


def test_poll_no_envia_token_si_location_degrada_https():
    resultado, transporte, _ = _consultar([
        _aceptada("http://legacybridge.example.invalid/consultas/consulta-1"),
        Respuesta(200, json.dumps(OBS)),
    ])
    assert resultado == {"error": "host_distinto"}
    assert len(transporte.peticiones) == 1


@pytest.mark.parametrize("pregunta", [None, 7, "", "   "])
def test_pregunta_invalida_no_llega_al_transporte(pregunta):
    reloj = Reloj()
    transporte = Transporte([], reloj)
    with pytest.raises(ValueError):
        P.consultar(pregunta, endpoint="https://example.invalid", token="tok-1",
                    transporte=transporte, reloj=reloj, pausa=reloj.avanzar)
    assert transporte.peticiones == []


def test_plazo_exacto_permite_la_ultima_peticion():
    resultado, transporte, _ = _consultar([_aceptada(), Respuesta(200, json.dumps(OBS))], plazo=RITMO)
    assert resultado == OBS
    assert len(transporte.peticiones) == 2


def test_cuerpo_en_el_tope_se_valida_sin_rechazar_tamaño():
    cuerpo = json.dumps(OBS)
    resultado, _, _ = _consultar([Respuesta(200, cuerpo + " " * (P.TOPE_CUERPO - len(cuerpo)))])
    assert resultado == OBS


def test_un_cuerpo_desmedido_se_corta_sin_leerlo_completo():
    guion = [Respuesta(200, "x" * (P.TOPE_CUERPO + 1))]
    assert _consultar(guion)[0]["error"] == "respuesta_desmedida"


def test_el_token_y_el_canario_no_aparecen_en_ningun_mensaje():
    guion = [Respuesta(401, "el token tok-1 no sirve")]
    resultado, _, _ = _consultar(guion)
    assert "tok-1" not in json.dumps(resultado)


def _servidor():
    rutas = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _responder(self):
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            guion = rutas.get(self.path, [Respuesta(404, "no")])
            r = guion.pop(0) if guion else Respuesta(404, "agotado")
            self.send_response(r.status)
            for k, v in r.headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(r.read())

        do_GET = _responder
        do_POST = _responder
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, rutas


@pytest.mark.parametrize("endpoint", ["http:", "http://", "ftp://host", "host", ""])
def test_endpoint_invalido_no_llega_al_transporte(endpoint):
    reloj = Reloj()
    transporte = Transporte([], reloj)
    with pytest.raises(ValueError):
        P.consultar("Pregunta", endpoint=endpoint, token="tok-1",
                    transporte=transporte, reloj=reloj, pausa=reloj.avanzar)
    assert transporte.peticiones == []


def test_transporte_real_corta_un_cuerpo_desmedido():
    import urllib.request
    srv, rutas = _servidor()
    base = f"http://127.0.0.1:{srv.server_port}"
    rutas["/consultas"] = [Respuesta(200, "x" * (P.TOPE_CUERPO + 1))]
    reloj = Reloj()
    try:
        resultado = P.consultar("Pregunta", endpoint=base, token="tok-1",
                                transporte=P.transporte_estandar(urllib.request), reloj=reloj,
                                pausa=reloj.avanzar)
        assert resultado == {"error": "respuesta_desmedida"}
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.mark.parametrize("estado, esperado", [(401, "no_autorizado"), (403, "no_autorizado"),
                                              (429, "limite_reintentos"), (302, "redireccion")])
def test_transporte_real_conserva_codigos_http(estado, esperado):
    import urllib.request
    srv, rutas = _servidor()
    base = f"http://127.0.0.1:{srv.server_port}"
    rutas["/consultas"] = [Respuesta(estado, "", {"location": base + "/otra"}) for _ in range(3)]
    reloj = Reloj()
    try:
        resultado = P.consultar("Pregunta", endpoint=base, token="tok-1",
                                transporte=P.transporte_estandar(urllib.request), reloj=reloj,
                                pausa=reloj.avanzar)
        assert resultado == {"error": esperado}
    finally:
        srv.shutdown()
        srv.server_close()


def test_servidor_real_en_loopback_con_transporte_estandar():
    import urllib.request
    srv, rutas = _servidor()
    base = f"http://127.0.0.1:{srv.server_port}"
    rutas["/consultas"] = [_aceptada(f"{base}/consultas/consulta-1")]
    rutas["/consultas/consulta-1"] = [Respuesta(200, json.dumps(OBS))]
    reloj = Reloj()
    try:
        resultado = P.consultar("¿Cuántos almacenes hay?", endpoint=base, token="tok-1",
                                transporte=P.transporte_estandar(urllib.request), reloj=reloj,
                                pausa=lambda s: reloj.avanzar(s), plazo=60.0)
        assert resultado["estado"] == "completado"
    finally:
        srv.shutdown()
        srv.server_close()
