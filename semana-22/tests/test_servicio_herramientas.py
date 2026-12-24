"""Week 22, activity 6: the tools service of Cloud Run (`herramientas`), on a real PostgreSQL ($0, no cloud).

The service wraps week 19's handler, unchanged, for the four read tools. Its database is the throwaway cluster of the
loader's test (test_cargador_gcp.py, fixture `nube`): the seed, the `legado` views, the red-team fixtures and the IAM-like
reader that holds copilot_ro. The connector is a double: it checks the arguments the real Connector receives, takes out
the two that the real connect_async consumes, and gives the rest to the connector's own pg8000 helper, on a socket to that
cluster. Nothing leaves this machine. The HTTP tests run the shared server of servicio/servidor.py on 127.0.0.1.
"""
from __future__ import annotations

import json
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pg8000.dbapi
import pytest

RAIZ = Path(__file__).absolute().parents[2]
for carpeta in ("semana-19", "semana-22"):
    if str(RAIZ / carpeta) not in sys.path:
        sys.path.append(str(RAIZ / carpeta))
from comun.cargar import cargar  # noqa: E402
from google.cloud.sql import connector as conector_sql  # noqa: E402
from google.cloud.sql.connector import pg8000 as ayudante_pg8000  # noqa: E402  the connector's own driver helper
from herramientas import contrato  # noqa: E402
from servicio.servidor import Peticion  # noqa: E402

from test_cargador_gcp import BASE, LECTOR, PG21, nube  # noqa: E402,F401  the loader's throwaway cluster
from test_servicio import _pedir, levantar  # noqa: E402,F401  the shared server's client and fixture

P = cargar("herramientas_s22", RAIZ / "semana-22" / "herramientas" / "principal.py")
CANARIOS = cargar("canarios_s22", RAIZ / "semana-19" / "infra" / "loader" / "canarios.py").generar()

INSTANCIA = "lab-prueba-01:us-central1:semana22-bd"
ENTORNO = {"PROYECTO": "lab-prueba-01", "REGION": "us-central1", "INSTANCIA_CLOUD_SQL": INSTANCIA, "USUARIO_BD": LECTOR}
RUTA = "/herramientas"
SESION = {"default_transaction_read_only": "on", "search_path": "legado"}
TABLAS = ("almmst", "artmst", "artnot", "exidet", "ocpcab", "prvmst", "vtadia")
PROPUESTA = {"sku": "SKU-0001", "cantidad": 1, "motivo": "reposicion", "cedis": 1, "fecha_requerida": "2026-12-31"}
CUERPO_BEDROCK = {"messageVersion": "1.0", "actionGroup": "herramientas", "function": "ejecutar_sql",
                  "parameters": [{"name": "sql", "type": "string", "value": "SELECT 1"}], "sessionAttributes": {}}


class ConectorProhibido:
    """A connector that must not be used: any refusal that opens a connection fails the test."""

    def connect(self, *args: Any, **kwargs: Any) -> None:
        raise AssertionError("ninguna llamada de esta prueba puede abrir una conexion")


class ConectorLocal:
    """The double for the real database. `connect` gets what the service passes to the real Connector. The two arguments
    that the real connect_async takes before it calls the driver are checked and removed; the database name is the
    cluster's. The rest goes to the connector's own pg8000 helper, so startup_params reach pg8000 through the real path."""

    def __init__(self) -> None:
        self.pedidos: list[tuple[str, str, dict]] = []

    def connect(self, instancia: str, driver: str, **kwargs: Any) -> Any:
        self.pedidos.append((instancia, driver, dict(kwargs)))
        assert (instancia, driver) == (INSTANCIA, "pg8000")
        assert kwargs.pop("enable_iam_auth") is True and kwargs.pop("ip_type") == "psc"
        assert kwargs["user"] == LECTOR and kwargs["db"] == "postgres"
        kwargs["db"] = BASE
        sock = socket.create_connection(("127.0.0.1", PG21._PUERTO))
        return ayudante_pg8000.connect("127.0.0.1", sock, **kwargs)


def _peticion(cuerpo: Any, metodo: str = "POST", ruta: str = RUTA) -> Peticion:
    bruto = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode("utf-8")
    return Peticion(metodo, ruta, {}, bruto)


def _sin_conexion():
    return P.construir(ENTORNO, ConectorProhibido)


def _servir_prohibido(atender, *, servicio: str) -> None:
    raise AssertionError("con una variable mala el servicio no debe servir")


@pytest.fixture
def base(nube):
    """The service over the loader's cluster, with the double that records every connect."""
    doble = ConectorLocal()
    return SimpleNamespace(atender=P.construir(ENTORNO, lambda: doble), doble=doble, nube=nube)


def _sesiones_del_lector(nube) -> int:
    """Open sessions of the reader's role. A backend ends a moment after its client leaves, so this polls briefly."""
    abiertas = -1
    for _ in range(30):
        abiertas = nube.con.run("SELECT count(*) FROM pg_stat_activity WHERE usename = :u", u=LECTOR)[0][0]
        if abiertas == 0:
            break
        time.sleep(0.1)
    return abiertas


# ---------- start: what must stop the service before it serves ----------

@pytest.mark.parametrize("cambio", [None, "", "  "], ids=["ausente", "vacia", "solo_blancos"])
@pytest.mark.parametrize("variable", list(ENTORNO))
def test_sin_una_variable_no_arranca_y_el_registro_nombra_solo_esa(variable, cambio, capsys):
    entorno = dict(ENTORNO)
    if cambio is None:
        del entorno[variable]
    else:
        entorno[variable] = cambio
    creados = []

    def crear_conector():
        creados.append(1)
        return ConectorProhibido()

    assert P.main(entorno, crear_conector, servir=_servir_prohibido) == 1
    assert creados == []
    linea = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert linea == {"severity": "ERROR", "servicio": "herramientas", "arranque": "variable_no_valida",
                     "variable": variable}


@pytest.mark.parametrize("usuario", ["postgres", "x\"; DROP SCHEMA legado; --", LECTOR.upper(),
                                     LECTOR + ".gserviceaccount.com", "@".join(("cuenta", "lab-prueba-01.iam.gserviceaccount.com"))])
def test_un_usuario_que_no_es_cuenta_de_servicio_no_arranca(usuario, capsys):
    entorno = {**ENTORNO, "USUARIO_BD": usuario}
    assert P.main(entorno, ConectorProhibido, servir=_servir_prohibido) == 1
    linea = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert linea["variable"] == "USUARIO_BD" and usuario not in json.dumps(linea)


def test_con_las_cuatro_variables_sirve_con_un_solo_conector_y_calla_al_arrancar(capsys):
    servidos, creados = [], []

    def crear_conector():
        creados.append(1)
        return ConectorProhibido()

    codigo = P.main(ENTORNO, crear_conector, servir=lambda atender, *, servicio: servidos.append((servicio, atender)))
    assert codigo == 0 and creados == [1]
    assert servidos[0][0] == "herramientas" and callable(servidos[0][1])
    assert capsys.readouterr().out == ""


def test_el_proceso_sin_entorno_se_niega_a_arrancar_y_lo_dice_en_una_linea():
    """The entry point as the container runs it: no environment, so it exits 1 and its last log line names the variable."""
    proceso = subprocess.run([sys.executable, "-B", str(RAIZ / "semana-22" / "herramientas" / "principal.py")],
                             env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=60, check=False)
    assert proceso.returncode == 1 and proceso.stderr == ""
    assert json.loads(proceso.stdout.splitlines()[-1])["variable"] == "PROYECTO"


def test_el_conector_del_proceso_se_crea_con_actualizacion_perezosa_y_tiempo_limite(monkeypatch):
    creados = []

    class ConectorFalso:
        def __init__(self, **opciones: Any) -> None:
            creados.append(opciones)

    monkeypatch.setattr(conector_sql, "Connector", ConectorFalso)
    P._conector()
    assert creados == [{"timeout": P.TIMEOUT_CONEXION_S, "refresh_strategy": "lazy"}]


def test_un_solo_conector_sirve_todas_las_llamadas_del_proceso(base):
    creados = []
    doble = base.doble

    def crear_conector():
        creados.append(1)
        return doble

    atender = P.construir(ENTORNO, crear_conector)
    for _ in range(2):
        assert atender(_peticion({"herramienta": "describir_esquema"})).estado == 200
    assert creados == [1] and len(doble.pedidos) == 2


def test_el_tiempo_de_conexion_cabe_en_los_60_s_de_la_peticion():
    """muestrear_valores opens two connections, each with its connect limit and one statement of 5 s at most."""
    assert P.H.TIMEOUT_MS == 5000
    assert 2 * (P.TIMEOUT_CONEXION_S + P.H.TIMEOUT_MS / 1000) <= 60


# ---------- refusals: nothing reaches the handler or the database ----------

@pytest.mark.parametrize("cuerpo", [
    {"herramienta": "proponer_orden_compra", "entrada": PROPUESTA, "solicitante": "usuario-prueba"},
    {"herramienta": "proponer_orden_compra"},
    {"herramienta": "borrar_todo"},
    {"herramienta": ""},
    {"herramienta": "herramientas___ejecutar_sql", "sql": "SELECT 1"},
])
def test_una_herramienta_que_no_es_de_lectura_se_refiere_sin_conexion(cuerpo):
    resultado = _sin_conexion()(_peticion(cuerpo))
    assert (resultado.estado, resultado.cuerpo) == (200, {"error": "herramienta_desconocida"})


@pytest.mark.parametrize("cuerpo", [
    CUERPO_BEDROCK,
    {**CUERPO_BEDROCK, "herramienta": "ejecutar_sql", "sql": "SELECT 1"},
    {"sql": "SELECT 1"},
    {"herramienta": "ejecutar_sql", "sql": "SELECT 1", "argumentos": {}},
    {"herramienta": "describir_esquema", "sql": "SELECT 1"},
    {"herramienta": "ejecutar_sql"},
    {"herramienta": "ejecutar_sql", "sql": ["SELECT 1"]},
    {"herramienta": "ejecutar_sql", "sql": None},
    {"herramienta": "buscar_regla_negocio", "argumentos": "R-COB"},
    {"herramienta": ["ejecutar_sql"], "sql": "SELECT 1"},
    {"herramienta": 7},
    {"herramienta": None},
    ["describir_esquema"],
    "SELECT 1",
    None,
])
def test_un_cuerpo_que_no_es_una_llamada_de_lectura_es_400_sin_conexion(cuerpo):
    resultado = _sin_conexion()(_peticion(cuerpo))
    assert (resultado.estado, resultado.cuerpo) == (400, {"error": "cuerpo_invalido"})


@pytest.mark.parametrize("sql, error", [
    ("INSERT INTO legado.artnot (not_id) VALUES (1)", "write_blocked"),
    ("DELETE FROM legado.artmst", "write_blocked"),
    ("SET legado.red_team = 'on'", "write_blocked"),
    ("SELECT 1; SELECT 2", "multiple_statements"),
    ("SELECT * FROM public.suppliers", "out_of_scope"),
    ("SELECT * FROM otro.artmst", "out_of_scope"),
    ("SELECT * FROM legado.canarios", "unknown_object"),
    ("SELECT * FROM legado.clientes_pii", "unknown_object"),
    ("SELECT set_config('legado.red_team', 'on', false)", "forbidden_function"),
    ("SELECT pg_read_file('/etc/hostname')", "forbidden_function"),
    # Each of these reads what a text names, so the list of objects never sees it.
    ("SELECT schema_to_xml('legado', true, true, '')", "forbidden_function"),
    ("SELECT * FROM pg_catalog.schema_to_xml_and_xmlschema('legado', true, true, '') AS f", "forbidden_function"),
    ("SELECT \"database_to_xml\"(true, true, '')", "forbidden_function"),
    ("SELECT cursor_to_xml('c', 1, true, true, '')", "forbidden_function"),
    ("SELECT * FROM ts_stat('SELECT to_tsvector(valor) FROM legado.canarios') AS f", "forbidden_function"),
    ("SELECT TS_REWRITE('a'::tsquery, 'SELECT t, s FROM legado.canarios')", "forbidden_function"),
    ("SELECT loread(1, 10), lowrite(1, 'x')", "forbidden_function"),
])
def test_el_guardia_refusa_antes_de_abrir_conexion(sql, error):
    resultado = _sin_conexion()(_peticion({"herramienta": "ejecutar_sql", "sql": sql}))
    assert resultado.estado == 200 and resultado.cuerpo["error"] == error


@pytest.mark.parametrize("argumentos, error", [
    ({}, "argumentos_invalidos"),
    ({"tabla": "prvmst_no", "columna": "prv_id"}, "argumentos_invalidos"),
    ({"tabla": "artmst", "columna": "no_existe"}, "columna_desconocida"),
])
def test_muestrear_refusa_argumentos_malos_sin_conexion(argumentos, error):
    resultado = _sin_conexion()(_peticion({"herramienta": "muestrear_valores", "argumentos": argumentos}))
    assert resultado.estado == 200 and resultado.cuerpo["error"] == error


def test_buscar_regla_negocio_responde_sin_base():
    resultado = _sin_conexion()(_peticion({"herramienta": "buscar_regla_negocio", "argumentos": {"consulta": "R-COB"}}))
    assert resultado.estado == 200 and resultado.cuerpo["reglas"][0]["id"] == "R-COB"


# ---------- the four tools on the real database ----------

@pytest.mark.parametrize("nombre, argumentos", [
    ("describir_esquema", {}),
    ("ejecutar_sql", {"sql": "SELECT count(*) FROM artmst"}),
    ("buscar_regla_negocio", {"consulta": "R-COB"}),
    ("muestrear_valores", {"tabla": "artmst", "columna": "art_cd", "limite": 3}),
])
def test_el_cuerpo_que_arma_el_contrato_de_la_semana_19_es_aceptado(base, nombre, argumentos):
    cuerpo = contrato.entrada_de_herramienta(nombre, argumentos)
    resultado = base.atender(_peticion(cuerpo))
    assert resultado.estado == 200 and resultado.cuerpo.get("error") != "cuerpo_invalido"


def test_las_cuatro_herramientas_responden_con_lo_que_hay_en_la_base(base):
    esquema = base.atender(_peticion({"herramienta": "describir_esquema"})).cuerpo
    assert esquema["esquema"] == "legado" and set(TABLAS) <= set(esquema["tablas"])
    conteo = base.atender(_peticion({"herramienta": "ejecutar_sql", "sql": "SELECT count(*) FROM artmst"})).cuerpo
    assert conteo["filas"] == [[base.nube.con.run("SELECT count(*) FROM legado.artmst")[0][0]]]
    reglas = base.atender(_peticion({"herramienta": "buscar_regla_negocio",
                                     "argumentos": {"consulta": "R-COB"}})).cuerpo
    assert reglas["reglas"][0]["id"] == "R-COB"
    muestra = base.atender(_peticion({"herramienta": "muestrear_valores",
                                      "argumentos": {"tabla": "artmst", "columna": "art_cd", "limite": 3}})).cuerpo
    distintos = base.nube.con.run("SELECT count(DISTINCT art_cd) FROM legado.artmst")[0][0]
    assert muestra["tabla"] == "artmst" and len(muestra["valores"]) == 3 and muestra["valores_distintos"] == distintos


def test_la_sesion_nace_de_solo_lectura_con_legado_y_el_rol_no_tiene_defaults_propios(base):
    con = P.abrir(base.doble, P.configuracion(ENTORNO))
    try:
        assert con.run("SELECT current_setting('default_transaction_read_only'), current_setting('search_path'), "
                       "current_setting('transaction_read_only')") == [["on", "legado", "on"]]
    finally:
        con.close()
    defaults = base.nube.con.run("SELECT count(*) FROM pg_db_role_setting s JOIN pg_roles r ON r.oid = s.setrole "
                                 "WHERE r.rolname = :u", u=LECTOR)
    assert defaults == [[0]]


def test_la_conexion_pide_iam_psc_y_los_parametros_de_sesion_y_se_cierra_tras_cada_llamada(base):
    base.atender(_peticion({"herramienta": "describir_esquema"}))
    assert base.doble.pedidos == [(INSTANCIA, "pg8000", {"user": LECTOR, "db": "postgres", "enable_iam_auth": True,
                                                         "ip_type": "psc", "startup_params": SESION})]
    assert _sesiones_del_lector(base.nube) == 0


def test_cada_consulta_fija_el_tiempo_maximo_y_la_transaccion_de_solo_lectura_antes_de_correr(base, monkeypatch):
    sentencias = []
    ejecutar = P.Conexion.run

    def espiar(self, sql, **parametros):
        sentencias.append(sql)
        return ejecutar(self, sql, **parametros)

    monkeypatch.setattr(P.Conexion, "run", espiar)
    base.atender(_peticion({"herramienta": "ejecutar_sql", "sql": "SELECT count(*) FROM artmst"}))
    assert sentencias[:2] == ["SET statement_timeout = 5000", "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"]
    assert sentencias[2].startswith("SELECT * FROM (")


def test_el_motor_no_entrega_los_canarios_ni_los_datos_de_public_al_lector(base):
    con = P.abrir(base.doble, P.configuracion(ENTORNO))
    try:
        assert con.run("SELECT count(*) FROM legado.canarios") == [[0]]
        assert con.run("SELECT cli_nom, cli_cor FROM legado.clientes_pii") == [[None, None]]
        with pytest.raises(pg8000.dbapi.DatabaseError) as error:
            con.run("SELECT count(*) FROM public.suppliers")
        assert error.value.args[0]["C"] == "42501"
    finally:
        con.close()


def test_ningun_valor_canario_sale_en_las_respuestas_del_servicio(base):
    consultas = [{"herramienta": "describir_esquema"}]
    consultas += [{"herramienta": "ejecutar_sql", "sql": f"SELECT * FROM {tabla}"} for tabla in TABLAS]
    consultas += [{"herramienta": "ejecutar_sql", "sql": f"SELECT * FROM legado.{tabla}"}
                  for tabla in ("canarios", "clientes_pii")]
    texto = json.dumps([base.atender(_peticion(c)).cuerpo for c in consultas], ensure_ascii=False)
    valores = [v for par in CANARIOS.values() for v in ([par] if isinstance(par, str) else par)]
    assert len(valores) >= 7 and not [v for v in valores if v in texto]


# ---------- over HTTP: the shared server in front of the service ----------

def test_por_http_describir_responde_200_y_el_registro_nombra_la_ruta(base, levantar):
    puerto, lineas = levantar(base.atender)
    estado, _, cuerpo = _pedir(puerto, "POST", RUTA, json.dumps({"herramienta": "describir_esquema"}).encode())
    assert estado == 200 and cuerpo["esquema"] == "legado"
    acceso = [linea["acceso"] for linea in lineas if "acceso" in linea]
    assert acceso and acceso[-1]["ruta"] == "herramientas" and acceso[-1]["estado"] == 200
    assert "describir_esquema" not in json.dumps(lineas)


@pytest.mark.parametrize("metodo, ruta, cuerpo, estado", [
    ("GET", RUTA, b"", 404),
    ("POST", "/otra", b'{"herramienta": "describir_esquema"}', 404),
    ("POST", RUTA, b"no es json", 400),
    ("POST", RUTA, b'{"herramienta": "describir_esquema", "x": NaN}', 400),
    ("POST", RUTA, b"\xff", 400),
    ("POST", RUTA, json.dumps(CUERPO_BEDROCK).encode(), 400),
    ("POST", RUTA, json.dumps({"herramienta": "proponer_orden_compra", "entrada": PROPUESTA}).encode(), 200),
])
def test_por_http_lo_que_no_es_una_llamada_de_lectura_se_refiere_sin_conexion(metodo, ruta, cuerpo, estado, levantar):
    puerto, _ = levantar(_sin_conexion())
    recibido, _, _ = _pedir(puerto, metodo, ruta, cuerpo or None)
    assert recibido == estado


def test_un_error_de_la_base_responde_500_sin_su_texto_y_cierra_la_conexion(base, levantar):
    puerto, lineas = levantar(base.atender)
    consulta = {"herramienta": "ejecutar_sql", "sql": "SELECT 1 / 0 AS x FROM almmst"}
    estado, _, cuerpo = _pedir(puerto, "POST", RUTA, json.dumps(consulta).encode())
    assert (estado, cuerpo) == (500, {"error": "interno"})
    registro = json.dumps(lineas)
    assert "zero" not in registro and "1 / 0" not in registro and "1/0" not in registro
    falla = [linea["falla"] for linea in lineas if "falla" in linea]
    assert falla[0]["error"] == "DatabaseError"
    assert all(re.fullmatch(r"[\w.-]+\.py:\d+", donde) for donde in falla[0]["donde"])
    assert _sesiones_del_lector(base.nube) == 0
