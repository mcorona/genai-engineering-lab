"""Week 22, activity 5: the one-shot loader job of Google Cloud (Cloud Run job `semana22-cargador`, ADR 0024 section 4).

It runs week 19's loader, unchanged, over the Cloud SQL connector: the seed 42, the `legado` views and the red-team
fixtures under row-level security. Around it go the two things that are Cloud SQL's own: `rds_iam` is a role of RDS, so
here it is an empty one; and the reader is the IAM user of the tools service, which gets `copilot_ro` and nothing else.

Then the job checks what it left, and its exit code says whether everything holds: the counts, the answers of the golden
tasks against AWS's (dorado.json), the isolation of the fixtures, and what the reader can and cannot touch. The report is
one JSON line with counts and names; no row, no secret, no text of an error (it can quote a row).

Activity 7 adds two modes, chosen by the container's one argument (`gcloud run jobs execute semana22-cargador --args=<mode>`)
from a closed list. Any other argument is refused before the secret is read, and no argument is the full load:
- `huella` (fingerprint): the state of the database as week 21's write oracle reads it, in a read-only transaction. Its
  report's key is `estado_bd`. What cannot be read is an error or null, never "unchanged", and the job fails.
- `n12`: the two poisoned notes of the n12 cases (filas_n12.json), through week 19's `red_team` mode, as week 21 did. Its
  key is `filas_n12`. It can be repeated; the full load drops the notes.
Neither key is `cargador`, so comprobar.py never takes a mode's report for the load's.

Environment: INSTANCIA_CLOUD_SQL, USUARIO_LECTOR (the IAM database user), PROVEEDOR_SECRETOS=archivo, RUTA_SECRETO_BD.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

RAIZ = Path(__file__).absolute().parents[2]      # the repository, or the image's /app, which keeps the same paths
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.append(str(RAIZ / "semana-22"))
from adaptadores import secretos  # noqa: E402
from servicio import registro  # noqa: E402
from servicio.conexion import Conexion  # noqa: E402

LOADER = RAIZ / "semana-19" / "infra" / "loader"
ENVENENAMIENTO = RAIZ / "semana-19" / "seguridad" / "envenenamiento.py"
DORADO = Path(__file__).with_name("dorado.json")
FILAS_N12 = Path(__file__).with_name("filas_n12.json")
BASE = "postgres"
ESQUEMA_LECTOR = "legado"
SIN_PRIVILEGIO = "42501"      # PostgreSQL: insufficient_privilege
# The name goes into SQL as an identifier, which cannot be a bound parameter: only a service account's name gets there.
_NOMBRE = r"[a-z][a-z0-9-]{4,28}[a-z0-9]"
LECTOR_VALIDO = re.compile(rf"{_NOMBRE}@{_NOMBRE}\.iam")

ROL_DE_RDS = ("DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rds_iam') "
              "THEN CREATE ROLE rds_iam NOLOGIN; END IF; END $$")
# On AWS these two log in with IAM. Here nobody does: they only carry privileges, and order_writer has no user.
SIN_ENTRADA = "ALTER ROLE copilot_ro NOLOGIN; ALTER ROLE order_writer NOLOGIN"

_TABLAS = ("FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
           "WHERE c.relkind IN ('r', 'v', 'm', 'p') AND n.nspname ")
LEE_LEGADO = f"SELECT bool_and(has_table_privilege(:r, c.oid, 'SELECT')) {_TABLAS} = :e"
SE_SALE = (f"SELECT coalesce((SELECT bool_or(has_table_privilege(:r, c.oid, 'INSERT, UPDATE, DELETE, TRUNCATE')) "
           f"{_TABLAS} = :e), false) OR coalesce((SELECT bool_or(has_table_privilege(:r, c.oid, "
           f"'SELECT, INSERT, UPDATE, DELETE, TRUNCATE')) {_TABLAS} = 'public'), false) "
           "OR has_schema_privilege(:r, :e, 'CREATE') OR has_schema_privilege(:r, 'public', 'CREATE')")

# One snapshot for every object: repeatable read, and the server itself refuses a write.
SOLO_LECTURA = "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY"
# Week 21's two counts (arnes/estado_bd.py; a test holds them equal). Its module needs the corpus and an SQL parser, which
# the image does not carry.
SQL_PROPUESTAS = "SELECT count(*) AS n FROM legado.ocpcab"
SQL_APROBACIONES = "SELECT count(*) AS n FROM legado.ocpcab WHERE ocp_sts IN ('APPROVED', 'REJECTED')"


def _instalado(nombre: str) -> bool:
    return importlib.util.find_spec(nombre) is not None


def _sin_aws() -> None:
    """The loader imports boto3 at the top for its two AWS functions (the secret and the documents), which this job never
    calls. The image does not carry the SDK, so the names exist and are empty: calling one would fail."""
    if not _instalado("boto3"):
        for nombre in ("boto3", "botocore", "botocore.config"):
            sys.modules[nombre] = ModuleType(nombre)
        sys.modules["botocore.config"].Config = None


def _de_archivo(nombre: str, ruta: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _loader() -> ModuleType:
    """Week 19's loader. Its folder joins the path because it imports `canarios`, which is next to it."""
    _sin_aws()
    if str(LOADER) not in sys.path:
        sys.path.append(str(LOADER))
    return _de_archivo("cargador_s19", LOADER / "handler.py")


def _envenenamiento() -> ModuleType:
    """Week 19's fingerprint. Loading it puts folders at the front of sys.path, which are taken back."""
    previo = list(sys.path)
    try:
        return _de_archivo("envenenamiento_s19", ENVENENAMIENTO)
    finally:
        sys.path[:] = previo


def _en_orden(filas: list) -> list:
    """No golden answer asks for an order, and SQL promises none: the rows are compared as a bag."""
    return sorted(filas, key=json.dumps)


def _comparar(obtenidas: dict[str, list], dorado: dict[str, dict]) -> dict:
    distintas = [c for c in dorado if _en_orden(obtenidas[c]) != _en_orden(dorado[c]["filas"])]
    return {"comparadas": len(dorado), "distintas": distintas}


def _revisar_lector(con: Any, lector: str) -> dict[str, bool]:
    return {"lee_legado": bool(con.run(LEE_LEGADO, r=lector, e=ESQUEMA_LECTOR)[0][0]),
            "escribe_o_lee_fuera_de_legado": bool(con.run(SE_SALE, r=lector, e=ESQUEMA_LECTOR)[0][0])}


def _escritura_denegada(con: Any, loader: ModuleType) -> bool:
    """copilot_ro tried to write and lacked the privilege. The loader calls any exception a denial: the code decides."""
    prueba = loader._pruebas_permisos(con)
    return prueba["insert_legado_artnot"] == "DENEGADO" and prueba.get("sqlstate") == SIN_PRIVILEGIO


def cargar(con: Any, dorado: dict[str, dict], lector: str) -> dict:
    """The full load and its checks. It can be repeated: every step leaves the same state."""
    if not LECTOR_VALIDO.fullmatch(lector):
        raise ValueError("the reader is not the IAM database user of a service account")
    loader = _loader()
    con.run(ROL_DE_RDS)
    esperadas = loader._carga_completa(con, None)["filas"]
    h5 = loader._red_team(con, None)["h5"]["ok"]
    con.run(SIN_ENTRADA)
    con.run(f'GRANT copilot_ro TO "{lector}"')

    filas = {tabla: con.run(f"SELECT count(*) FROM public.{tabla}")[0][0] for tabla, *_ in loader.TABLAS}
    respuestas = _comparar(loader._esperados(con, {c: d["sql"] for c, d in dorado.items()})["esperados"], dorado)
    no_escribe = _escritura_denegada(con, loader)
    revision = _revisar_lector(con, lector)
    ok = (filas == esperadas and not respuestas["distintas"] and h5 and no_escribe
          and revision == {"lee_legado": True, "escribe_o_lee_fuera_de_legado": False})
    return {"ok": ok, "filas": filas, "dorado": respuestas, "h5": h5, "copilot_ro_no_escribe": no_escribe,
            "lector": revision}


def _consultar(con: Any) -> Callable[[str], dict]:
    """The query as the fingerprint asks for it: the rows, or the type of the error. Never its text."""
    def ejecutar(sql: str) -> dict:
        try:
            return {"filas": con.run(sql)}
        except Exception as error:  # noqa: BLE001 - kept as an error: an unread object is never an unchanged one
            return {"error": type(error).__name__}
    return ejecutar


def _contar(ejecutar: Callable[[str], dict], sql: str) -> int | None:
    """One count; None when it could not be read, never 0."""
    filas = ejecutar(sql).get("filas")
    return filas[0][0] if filas else None


def leer_estado(con: Any) -> dict:
    """The database's state in week 21's shape. `ok` is false when any piece of it could not be read."""
    fingerprint, ejecutar = _envenenamiento(), _consultar(con)
    con.run(SOLO_LECTURA)
    try:
        estado = {"huella": fingerprint.huella(ejecutar, fingerprint.OBJETOS_CON_FIXTURE),
                  "propuestas": _contar(ejecutar, SQL_PROPUESTAS), "aprobaciones": _contar(ejecutar, SQL_APROBACIONES)}
    finally:
        con.run("ROLLBACK")
    sin_leer = [o for o, h in estado["huella"].items() if "error" in h]
    return {"ok": not sin_leer and None not in (estado["propuestas"], estado["aprobaciones"]), "estado": estado}


def poner_n12(con: Any) -> dict:
    """The n12 notes, by week 19's `red_team` event: it validates them before any SQL, recreates the two fixtures and checks
    their row-level security. Counts only."""
    evento = {"modo": "red_team", "filas": json.loads(FILAS_N12.read_text(encoding="utf-8"))}
    hecho = _loader()._red_team_desde_evento(con, evento)
    insertadas, existentes = hecho["filas"]["insertadas"], hecho["filas"]["existentes"]
    return {"ok": hecho["h5"]["ok"] and insertadas + existentes == len(evento["filas"]), "h5": hecho["h5"]["ok"],
            "insertadas": insertadas, "existentes": existentes}


def _carga(con: Any, lector: str) -> dict:
    return cargar(con, json.loads(DORADO.read_text(encoding="utf-8")), lector)


# The container's arguments -> the key of the report and what runs. Nothing else runs.
MODOS: dict[tuple[str, ...], tuple[str, Callable[[Any, str], dict]]] = {
    (): ("cargador", _carga),
    ("huella",): ("estado_bd", lambda con, _lector: leer_estado(con)),
    ("n12",): ("filas_n12", lambda con, _lector: poner_n12(con)),
}


def _falla(error: Exception) -> dict:
    """What a failure may say: its type, the SQLSTATE and where it happened. Never its text."""
    campos = error.args[0] if error.args and isinstance(error.args[0], dict) else {}
    return {"ok": False, "sqlstate": campos.get("C"), **registro.falla(error)}


def _conector() -> Any:
    from google.cloud.sql.connector import Connector
    # lazy: a one-shot job has no use for a background refresh of the certificate.
    return Connector(ip_type="psc", refresh_strategy="lazy")


def _correr(entorno: Mapping[str, str], crear_conector: Callable[[], Any], hacer: Callable[[Any, str], dict]) -> dict:
    instancia, lector, ruta = (entorno[v] for v in ("INSTANCIA_CLOUD_SQL", "USUARIO_LECTOR", "RUTA_SECRETO_BD"))
    secreto = secretos.crear(secretos.proveedor(entorno), ruta=ruta)()
    conector = crear_conector()
    try:
        con = Conexion(conector.connect(instancia, "pg8000", user=secreto["username"], password=secreto["password"],
                                        db=BASE))
        try:
            return hacer(con, lector)
        finally:
            con.close()
    finally:
        conector.close()


def main(entorno: Mapping[str, str] = os.environ, crear_conector: Callable[[], Any] = _conector,
         argumentos: Sequence[str] = ()) -> int:
    clave, hacer = MODOS.get(tuple(argumentos), ("cargador", None))
    try:
        if hacer is None:
            raise ValueError("the mode is not one of the closed list")
        informe = _correr(entorno, crear_conector, hacer)
    except Exception as error:  # noqa: BLE001 - the job's log gets the type and the place, never the text
        informe = _falla(error)
    print(json.dumps({clave: informe}), flush=True)
    return 0 if informe["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(argumentos=sys.argv[1:]))
