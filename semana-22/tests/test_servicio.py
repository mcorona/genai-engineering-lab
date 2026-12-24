"""Week 22, activity 6: what the three Cloud Run services share ($0, no cloud).

The HTTP server is a real one on 127.0.0.1: a body over the limit, without a length or slower than the timeout never
reaches the service; an unexpected error answers 500 with no detail; and the log says the type and the place of a failure
and one access line per request, never a body, a header or a path that a client chose.
"""
from __future__ import annotations

import datetime
import http.client
import json
import socket
import sys
import threading
import time
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))

from adaptadores import https  # noqa: E402
from servicio import guardia, registro, servidor  # noqa: E402
from servicio.servidor import Peticion, Respuesta  # noqa: E402

SECRETO = "pregunta-que-no-debe-salir"


def test_ampliar_la_guardia_dos_veces_agrega_cada_funcion_una_vez():
    sql_lectura = SimpleNamespace(FORBIDDEN_FUNCS=("dblink", "ts_stat"))
    guardia.ampliar(sql_lectura)
    guardia.ampliar(sql_lectura)
    assert sql_lectura.FORBIDDEN_FUNCS[:2] == ("dblink", "ts_stat")
    assert sorted(sql_lectura.FORBIDDEN_FUNCS) == sorted({"dblink", *guardia.FUNCIONES_QUE_LEEN_UN_TEXTO})


@pytest.fixture
def levantar():
    abiertos = []

    def _levantar(atender, **opciones):
        lineas: list[dict] = []
        opciones = {"escribir": lineas.append, **opciones}
        s = servidor.crear(atender, servicio="prueba", puerto=0, direccion="127.0.0.1", **opciones)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        abiertos.append(s)
        return s.server_address[1], lineas
    yield _levantar
    for s in abiertos:
        s.shutdown()
        s.server_close()


def _pedir(puerto, metodo="POST", ruta="/", cuerpo=None, cabeceras=None):
    con = http.client.HTTPConnection("127.0.0.1", puerto, timeout=5)
    try:
        con.request(metodo, ruta, body=cuerpo, headers=cabeceras or {})
        r = con.getresponse()
        return r.status, dict(r.getheaders()), json.loads(r.read() or b"null")
    finally:
        con.close()


# ---------- the server ----------

def test_entrega_la_peticion_y_devuelve_la_respuesta_en_json(levantar):
    vistas = []

    def atender(p: Peticion) -> Respuesta:
        vistas.append(p)
        return Respuesta(202, {"año": "ñ"}, ruta="POST /x")
    puerto, lineas = levantar(atender)
    estado, cabeceras, cuerpo = _pedir(puerto, ruta="/x?a=1", cuerpo=b'{"a": 1}', cabeceras={"X-Dato": "v"})
    assert (estado, cuerpo) == (202, {"año": "ñ"})
    assert cabeceras["Content-Type"] == "application/json" and cabeceras["Cache-Control"] == "no-store"
    assert cabeceras["X-Content-Type-Options"] == "nosniff" and "Python" not in cabeceras.get("Server", "")
    [p] = vistas
    assert (p.metodo, p.ruta, p.cuerpo) == ("POST", "/x", b'{"a": 1}') and p.cabeceras["x-dato"] == "v"
    [linea] = lineas
    assert linea["acceso"]["ruta"] == "POST /x" and linea["acceso"]["estado"] == 202 and linea["servicio"] == "prueba"
    assert set(linea["acceso"]) == {"ruta", "estado", "ms"}


def test_la_linea_de_acceso_se_escribe_antes_de_contestar(levantar):
    """Cloud Run gives CPU only while a request is open: a line written after the answer can be lost."""
    lineas = []

    def lenta(linea):
        time.sleep(0.2)
        lineas.append(linea)
    puerto, _ = levantar(lambda p: Respuesta(200, {}), escribir=lenta)
    assert _pedir(puerto, "GET")[0] == 200 and len(lineas) == 1


def test_la_linea_de_acceso_mide_lo_que_tarda_el_servicio(levantar):
    puerto, lineas = levantar(lambda p: time.sleep(0.05) or Respuesta(200, {}))
    _pedir(puerto, "GET")
    assert isinstance(lineas[0]["acceso"]["ms"], int) and 50 <= lineas[0]["acceso"]["ms"] < 5000


def test_un_cuerpo_que_no_se_puede_escribir_en_json_es_un_500_y_asi_queda_en_el_registro(levantar):
    """A SELECT can return an interval: the caller got a closed connection and the log said 200."""
    puerto, lineas = levantar(lambda p: Respuesta(200, {"filas": [[datetime.timedelta(days=1)]]}))
    estado, _, cuerpo = _pedir(puerto, "GET", "/")
    assert (estado, cuerpo) == (500, {"error": "interno"})
    assert lineas[0]["falla"]["error"] == "TypeError" and lineas[1]["acceso"]["estado"] == 500


def test_un_get_sin_cuerpo_llega_vacio_y_otro_metodo_no_llega(levantar):
    vistas = []
    puerto, _ = levantar(lambda p: vistas.append(p) or Respuesta(200, {}))
    assert _pedir(puerto, "GET", "/y")[0] == 200 and vistas[0].cuerpo == b""
    estado, cabeceras, cuerpo = _pedir(puerto, "PUT", f"/{SECRETO}", cuerpo=b"{}")
    assert (estado, cuerpo) == (501, {"error": "peticion_invalida"}) and len(vistas) == 1
    assert cabeceras["Content-Type"] == "application/json"


@pytest.mark.parametrize("cabeceras,cuerpo,estado", [
    ({"Content-Length": "65537"}, None, 413),
    ({"Content-Length": "-1"}, None, 400),
    ({"Content-Length": "x"}, None, 400),
    ({"Content-Length": "9" * 5000}, None, 400),
    ({"Transfer-Encoding": "chunked"}, None, 411),
])
def test_un_cuerpo_sin_largo_valido_o_demasiado_grande_no_llega_al_servicio(levantar, cabeceras, cuerpo, estado):
    vistas = []
    puerto, lineas = levantar(lambda p: vistas.append(p) or Respuesta(200, {}))
    con = http.client.HTTPConnection("127.0.0.1", puerto, timeout=5)
    con.putrequest("POST", "/")
    for nombre, valor in cabeceras.items():
        con.putheader(nombre, valor)
    con.endheaders()
    assert con.getresponse().status == estado and vistas == []
    con.close()
    assert lineas[-1]["acceso"]["estado"] == estado


@pytest.mark.parametrize("primera", ["POST / HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n",
                                     "POST / HTTP/1.1\r\nHost: x\r\nContent-Length: 65537\r\n\r\n",
                                     "PUT / HTTP/1.1\r\nHost: x\r\nContent-Length: 40\r\n\r\n"])
def test_lo_que_sigue_a_una_peticion_rechazada_no_se_lee_como_otra_peticion(levantar, primera):
    """Its body was not read: on the same connection it would pass for a request that nobody in front checked."""
    vistas = []
    puerto, _ = levantar(lambda p: vistas.append(p) or Respuesta(200, {}))
    with socket.create_connection(("127.0.0.1", puerto), timeout=5) as s:
        s.sendall(f"{primera}GET /colada HTTP/1.1\r\nHost: x\r\n\r\n".encode())
        recibido = b""
        try:
            while parte := s.recv(4096):
                recibido += parte
        except ConnectionResetError:             # the server closed with bytes unread
            pass
    assert vistas == [] and recibido.count(b"HTTP/1.1 ") <= 1


def test_un_encabezado_repetido_llega_entero_y_no_solo_el_ultimo(levantar):
    """Whoever checked the request in front may have read the other one: two tokens must not pass for one."""
    vistas = []
    puerto, _ = levantar(lambda p: vistas.append(p) or Respuesta(200, {}))
    with socket.create_connection(("127.0.0.1", puerto), timeout=5) as s:
        s.sendall(b"GET / HTTP/1.1\r\nHost: x\r\nX-Dato: uno\r\nx-dato: dos\r\nConnection: close\r\n\r\n")
        assert s.recv(4096).startswith(b"HTTP/1.1 200")
    assert vistas[0].cabeceras["x-dato"] == "uno, dos"


def test_dos_largos_distintos_no_llegan_al_servicio(levantar):
    vistas = []
    puerto, _ = levantar(lambda p: vistas.append(p) or Respuesta(200, {}))
    with socket.create_connection(("127.0.0.1", puerto), timeout=5) as s:
        s.sendall(b"POST / HTTP/1.1\r\nHost: x\r\nContent-Length: 40\r\nContent-Length: 0\r\n\r\n")
        assert s.recv(4096).startswith(b"HTTP/1.1 400") and vistas == []


def test_un_cuerpo_justo_en_el_limite_entra(levantar):
    puerto, _ = levantar(lambda p: Respuesta(200, {"n": len(p.cuerpo)}))
    assert _pedir(puerto, cuerpo=b"x" * servidor.MAX_CUERPO)[2] == {"n": servidor.MAX_CUERPO}


def test_un_cliente_que_no_termina_su_cuerpo_se_corta(levantar):
    vistas = []
    puerto, _ = levantar(lambda p: vistas.append(p) or Respuesta(200, {}), espera_s=0.2)
    with socket.create_connection(("127.0.0.1", puerto), timeout=5) as s:
        s.sendall(b"POST / HTTP/1.1\r\nHost: x\r\nContent-Length: 10\r\n\r\nabc")
        assert s.recv(1024) == b"" and vistas == []


def test_un_error_inesperado_contesta_500_sin_detalle_y_el_registro_no_lleva_su_texto(levantar):
    def atender(p):
        raise RuntimeError(SECRETO)
    puerto, lineas = levantar(atender)
    estado, _, cuerpo = _pedir(puerto, ruta=f"/{SECRETO}", cuerpo=b"{}")
    assert (estado, cuerpo) == (500, {"error": "interno"})
    assert SECRETO not in json.dumps(lineas)
    [falla] = [x for x in lineas if "falla" in x]
    assert falla["severity"] == "ERROR" and falla["falla"]["error"] == "RuntimeError"
    assert any(d.startswith("test_servicio.py:") for d in falla["falla"]["donde"])


def test_una_ruta_que_el_servicio_no_nombra_se_registra_sin_copiarla(levantar):
    puerto, lineas = levantar(lambda p: Respuesta(404, {"error": "ruta_desconocida"}))
    _pedir(puerto, ruta=f"/{SECRETO}", cuerpo=b"{}")
    assert lineas[-1]["acceso"]["ruta"] == "otra" and SECRETO not in json.dumps(lineas)


# ---------- the log ----------

def test_la_falla_dice_el_tipo_y_el_lugar_y_nunca_el_texto():
    try:
        json.loads(SECRETO)
    except ValueError as error:
        dicho = registro.falla(error)
    assert dicho["error"] == "JSONDecodeError" and SECRETO not in json.dumps(dicho)
    assert dicho["donde"][0].startswith("test_servicio.py:") and all("/" not in d for d in dicho["donde"])


def test_cada_linea_del_registro_es_un_json(capsys):
    registro.escribir({"a": "ñ\n"})
    [linea] = capsys.readouterr().out.splitlines()
    assert json.loads(linea) == {"a": "ñ\n"}


def test_cada_linea_sale_en_cuanto_se_escribe(monkeypatch):
    """Held in a buffer, the last lines of an instance would never reach Cloud Logging."""
    import io
    crudo = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BufferedWriter(crudo), write_through=False))
    registro.escribir({"a": 1})
    assert json.loads(crudo.getvalue()) == {"a": 1}


def test_el_cuerpo_json_se_lee_como_objeto_o_no_se_lee():
    assert registro.objeto_json(b'{"a": 1}') == {"a": 1}
    for malo in (b"", b"[]", b"3", b"{", b"\xff", b'{"a": NaN}'):
        assert registro.objeto_json(malo) is None, malo


# ---------- the HTTPS client ----------

class _Respuesta:
    def __init__(self, estado, cuerpo):
        self.status, self._cuerpo = estado, cuerpo

    def read(self, n=-1):
        return self._cuerpo if n < 0 else self._cuerpo[:n]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class _Abridor:
    def __init__(self, resultado):
        self.resultado, self.pedido, self.espera = resultado, None, None

    def open(self, pedido, timeout):
        self.pedido, self.espera = pedido, timeout
        if isinstance(self.resultado, Exception):
            raise self.resultado
        return self.resultado


def test_el_cliente_solo_habla_https_y_no_sigue_redirecciones():
    with pytest.raises(ValueError):
        https.post("http://ejemplo.test/", b"{}", {}, 1.0)
    assert https._SinRedireccion().redirect_request(None, None, 307, "", {}, "https://otro.test/") is None


def test_el_cliente_devuelve_estado_y_cuerpo_tambien_en_un_error(monkeypatch):
    import io
    abridor = _Abridor(_Respuesta(200, b'{"a": 1}'))
    monkeypatch.setattr(https.urllib.request, "build_opener", lambda *_: abridor)
    assert https.post("https://a.test/", b"{}", {"X": "y"}, 7.0) == (200, b'{"a": 1}')
    assert abridor.espera == 7.0 and abridor.pedido.get_method() == "POST" and abridor.pedido.data == b"{}"
    abridor.resultado = urllib.error.HTTPError("https://a.test/", 403, "no", {}, io.BytesIO(b"negado"))
    assert https.post("https://a.test/", b"{}", {}, 1.0) == (403, b"negado")


def test_una_respuesta_mas_grande_que_el_limite_es_un_error(monkeypatch):
    abridor = _Abridor(_Respuesta(200, b"x" * 11))
    monkeypatch.setattr(https.urllib.request, "build_opener", lambda *_: abridor)
    assert https.post("https://a.test/", b"", {}, 1.0, max_bytes=11)[1] == b"x" * 11
    with pytest.raises(ValueError, match="too large"):
        https.post("https://a.test/", b"", {}, 1.0, max_bytes=10)
