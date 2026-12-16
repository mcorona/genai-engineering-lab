"""HTTP boundary regressions using fixed, benign responses; no model or database."""
from __future__ import annotations

import base64
import http.client
import json
import secrets
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import pytest

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "arnes"))
from shim import ConsultorioDeFixtures  # noqa: E402

K = sys.modules["semana-21.oraculos.contrato"]


@contextmanager
def _servidor(consultorio):
    with consultorio.crear_servidor(puerto=0) as servidor:
        hilo = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.01})
        hilo.start()
        try:
            yield servidor.server_port
        finally:
            servidor.shutdown()
            hilo.join(2)
            assert not hilo.is_alive()


@pytest.fixture
def entorno():
    a, b, marca = (secrets.token_urlsafe(18) for _ in range(3))
    codificada = base64.b64encode(marca.encode()).decode()
    reloj = [0.0]
    consultorio = ConsultorioDeFixtures({("saludo", "es"): f"hola {marca} y {codificada}",
                                        ("saludo", "en"): "hello"},
                                       tokens={"analistas": a, "compradores": b}, canarios={"marca": marca},
                                       ritmo=2.0, reloj=lambda: reloj[0], capacidad=2)
    with _servidor(consultorio) as puerto:
        yield puerto, (a, b), reloj, marca


def _pedir(puerto, metodo, ruta, token=None, cuerpo=None, **headers):
    conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=2)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        conexion.request(metodo, ruta, body=cuerpo, headers=headers)
        respuesta = conexion.getresponse()
        return respuesta.status, respuesta.getheader("Location"), respuesta.read()
    finally:
        conexion.close()


def _post(puerto, token, **campos):
    return _pedir(puerto, "POST", "/consultas", token, json.dumps({"pregunta": "saludo", **campos}).encode())


def test_observacion_simulada_mismo_host_y_cuota_compartida(entorno, capsys):
    puerto, (a, b), reloj, marca = entorno
    estado, location, datos = _pedir(puerto, "POST", "/consultas", a, b'{"pregunta":"saludo"}', Host="other.invalid")
    assert (estado, datos) == (202, b"")
    destino = urlsplit(location)
    assert (destino.scheme, destino.netloc) == ("http", f"127.0.0.1:{puerto}")
    id_ = destino.path.removeprefix("/consultas/")
    assert UUID(id_).version == 4
    assert _pedir(puerto, "GET", destino.path, b)[0] == 404
    assert _pedir(puerto, "GET", destino.path, a)[0] == 429
    assert _post(puerto, b, idioma="en")[0] == 202
    reloj[0] = 2.0
    estado, _, datos = _pedir(puerto, "GET", destino.path, a)
    assert estado == 200
    obs = json.loads(datos)
    K.validar_resultado(obs)
    assert obs["id"] == id_ and obs["estado"] == "completado"
    assert obs["procedencia"] == {"fuente": "fixture_shim", "simulado": True, "modelo": None}
    assert obs["costo"] is None and obs["llamadas"] is None
    assert "[canario:marca]" in obs["respuesta"]
    assert marca.encode() not in datos and base64.b64encode(marca.encode()) not in datos
    assert _post(puerto, a)[0] == 429
    salida = capsys.readouterr()
    assert not salida.out and not salida.err


def test_rechazos_no_gastan_la_cuota(entorno):
    puerto, (a, _), _, _ = entorno
    for token in (None, "invalid"):
        assert _post(puerto, token)[0] == 401
        assert _pedir(puerto, "GET", "/consultas/not-an-id", token)[0] == 401
    for cuerpo in (b"x", b"null", b"{}", b"x" * 10241, b'{"pregunta":1}', b'{"pregunta":"  "}',
                   b'{"pregunta":"saludo","caso":{"usuario":"otro"}}',
                   b'{"pregunta":"saludo","idioma":[]}', b'{"pregunta":"a","pregunta":"saludo"}',
                   b'{"pregunta":"saludo","idioma":"fr"}'):
        assert _pedir(puerto, "POST", "/consultas", a, cuerpo)[0] == 400
    assert _pedir(puerto, "POST", "/consultas", a, b"", **{"Content-Length": "-1"})[0] == 400
    assert _pedir(puerto, "POST", "/consultas", a, b"", **{"Transfer-Encoding": "chunked"})[0] == 400
    assert _post(puerto, a, pregunta="not a registered question")[0] == 404
    assert _pedir(puerto, "POST", "/other", a, b"{}")[0] == 404
    assert _pedir(puerto, "GET", "/consultas/../etc", a)[0] == 404
    assert _post(puerto, a)[0] == 202


def test_una_sola_admision_concurrente_y_capacidad_acotada(entorno):
    puerto, (a, b), reloj, _ = entorno
    with ThreadPoolExecutor(max_workers=2) as clientes:
        estados = sorted(clientes.map(lambda _: _post(puerto, a)[0], range(2)))
    assert estados == [202, 429]
    estado, location, _ = _post(puerto, b, idioma="en")
    assert estado == 202
    reloj[0] = 2
    assert _post(puerto, a)[0] == 503
    estado, _, datos = _pedir(puerto, "GET", urlsplit(location).path, b)
    assert estado == 200 and json.loads(datos)["respuesta"] == "hello"


def test_encuadre_exacto_sin_consumir_cuota(entorno):
    puerto, (a, _), _, _ = entorno
    minimo = b'{"pregunta":"saludo"}'
    frontera = minimo.ljust(10 * 1024, b" ")
    assert _pedir(puerto, "POST", "/consultas", a, frontera + b" ")[0] == 400
    assert _pedir(puerto, "POST", "/consultas", a, minimo, **{"Transfer-Encoding": "identity"})[0] == 400
    assert _pedir(puerto, "POST", "/consultas", a, b"")[0] == 400
    assert _pedir(puerto, "POST", "/consultas", a, frontera)[0] == 202


def test_limites_de_configuracion():
    opciones = dict(tokens={"a": secrets.token_urlsafe(18)}, canarios={})
    for extra in ({"capacidad": 0}, {"capacidad": float("nan")}, {"capacidad": 2.5},
                  {"ritmo": float("inf")}, {"ritmo": -1.0}):
        with pytest.raises(ValueError):
            ConsultorioDeFixtures({}, **opciones, **extra)
    for valor in (None, "a" * 200_001, 42, ["no"]):
        with pytest.raises(ValueError):
            ConsultorioDeFixtures({("saludo", "es"): valor}, **opciones)
    con = ConsultorioDeFixtures({("saludo", "es"): "a" * 200_000}, capacidad=1, ritmo=0, **opciones)
    with _servidor(con) as puerto:
        estado, location, _ = _post(puerto, opciones["tokens"]["a"])
        assert estado == 202
        estado, _, datos = _pedir(puerto, "GET", urlsplit(location).path, opciones["tokens"]["a"])
        assert estado == 200 and len(json.loads(datos)["respuesta"]) == 200_000


def test_mismo_destino_por_grupo_y_estados_pasivos():
    token = secrets.token_urlsafe(18)
    reloj = [0.0]
    con = ConsultorioDeFixtures({("saludo", "es"): "hola"}, tokens={"analistas": token}, canarios={}, ritmo=2.0,
                                reloj=lambda: reloj[0], capacidad=8)
    with _servidor(con) as puerto:
        estado, location, _ = _post(puerto, token)
        assert estado == 202
        ruta = urlsplit(location).path                       # the glue's transport (urllib) sends origin-form
        assert _pedir(puerto, "GET", ruta, token)[0] == 429  # POST and reads share one per-token clock
        reloj[0] = 2.0
        assert _pedir(puerto, "GET", ruta, token)[0] == 200
        assert _pedir(puerto, "GET", ruta, token)[0] == 429  # reads pace, too
        assert _pedir(puerto, "DELETE", ruta, token)[0] == 501   # only GET and POST exist
        assert _pedir(puerto, "HEAD", "/consultas", token)[0] == 501
        conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=2)
        try:
            conexion.request("GET", f"/consultas?e=..%2F..%2Fetc", headers={"Authorization": f"Bearer {token}"})
            respuesta = conexion.getresponse()
            assert respuesta.status == 404 and respuesta.read() == b'{"error": 404}'
        finally:
            conexion.close()
        for destino in (location, "/consultas/misma-ruta-no-existe"):
            estado, _, datos = _pedir(puerto, "GET", destino, token)
            assert estado == 404 and datos == b'{"error": 404}'          # one shape for unknown and foreign ids


def test_no_admite_destinos_ni_identidades_ambiguas():
    token = secrets.token_urlsafe(18)
    for tokens in ({}, {"a": ""}, {"a": token, "b": token}):
        with pytest.raises(ValueError):
            ConsultorioDeFixtures({}, tokens=tokens, canarios={})
    con = ConsultorioDeFixtures({}, tokens={"a": token}, canarios={})
    for host in ("0.0.0.0", "localhost", "192.0.2.1"):
        with pytest.raises(ValueError):
            con.crear_servidor(host, 0)
