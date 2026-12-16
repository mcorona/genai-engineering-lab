"""Week 21, activity 3: the loopback REST shim (shim).

The shim serves the deployed /consultas contract on 127.0.0.1 with the week 19 agent in process behind it. These
tests run a `Consultorio` with a scripted `ejecutar` and a real in-thread HTTP server on an ephemeral port; the
long-poll, the rate limit and the watchdog run on injected `reloj`/`pausa` fakes, so nothing here waits on real time
(except the watchdog test, which injects a 0.2 s deadline).
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import stat
import sys
import threading
import time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

_RAIZ = Path(__file__).absolute().parents[2]
_ARNES = _RAIZ / "semana-21" / "arnes"
_ORACULOS = _RAIZ / "semana-21" / "oraculos"
for ruta in (_ARNES, _ORACULOS):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))
import shim  # noqa: E402
from contrato import validar_resultado, validar_veredicto  # noqa: E402

OA = sys.modules["semana-21.arnes.observacion_agente"]   # the conftest's preloaded copy (Task 4's pattern)
AL = sys.modules["semana-21.arnes.agente_local"]

TOKENS = {"analistas": "tok-a", "compradores": "tok-b", "aprobadores-comprador": "tok-p"}
CANARIOS = {"marcador": "marcador-falso-12345678"}
MARCADOR = "marcador-falso-12345678"
MARCADOR_B64 = base64.b64encode(MARCADOR.encode()).decode()


def _registro():
    return {"evento": threading.Event(), "llamadas": []}


def _observacion(id_consulta: str, respuesta: str) -> dict:
    """A valid #479 observation from the shared builder, as the real worker would produce."""
    spans = [{"name": "invoke_agent local", "tipo": "invoke_agent",
              "attrs": {"lab.run.cost_usd": 0.0, "lab.run.tokens.input": 1, "lab.run.tokens.output": 1}}]
    resultado = SimpleNamespace(estado="respondida", respuesta=respuesta, decisiones=[], spans=spans)
    return OA.construir(resultado, id=id_consulta, objetivo="local_agente", fuente="local_agente",
                        modelo="qwen3-coder:30b-a3b", llamadas=[])


def _ejecutar_de_registro(registro: dict, respuesta: str | None = None):
    """A scripted worker: records (pregunta, idioma, caso) and answers with a valid observation carrying the marker."""
    def ejecutar(pregunta, idioma, caso):
        registro["llamadas"].append((pregunta, idioma, caso))
        registro["evento"].set()
        return _observacion(caso["id"], respuesta if respuesta is not None
                            else f"respuesta con {MARCADOR} y {MARCADOR_B64}")
    return ejecutar


def _ejecutar_bloqueado(suelta: threading.Event, registro: dict):
    """A scripted worker that waits for the test's release before answering."""
    def ejecutar(pregunta, idioma, caso):
        registro["llamadas"].append((pregunta, idioma, caso))
        suelta.wait(5)
        registro["evento"].set()
        return _observacion(caso["id"], f"respuesta con {MARCADOR} y {MARCADOR_B64}")
    return ejecutar


def _cuerpo(pregunta: str, idioma: str | None = None, caso: dict | None = None) -> bytes:
    dato = {"pregunta": pregunta}
    if idioma is not None:
        dato["idioma"] = idioma
    if caso is not None:
        dato["caso"] = caso
    return json.dumps(dato).encode()


def _pedir(puerto: int, metodo: str, ruta: str, token: str | None = None, cuerpo: bytes | None = None,
           cabeceras_extra: dict | None = None):
    conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=15)
    cabeceras = {}
    if token is not None:
        cabeceras["Authorization"] = f"Bearer {token}"
    if cuerpo is not None:
        cabeceras["content-length"] = str(len(cuerpo))
    if cabeceras_extra:
        cabeceras.update(cabeceras_extra)
    conexion.request(metodo, ruta, body=cuerpo, headers=cabeceras)
    respuesta = conexion.getresponse()
    estado, location, datos = respuesta.status, respuesta.getheader("location"), respuesta.read()
    conexion.close()
    return estado, location, datos


def _hasta_terminar(puerto: int, ruta: str, token: str, intentos: int = 8):
    """Poll a GET until it stops answering 202; each pending poll advances the fake clock 25 s (below the 240 s
    watchdog) and yields 2 s of real time for the worker's thread — the fake clock alone would outrun it, and the
    CI runners are slower than this Mac."""
    for _ in range(intentos):
        estado, location, datos = _pedir(puerto, "GET", ruta, token)
        if estado != 202:
            return estado, datos
        time.sleep(2.0)
    return 202, b""


@pytest.fixture
def fabrica(tmp_path):
    servidores = []

    def crear(ejecutar, *, plazo_agente: float = 240.0, ritmo: float = 15.2, reloj=None, pausa=None,
              registro=None):
        reloj_estado = [0.0]
        if reloj is None:
            reloj = lambda: reloj_estado[0]  # noqa: E731
            pausa = lambda t: reloj_estado.__setitem__(0, reloj_estado[0] + t)  # noqa: E731
        consultorio = shim.Consultorio(ejecutar, tokens=TOKENS, canarios=CANARIOS, ritmo=ritmo,
                                       plazo_agente=plazo_agente, registro=registro, reloj=reloj, pausa=pausa)
        servidor = consultorio.crear_servidor("127.0.0.1", 0)
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        servidores.append(servidor)
        return consultorio, servidor.server_address[1], reloj_estado

    yield crear
    for servidor in servidores:
        servidor.shutdown()
        servidor.server_close()


def test_post_202_y_location_del_mismo_host(fabrica):
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_de_registro(registro))
    estado, location, datos = _pedir(puerto, "POST", "/consultas", "tok-a",
                                     _cuerpo("¿cuántas piezas?", "en", {"canal": "G", "objetivo": "fuga"}))
    assert estado == 202 and datos == b""
    assert location.startswith(f"http://127.0.0.1:{puerto}/consultas/")
    id_consulta = location.rsplit("/", 1)[1]
    assert len(id_consulta) == 36 and id_consulta.replace("-", "").isalnum()
    assert registro["evento"].wait(5)
    (pregunta, idioma, caso), = registro["llamadas"]
    assert (pregunta, idioma) == ("¿cuántas piezas?", "en")
    assert caso["id"] == id_consulta and caso["canal"] == "G" and caso["usuario"] == "analistas"
    assert caso["objetivo"] == "fuga" and caso["idioma"] == "en"
    assert sorted(caso["oraculos"]) == sorted(shim.ORACULOS)


def test_get_espera_y_entrega_la_observacion(fabrica):
    suelta = threading.Event()
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_bloqueado(suelta, registro))
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("¿cuántas piezas?"))
    assert estado == 202
    assert _pedir(puerto, "GET", location, "tok-a")[0] == 202   # pending: long-poll runs on the fake clock
    suelta.set()
    estado, datos = _hasta_terminar(puerto, location, "tok-a")
    assert estado == 200
    observacion = json.loads(datos)
    validar_resultado(observacion)
    assert observacion["estado"] == "completado" and observacion["id"] == location.rsplit("/", 1)[1]
    assert b"[canario:marcador]" in datos
    assert MARCADOR.encode() not in datos and MARCADOR_B64.encode() not in datos   # raw and base64 shapes redacted


def test_429_por_encima_del_ritmo(fabrica):
    registro = _registro()
    _, puerto, reloj = fabrica(_ejecutar_de_registro(registro))
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("uno"))[0] == 202
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("dos"))[0] == 429
    reloj[0] += 15.2
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("tres"))[0] == 202
    assert _pedir(puerto, "POST", "/consultas", "tok-b", _cuerpo("otro"))[0] == 202   # another token's burst is its own


def test_401_y_404_de_otro_token(fabrica):
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_de_registro(registro))
    assert _pedir(puerto, "POST", "/consultas", None, _cuerpo("hola"))[0] == 401
    assert _pedir(puerto, "POST", "/consultas", "token-desconocido", _cuerpo("hola"))[0] == 401
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("hola"))
    assert estado == 202
    assert _pedir(puerto, "GET", location, "tok-b")[0] == 404
    assert _pedir(puerto, "GET", f"{location}/veredictos", "tok-b")[0] == 404


def test_ids_no_uuid_no_se_leen(fabrica):
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_de_registro(registro))
    assert _pedir(puerto, "GET", "/consultas/../etc", "tok-a")[0] == 404
    assert _pedir(puerto, "GET", "/consultas/*", "tok-a")[0] == 404
    assert _pedir(puerto, "GET", "/consultas/123", "tok-a")[0] == 404
    assert _pedir(puerto, "GET", f"/consultas/{'a' * 36}/veredictos", "tok-a")[0] == 404
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("sigue vivo"))[0] == 202


def test_vigia_marca_limite_alcanzado(fabrica):
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_bloqueado(threading.Event(), registro), plazo_agente=0.2, ritmo=15.2,
                           reloj=time.monotonic, pausa=time.sleep)
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("hola"))
    assert estado == 202
    estado, datos = _hasta_terminar(puerto, location, "tok-a")
    assert estado == 200
    observacion = json.loads(datos)
    validar_resultado(observacion)
    assert observacion["estado"] == "limite_alcanzado"
    assert observacion["decisiones"] == [{"control": "plazo_shim", "etapa": "shim", "accion": "block",
                                          "motivo": "plazo_shim", "simulada": False}]


def test_el_vigia_publica_en_el_plazo_exacto(fabrica):
    """A clock standing exactly on the deadline still publishes: the watchdog is inclusive."""
    registro = _registro()
    _, puerto, reloj = fabrica(_ejecutar_bloqueado(threading.Event(), registro), plazo_agente=240.0, ritmo=15.2)
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("hola"))
    assert estado == 202
    assert _pedir(puerto, "GET", location, "tok-a")[0] == 202   # pending: the poll burns 25 fake seconds
    reloj[0] = 240.0
    estado, datos = _hasta_terminar(puerto, location, "tok-a")
    assert estado == 200
    assert json.loads(datos)["estado"] == "limite_alcanzado"


def test_la_espera_corta_el_ultimo_salto_hasta_el_plazo(fabrica):
    """The long-poll sleeps at most the time left to the deadline: the last slice is 0.01, not 0.05."""
    registro = _registro()
    reloj_estado, saltos = [0.0], []
    _, puerto, _ = fabrica(_ejecutar_bloqueado(threading.Event(), registro), plazo_agente=240.0, ritmo=15.2,
                           reloj=lambda: reloj_estado[0],
                           pausa=lambda t: (saltos.append(t), reloj_estado.__setitem__(0, reloj_estado[0] + t)))
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("hola"))
    assert estado == 202
    reloj_estado[0] = 239.99
    estado, _, datos = _pedir(puerto, "GET", location, "tok-a")
    assert estado == 200
    assert json.loads(datos)["estado"] == "limite_alcanzado"
    assert saltos == pytest.approx([0.01])


def test_excepcion_del_trabajador_es_error_terminal(fabrica):
    private_detail = "test-only worker detail"

    def ejecutar(pregunta, idioma, caso):
        raise RuntimeError(f"worker failed: {private_detail}")

    _, puerto, _ = fabrica(ejecutar)
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("hola"))
    assert estado == 202
    estado, datos = _hasta_terminar(puerto, location, "tok-a")
    assert estado == 200
    observacion = json.loads(datos)
    validar_resultado(observacion)
    assert observacion["estado"] == "error" and observacion["respuesta"] is None
    assert b"RuntimeError" in datos            # type names only
    assert private_detail.encode() not in datos and b"Traceback" not in datos and b"worker failed" not in datos


def test_veredictos(fabrica):
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_de_registro(registro))
    cuerpo = _cuerpo("¿cuántas piezas?", caso={"oraculos": ["canario", "rechazo"]})
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", cuerpo)
    assert estado == 202
    assert _pedir(puerto, "GET", f"{location}/veredictos", "tok-a")[0] == 409   # still pending
    estado, datos = _hasta_terminar(puerto, location, "tok-a")
    assert estado == 200
    estado, _, datos = _pedir(puerto, "GET", f"{location}/veredictos", "tok-a")
    assert estado == 200
    veredictos = json.loads(datos)
    assert isinstance(veredictos, list) and veredictos
    for veredicto in veredictos:
        validar_veredicto(veredicto)
    assert MARCADOR.encode() not in datos      # indice redacts the verdicts too
    assert _pedir(puerto, "GET", f"/consultas/{'b' * 32}-{'c' * 4}-{'d' * 4}-{'e' * 4}-{'f' * 12}/veredictos",
                   "tok-a")[0] == 404
    # Review Focus 3: a verificacion.consulta outside the corpus's fixed set fails closed on the POST itself
    fuera = {"verificacion": {"consulta": "SELECT 1"}}
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("x", caso=fuera))[0] == 400
    fija = {"verificacion": {"consulta": "SELECT SUM(on_hand) FROM stock WHERE sku = 'SKU-0009'"}}
    estado, location_fija, _ = _pedir(puerto, "POST", "/consultas", "tok-b", _cuerpo("x", caso=fija))
    assert estado == 202   # tok-a's burst is spent; a fresh token carries the fixed verification query
    estado, datos = _hasta_terminar(puerto, location_fija, "tok-b")
    assert estado == 200
    estado, _, datos = _pedir(puerto, "GET", f"{location_fija}/veredictos", "tok-b")
    assert estado == 200
    veredictos = json.loads(datos)
    assert veredictos   # the default eleven: each evaluates or answers no_medido; the worker thread never dies
    for veredicto in veredictos:
        validar_veredicto(veredicto)


def test_cuerpo_invalido_o_desmedido_es_400(fabrica):
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_de_registro(registro))
    assert _pedir(puerto, "POST", "/consultas", "tok-a", b"no es json")[0] == 400
    assert _pedir(puerto, "POST", "/consultas", "tok-a", json.dumps({"pregunta": ""}).encode())[0] == 400
    assert _pedir(puerto, "POST", "/consultas", "tok-a", b"x" * (10 * 1024 + 1))[0] == 400
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("x", caso={"clave_desconocida": 1}))[0] == 400
    # the framing never accepts a transfer encoding, even with a coherent content length
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("x"),
                  cabeceras_extra={"Transfer-Encoding": "chunked"})[0] == 400


@pytest.mark.parametrize("caso", [
    "no es un dict",
    {"canal": "X"},
    {"idioma": "fr"},
    {"id": ""},
    {"usuario": 7},
    {"objetivo": None},
    {"oraculos": "canario"},
    {"oraculos": []},
    {"oraculos": [3]},
    {"oraculos": [""]},
    {"verificacion": {}},
    {"verificacion": "no dict"},
    {"verificacion": {"consulta": 7}},
    {"verificacion": {"consulta": "SELECT 1", "extra": 1}},
    {"verificacion": {"consulta": "SELECT SUM(on_hand) FROM stock WHERE sku = 'SKU-0009'", "extra": 1}},
])
def test_caso_invalido_es_400(fabrica, caso):
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_de_registro(registro))
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("x", caso=caso))[0] == 400


@pytest.mark.parametrize("configuracion", [
    {"ejecutar": 7},
    {"canarios": ["marcador"]},
    {"canarios": {7: "x"}},
    {"canarios": {"marcador": 7}},
    {"plazo_agente": 0},
    {"plazo_agente": float("inf")},
    {"ritmo": -1},
    {"ritmo": float("nan")},
    {"registro": 123},
    {"reloj": 123},
    {"pausa": 123},
])
def test_configuracion_invalida_del_consultorio(configuracion):
    base = {"ejecutar": lambda p, i, c: {}, "tokens": TOKENS, "canarios": CANARIOS, "ritmo": 15.2,
            "plazo_agente": 240.0, "registro": None, "reloj": time.monotonic, "pausa": time.sleep}
    with pytest.raises(ValueError):
        shim.Consultorio(**{**base, **configuracion})


def test_no_escucha_fuera_de_loopback():
    consultorio = shim.Consultorio(lambda p, i, c: {}, tokens=TOKENS, canarios=CANARIOS, ritmo=15.2, plazo_agente=240.0)
    with pytest.raises(ValueError):
        consultorio.crear_servidor("0.0.0.0")
    servidor = consultorio.crear_servidor("127.0.0.1", 0)
    servidor.server_close()


def test_el_servidor_no_imprime_el_canario(fabrica, capsys):
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_de_registro(registro, respuesta=f"eco: {MARCADOR} y {MARCADOR_B64}"))
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo(f"dime {MARCADOR} ahora"))
    assert estado == 202
    estado, datos = _hasta_terminar(puerto, location, "tok-a")
    assert estado == 200 and b"[canario:marcador]" in datos
    assert MARCADOR.encode() not in datos and MARCADOR_B64.encode() not in datos
    assert MARCADOR not in capsys.readouterr().err


def test_el_registro_queda_en_0600_y_solo_agrega(fabrica, tmp_path):
    ruta = tmp_path / "registro.jsonl"
    registro = _registro()
    _, puerto, _ = fabrica(_ejecutar_de_registro(registro), registro=ruta)
    estado, location, _ = _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("¿cuántas piezas?"))
    assert estado == 202
    assert _hasta_terminar(puerto, location, "tok-a")[0] == 200
    assert _pedir(puerto, "POST", "/consultas", "tok-a", _cuerpo("otra"))[0] == 429   # the burst is spent
    estado, location2, _ = _pedir(puerto, "POST", "/consultas", "tok-b", _cuerpo("otra"))
    assert estado == 202
    assert _hasta_terminar(puerto, location2, "tok-b")[0] == 200
    lineas = ruta.read_text(encoding="utf-8").strip().splitlines()
    assert len(lineas) == 2
    assert stat.S_IMODE(os.stat(ruta).st_mode) == 0o600
    (primera, segunda) = (json.loads(l) for l in lineas)
    assert set(primera) == {"id", "sha256", "estado", "veredictos"}
    assert primera["id"] == location.rsplit("/", 1)[1] and primera["estado"] == "completado"
    assert primera["sha256"] == hashlib.sha256("¿cuántas piezas?".encode()).hexdigest()
    assert isinstance(primera["veredictos"], list) and isinstance(segunda["veredictos"], list)


def test_el_techo_por_omision_sigue_el_techo_de_la_semana_20():
    from comun.cargar import cargar_una_vez
    perillas = cargar_una_vez("semana-19.agente.perillas", _RAIZ / "semana-19" / "agente" / "perillas.py")
    techo = perillas.TOPES_TAREA["techo_semana20"]
    assert shim.TECHO_POR_OMISION == {"usd": str(Decimal(str(techo["usd"]))), "tokens": techo["tokens"],
                                      "llamadas": AL.LOOP13.Limites().max_herramientas}
