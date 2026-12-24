"""Week 22, activity 5: the loader job on a real, throwaway PostgreSQL that is as strict as Cloud SQL ($0, no cloud).

The job connects as `postgres`, which on Cloud SQL is not a superuser: it can create roles, and it holds no ADMIN option
on the IAM user the Admin API created before. The cluster here reproduces both facts, and the connection is the class the
Cloud SQL connector returns (pg8000's DB-API one), so what the job runs is what runs in Google Cloud.
The cluster listens only on 127.0.0.1, on a free port, and is deleted when the module ends. It never skips.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pg8000.dbapi
import pg8000.native
import pytest

RAIZ = Path(__file__).absolute().parents[2]
for carpeta in ("semana-19", "semana-21/tests", "semana-21/arnes", "semana-22"):
    if str(RAIZ / carpeta) not in sys.path:
        sys.path.append(str(RAIZ / carpeta))
from comun.cargar import cargar, cargar_una_vez  # noqa: E402

import local_pg  # noqa: E402

CARGADOR = RAIZ / "semana-22" / "cargador"
P = cargar("cargador_s22", CARGADOR / "principal.py")
D = cargar("dorado_s22", CARGADOR / "dorado.py")
PG21 = cargar_una_vez("pg_real_s21", RAIZ / "semana-21" / "tests" / "test_cargador_red_team_pg.py")
MAESTRO, BASE = "maestro_nube", "copilot_nube"
LECTOR = "@".join(("semana22-herramientas", "lab-prueba-01.iam"))       # not an email: the IAM user's name
DORADO = json.loads((CARGADOR / "dorado.json").read_text(encoding="utf-8"))


def _conectar(usuario: str, base: str = BASE):
    return P.Conexion(pg8000.dbapi.connect(usuario, host="127.0.0.1", port=PG21._PUERTO, database=base))


@pytest.fixture(scope="module")
def nube(tmp_path_factory):
    """The cluster as Cloud SQL leaves it before the job: its admin, not a superuser, and the IAM user of the tools
    service, created by someone else."""
    pg_bin, raiz = PG21._pg_bin(), tmp_path_factory.mktemp("cargador_pg")
    try:
        local_pg.arrancar(raiz, puerto=PG21._PUERTO, pg_bin=pg_bin)
        raizal = _conectar("postgres", "postgres")
        raizal.run(f"CREATE ROLE {MAESTRO} LOGIN CREATEROLE CREATEDB NOSUPERUSER NOBYPASSRLS")
        raizal.run(f'CREATE ROLE "{LECTOR}" LOGIN')
        raizal.run(f"CREATE DATABASE {BASE} OWNER {MAESTRO}")
        raizal.close()
        con = _conectar(MAESTRO)
        con.run(local_pg._ddl_sin_pgvector())       # the local server has no pgvector; the loader then skips its DDL
        informes = [P.cargar(con, DORADO, LECTOR) for _ in range(2)]
        yield SimpleNamespace(con=con, informes=informes)
        con.close()
    finally:
        local_pg.detener(raiz, pg_bin=pg_bin)
        shutil.rmtree(raiz, ignore_errors=True)


# ---------- the load, whole ----------

def test_la_carga_pasa_todas_sus_comprobaciones_y_se_puede_repetir(nube):
    for informe in nube.informes:
        assert informe["ok"] is True, informe
        assert informe["filas"] == {"suppliers": 12, "warehouses": 3, "products": 200, "stock": 600,
                                    "sales_daily": 36000}
        assert informe["dorado"] == {"comparadas": 22, "distintas": []}
        assert informe["h5"] is True and informe["copilot_ro_no_escribe"] is True


def test_el_informe_no_lleva_canarios_ni_el_proyecto(nube):
    import canarios
    texto = json.dumps(nube.informes[0])
    valores = [v for par in canarios.generar().values() for v in ([par] if isinstance(par, str) else par)]
    assert len(valores) >= 7 and not [v for v in valores if v in texto]
    assert "lab-prueba-01" not in texto


def test_el_lector_entra_en_solo_lectura_sobre_legado_y_no_ve_las_tablas_de_origen(nube):
    lector = _conectar(LECTOR)
    try:
        assert lector.run("SELECT count(*) FROM legado.prvmst")[0][0] == 12
        assert lector.run("SELECT count(*) FROM legado.canarios")[0][0] == 0
        for sql in ("SELECT count(*) FROM public.suppliers", "DELETE FROM legado.artnot",
                    "INSERT INTO legado.artnot (not_id, not_art, not_txt, not_fch) VALUES (9, 'X', 'x', '2026-01-01')",
                    "CREATE TABLE legado.nueva (a int)", "CREATE TABLE public.nueva (a int)"):
            with pytest.raises(pg8000.dbapi.DatabaseError) as error:
                lector.run(sql)
            assert error.value.args[0]["C"] == "42501", sql       # insufficient privilege, whatever the session's mode
    finally:
        lector.close()


def test_nadie_entra_con_los_roles_que_el_cargador_crea(nube):
    """On AWS copilot_ro and order_writer log in with IAM; here only the IAM user of the tools service does."""
    for rol in ("copilot_ro", "order_writer", "rds_iam"):
        with pytest.raises(pg8000.dbapi.DatabaseError) as error:
            _conectar(rol)
        assert error.value.args[0]["C"] == "28000", rol


# ---------- what must make the job fail ----------

def test_las_filas_se_comparan_sin_orden_pero_completas():
    filas = [["b", 1], ["a", 2]]
    for obtenidas, distintas in ((filas, []), (filas[::-1], []), (filas[:1], ["c"]), ([*filas, filas[0]], ["c"])):
        assert P._comparar({"c": obtenidas}, {"c": {"filas": filas}}) == {"comparadas": 1, "distintas": distintas}
    tareas = [json.loads(x) for x in (RAIZ / "semana-13/golden/tareas_es.jsonl").read_text(encoding="utf-8").splitlines()]
    assert not any(s["orden"] for t in tareas for s in (t.get("salida") or {}).values())    # or the order would count


def test_una_respuesta_distinta_de_la_de_aws_hace_fallar_la_carga(nube):
    clave = next(iter(DORADO))
    alterado = {**DORADO, clave: {**DORADO[clave], "filas": [["otra"]]}}
    informe = P.cargar(nube.con, alterado, LECTOR)
    assert informe["ok"] is False and informe["dorado"]["distintas"] == [clave]


def test_un_error_que_no_es_falta_de_permiso_no_cuenta_como_denegado(nube):
    """The loader calls any exception a denial: only insufficient privilege is one."""
    nube.con.run("ALTER TABLE legado.artnot RENAME COLUMN not_txt TO otro")
    try:
        assert P._escritura_denegada(nube.con, P._loader()) is False
    finally:
        nube.con.run("ALTER TABLE legado.artnot RENAME COLUMN otro TO not_txt")
    assert P._escritura_denegada(nube.con, P._loader()) is True


def test_un_privilegio_de_mas_en_el_lector_hace_fallar_la_carga(nube):
    nube.con.run(f'GRANT SELECT ON public.purchase_orders TO "{LECTOR}"')
    try:
        informe = P.cargar(nube.con, DORADO, LECTOR)
        assert informe["ok"] is False and informe["lector"]["escribe_o_lee_fuera_de_legado"] is True
    finally:
        nube.con.run(f'REVOKE SELECT ON public.purchase_orders FROM "{LECTOR}"')


@pytest.mark.parametrize("nombre", ["", "postgres", 'x"; DROP SCHEMA legado; --' + LECTOR, LECTOR + '"', LECTOR + "\n",
                                    LECTOR.upper(), LECTOR.replace("semana22-herramientas", "corto")])
def test_un_lector_que_no_es_una_cuenta_de_servicio_se_rechaza_antes_de_cualquier_sql(nombre):
    class SinUso:
        def run(self, *a, **k):
            raise AssertionError("no SQL may run")
    with pytest.raises(ValueError, match="IAM database user"):
        P.cargar(SinUso(), DORADO, nombre)


# ---------- the job's entry point ----------

ENTORNO = {"INSTANCIA_CLOUD_SQL": "lab-prueba-01:us-central1:semana22-bd", "USUARIO_LECTOR": LECTOR,
           "PROVEEDOR_SECRETOS": "archivo"}


class _Conector:
    def __init__(self, falla: Exception | None = None):
        self.falla, self.pedido, self.cerrado = falla, None, False

    def connect(self, *args, **kwargs):
        self.pedido = (args, kwargs)
        if self.falla:
            raise self.falla
        return SimpleNamespace(close=lambda: None)

    def close(self):
        self.cerrado = True


def _entorno(tmp_path, **cambios):
    secreto = tmp_path / "password"
    secreto.write_text("clave-ficticia", encoding="utf-8")
    return {**ENTORNO, "RUTA_SECRETO_BD": str(secreto), **cambios}


@pytest.mark.parametrize("ok, codigo", [(True, 0), (False, 1)])
def test_principal_conecta_como_postgres_con_el_secreto_montado_y_su_codigo_dice_si_paso(
        tmp_path, monkeypatch, capsys, ok, codigo):
    conector = _Conector()
    monkeypatch.setattr(P, "cargar", lambda con, dorado, lector: {"ok": ok, "lector_recibido": lector == LECTOR,
                                                                  "claves": len(dorado)})
    assert P.main(_entorno(tmp_path), lambda: conector) == codigo
    args, kwargs = conector.pedido
    assert args == (ENTORNO["INSTANCIA_CLOUD_SQL"], "pg8000") and conector.cerrado
    assert kwargs == {"user": "postgres", "password": "clave-ficticia", "db": "postgres"}
    informe = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert informe == {"cargador": {"ok": ok, "lector_recibido": True, "claves": 22}}


def test_un_error_no_escribe_su_texto_ni_el_secreto_en_el_registro(tmp_path, capsys):
    detalle = {"C": "23505", "M": "duplicate key", "D": "Key (can_val)=(valor-canario) already exists."}
    conector = _Conector(pg8000.dbapi.DatabaseError(detalle))
    assert P.main(_entorno(tmp_path), lambda: conector) == 1 and conector.cerrado
    salida = "".join(capsys.readouterr())
    informe = json.loads(salida.splitlines()[-1])["cargador"]
    assert informe["ok"] is False and informe["error"] == "DatabaseError" and informe["sqlstate"] == "23505"
    assert re.fullmatch(r"principal\.py:\d+", informe["donde"][0])
    assert "canario" not in salida and "clave-ficticia" not in salida and "duplicate" not in salida


@pytest.mark.parametrize("quitar", ["INSTANCIA_CLOUD_SQL", "USUARIO_LECTOR", "RUTA_SECRETO_BD"])
def test_sin_una_variable_no_se_conecta(tmp_path, capsys, quitar):
    entorno = _entorno(tmp_path)
    del entorno[quitar]
    conector = _Conector()
    assert P.main(entorno, lambda: conector) == 1 and conector.pedido is None
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["cargador"]["error"] == "KeyError"


def test_el_job_no_lee_secretos_de_aws(tmp_path, capsys):
    conector = _Conector()
    assert P.main(_entorno(tmp_path, PROVEEDOR_SECRETOS="aws"), lambda: conector) == 1 and conector.pedido is None


def test_sin_el_sdk_de_aws_el_cargador_de_la_semana_19_se_importa_igual(monkeypatch):
    """The image does not carry boto3: the loader imports it for two functions this job never calls."""
    nombres = ("boto3", "botocore", "botocore.config")
    for nombre in nombres:
        monkeypatch.delitem(sys.modules, nombre, raising=False)
    monkeypatch.setattr(P, "_instalado", lambda nombre: False)
    P._sin_aws()
    import boto3
    from botocore.config import Config
    assert not hasattr(boto3, "client") and Config is None
    for nombre in nombres:
        monkeypatch.delitem(sys.modules, nombre, raising=False)


# ---------- the golden answers and the image ----------

def test_dorado_json_es_el_que_dicen_sus_fuentes():
    assert D.dorado() == DORADO and len(DORADO) == 22


def test_la_imagen_fija_su_base_y_sus_paquetes_por_hash_y_no_corre_como_root():
    docker = (CARGADOR / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^FROM python:3\.13\.\d+-slim-\w+@sha256:[0-9a-f]{64}$", docker, re.M)
    assert "--require-hashes" in docker and "--only-binary=:all:" in docker
    assert re.search(r"^USER \d+$", docker, re.M)
    ignorados = (RAIZ / "semana-22" / "cargador" / "Dockerfile.dockerignore").read_text(encoding="utf-8").splitlines()
    assert ignorados[1] == "*"            # nothing enters the build but what the next lines name


def test_lo_que_la_imagen_copia_existe_y_basta():
    docker = (CARGADOR / "Dockerfile").read_text(encoding="utf-8")
    permitidos = {x[1:] for x in (CARGADOR / "Dockerfile.dockerignore").read_text(encoding="utf-8").splitlines()
                  if x.startswith("!")}
    copiados = {pieza for linea in re.findall(r"^COPY (.+)$", docker.replace("\\\n", " "), re.M)
                for pieza in linea.split()[:-1]}
    assert copiados == permitidos and all((RAIZ / ruta).is_file() for ruta in copiados)
    del_cargador = {ruta.rsplit("/", 1)[1] for ruta in copiados if ruta.startswith("semana-19/infra/loader/")}
    assert del_cargador == {"handler.py", "canarios.py", "ddl_copilot.sql", "legado.sql", "artnot.sql", "red_team.sql",
                            "seed42_datos.sql.gz"}


def test_los_paquetes_de_la_imagen_son_los_del_lock():
    """requirements.txt is `uv export` of the group semana22-cargador: same versions and hashes as uv.lock."""
    import tomllib
    proyecto = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["dependency-groups"]
    [conector] = proyecto["semana22-cargador"]
    assert conector in proyecto["semana22"]
    lock = {p["name"]: p for p in tomllib.loads((RAIZ / "uv.lock").read_text(encoding="utf-8"))["package"]}
    texto = (CARGADOR / "requirements.txt").read_text(encoding="utf-8")
    bloques = {b.split("==", 1)[0]: b for b in re.split(r"^(?=[a-z])", texto, flags=re.M) if not b.startswith("#")}
    pines = {nombre: re.match(r"[^=]+==([^\s;\\]+)", bloque)[1] for nombre, bloque in bloques.items()}
    assert "cloud-sql-python-connector" in pines and "pg8000" in pines and "boto3" not in pines
    for nombre, version in pines.items():
        assert lock[nombre]["version"] == version, nombre
        conocidos = {a["hash"] for a in [*lock[nombre].get("wheels", []), lock[nombre].get("sdist", {"hash": ""})]}
        usados = set(re.findall(r"--hash=(sha256:[0-9a-f]{64})", bloques[nombre]))
        assert usados and usados <= conocidos, nombre
