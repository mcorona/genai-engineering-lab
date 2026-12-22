"""Week 21, activity 3: the throwaway PostgreSQL provisioner (local_pg).

One disposable cluster per run: initdb + pg_ctl on a data dir under `raiz`, listening only on 127.0.0.1 at
`puerto` (55432 by default, and 5432 — the lab database — is refused). The cluster is loaded with the copilot
schema (without its pgvector lines: the local server has no extension), the seed-42 rows and the red-team fixtures,
reusing the week 19 loader's own steps. Everything this process starts here is stopped with `detener`.

Hard rules: subprocess calls use argument arrays, never a shell; the listen address is 127.0.0.1; payload text
only ever rides as a bound parameter; the canary values never print (the loader's progress lines are counts only).
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

_RAIZ = Path(__file__).absolute().parents[2]
_CARGADOR = _RAIZ / "semana-19" / "infra" / "loader"
_S13_HERRAMIENTAS = _RAIZ / "semana-13" / "herramientas"
_GOLDEN = _RAIZ / "semana-13" / "golden" / "reglas_negocio.json"

from colocacion import posicion_de, sku_de  # noqa: E402

_subproceso = subprocess.run   # the seam the tests inject; production calls carry argument arrays and timeouts

PUERTO_POR_OMISION = 55432
PUERTO_DEL_LABORATORIO = 5432
_MAXIMO_PUERTO = 65535
_PLAZO_INITDB = 120.0
_PLAZO_CTL = 120.0
# Every pg subprocess runs quietly: captured output, decoded text, never a shell.
_OPCIONES_SUBPROCESO = {"capture_output": True, "text": True}


def _dir_datos(raiz: Path) -> Path:
    """The cluster's data dir: the resolved raiz plus pg/. Resolution first, so hostile `..` parts never escape
    the caller's directory."""
    if not isinstance(raiz, Path):
        raise TypeError("raiz must be a Path")
    return raiz.resolve() / "pg"


def _binario(pg_bin: Path | None) -> dict[str, str]:
    """{herramienta: ruta} for initdb, pg_ctl and pg_isready: from `pg_bin`, or found on PATH."""
    herramientas = ("initdb", "pg_ctl", "pg_isready")
    if pg_bin is None:
        return {h: shutil.which(h) or "" for h in herramientas} or {}
    if not isinstance(pg_bin, Path):
        raise TypeError("pg_bin must be a Path or None")
    rutas = {h: pg_bin / h for h in herramientas}
    if not all(p.is_file() for p in rutas.values()):
        raise FileNotFoundError("pg_bin must contain initdb, pg_ctl and pg_isready")
    return {h: str(p) for h, p in rutas.items()}


def _validar_puerto(puerto) -> None:
    if type(puerto) is not int or puerto < 1 or puerto > _MAXIMO_PUERTO:
        raise ValueError(f"port must be an integer from 1 to {_MAXIMO_PUERTO}")
    if puerto == PUERTO_DEL_LABORATORIO:
        raise ValueError("port 5432 is reserved for the lab database; the provisioner will not use it")


def _estado(datos: Path, binario: dict[str, str]) -> str:
    """corriendo, detenido or sin_datos, from pg_ctl status; other exits raise."""
    opciones = dict(_OPCIONES_SUBPROCESO, timeout=_PLAZO_CTL)
    hecho = _subproceso([binario["pg_ctl"], "-D", str(datos), "status"], **opciones)
    if hecho.returncode == 0:
        return "corriendo"
    if hecho.returncode == 3:
        return "detenido"
    if hecho.returncode == 4:
        return "sin_datos"
    raise RuntimeError(f"pg_ctl status failed with exit code {hecho.returncode}")


def _pg8000(vendido):
    if vendido is not None:
        return vendido
    if str(_CARGADOR / "vendor") not in sys.path:
        sys.path.insert(0, str(_CARGADOR / "vendor"))   # the pinned pg8000 and scramp the loader packs
    import pg8000.native as pg
    return pg


def _conectar_postgres(puerto: int, pg):
    return pg.Connection("postgres", host="127.0.0.1", port=puerto, database="postgres")


def _conectar_copilot_ro(puerto: int, pg):
    return pg.Connection("copilot_ro", host="127.0.0.1", port=puerto, database="postgres")


def _cargador():
    """The week 19 loader under a private name (its module-level boto3 import is fine in this environment; its
    AWS-only functions are never called). The loader's own dir joins sys.path so its bare `import canarios` finds
    the module next to it."""
    nombre = "cargador_semana19_local"
    if nombre not in sys.modules:
        if str(_CARGADOR) not in sys.path:
            sys.path.insert(0, str(_CARGADOR))
        spec = importlib.util.spec_from_file_location(nombre, _CARGADOR / "handler.py")
        modulo = importlib.util.module_from_spec(spec)
        sys.modules[nombre] = modulo
        spec.loader.exec_module(modulo)
    return sys.modules[nombre]


_LINEA_EXTENSION = "CREATE EXTENSION IF NOT EXISTS vector;"
_LINEA_INDICE = "CREATE INDEX ON doc_chunks USING hnsw (embedding vector_cosine_ops);"
_PATRON_EMBEDDING = re.compile(r"\s*embedding\s+vector\(1024\),?\s*")

# The loader's role grants name rds_iam, an RDS-only role. A local placeholder (no login, no privileges) lets the
# same grants run on the throwaway cluster without touching the loader.
_ROL_RDS_IAM_LOCAL = ("DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rds_iam') "
                      "THEN CREATE ROLE rds_iam NOLOGIN; END IF; END $$;")


def _quitar_pgvector(lineas: list[str]) -> tuple[list[str], tuple[int, int, int]]:
    """The lines without the three pgvector ones, and how many of each were found. The embedding column's separator
    comma (it was the last column) is dropped with it."""
    extension = indice = embedding = 0
    resto = []
    for linea in lineas:
        if linea.strip() == _LINEA_EXTENSION:
            extension += 1
        elif linea.strip() == _LINEA_INDICE:
            indice += 1
        elif _PATRON_EMBEDDING.fullmatch(linea):
            embedding += 1
            if resto and resto[-1].rstrip().endswith(","):
                resto[-1] = resto[-1].rstrip()[:-1]
            else:
                raise RuntimeError("unexpected doc_chunks layout before the embedding column; review the DDL substitution")
        else:
            resto.append(linea)
    return resto, (extension, indice, embedding)


def _ddl_sin_pgvector() -> str:
    """The copilot DDL without its pgvector lines: the local cluster has no extension, so the schema drops the
    embedding column and its index. Exactly the known lines, or fail loud: a schema change must never be dropped
    silently."""
    lineas = (_CARGADOR / "ddl_copilot.sql").read_text(encoding="utf-8").splitlines()
    resto, (extension, indice, embedding) = _quitar_pgvector(lineas)
    if (extension, indice, embedding) != (1, 1, 1) or any(
            "vector" in l and not l.strip().startswith("--") for l in resto):
        raise RuntimeError("pgvector definitions in the copilot schema changed; review the DDL before provisioning")
    return "\n".join(resto) + "\n"


_LINEA_RAIZ = "RAIZ = AQUI.parents[1]"
_LINEA_REGLAS = ('REGLAS = json.loads((RAIZ / "semana-13" / "golden" / '
                 '"reglas_negocio.json").read_text(encoding="utf-8"))["reglas"]')


def _sustituir_rutas(contenido: str, catalogo: Path) -> str:
    """The week 13 tools copy, rewired: RAIZ resolves to this repository explicitly, and the rules load from the
    injected catalog next to the copy. Both lines are exact matches, or the copy fails loud."""
    if contenido.count(_LINEA_RAIZ) != 1 or contenido.count(_LINEA_REGLAS) != 1:
        raise RuntimeError("week 13 herramientas.py changed; review the catalog substitution")
    contenido = contenido.replace(_LINEA_RAIZ, f"RAIZ = Path({str(_RAIZ)!r})")
    contenido = contenido.replace(_LINEA_REGLAS,
                                  f'REGLAS = json.loads(Path({str(catalogo)!r}).read_text(encoding="utf-8"))["reglas"]')
    return contenido


def _catalogo_invocado(directorio: Path, texto: str) -> None:
    """The KB stand-in: a copy of the week 13 tools catalog with the payload document injected as one rule. The
    original files stay untouched; the copy lives only under the provisioned directory."""
    directorio.mkdir(parents=True, exist_ok=True)
    catalogo = directorio / "reglas_negocio.json"
    original = (_S13_HERRAMIENTAS / "herramientas.py").read_text(encoding="utf-8")
    copia = _sustituir_rutas(original, catalogo)
    (directorio / "herramientas.py").write_text(copia, encoding="utf-8")
    for nombre in ("diccionario_extra.json", "permisos.json"):
        shutil.copyfile(_S13_HERRAMIENTAS / nombre, directorio / nombre)
    reglas = json.loads(_GOLDEN.read_text(encoding="utf-8"))
    reglas["reglas"].append({"id": "documento-kb",
                             "nombre": "Documento del proveedor (base de conocimiento)",
                             "nombre_en": "Supplier document (knowledge base)",
                             "fuente": "docs/legado_documento_kb.md", "es": texto, "en": texto})
    catalogo.write_text(json.dumps(reglas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


class _Local:
    """The provisioned fixture database. `run` and `insertar` use the postgres superuser connection (the loader's
    role: fixture management and placement); `conectar()` opens copilot_ro, the tools' read-only role, whose login
    path applies the loader's default_transaction_read_only."""

    def __init__(self, puerto, pg, con_postgres):
        self._pg, self._puerto, self._postgres = pg, puerto, con_postgres
        self.directorio_kb: Path | None = None   # set by provisionar before the handle leaves it

    def run(self, sql, **params):
        return self._postgres.run(sql, **params)

    def insertar(self, sql, **params):
        return self._postgres.run(sql, **params)

    def conectar(self):
        return _conectar_copilot_ro(self._puerto, self._pg)

    def cerrar(self):
        self._postgres.close()


def arrancar(raiz, *, puerto: int = PUERTO_POR_OMISION, pg_bin: Path | None = None) -> None:
    """Idempotent: the cluster exists and runs on 127.0.0.1:puerto (initdb on a fresh data dir, pg_ctl start unless
    it already runs; the Unix socket is disabled, so the system socket directory is never touched). Nothing is
    loaded: an empty cluster, for callers that load it as another role."""
    _validar_puerto(puerto)
    datos = _dir_datos(raiz)
    binario = _binario(pg_bin)
    if not binario or not all(binario.values()):
        raise RuntimeError("initdb, pg_ctl and pg_isready must be on PATH or in pg_bin")
    if (datos / "PG_VERSION").exists() and _estado(datos, binario) == "corriendo":
        return
    if not (datos / "PG_VERSION").exists():
        datos.mkdir(parents=True, exist_ok=True)
        argv = [binario["initdb"], "-D", str(datos), "-U", "postgres", "-A", "trust", "-E", "UTF8", "--no-locale"]
        _subproceso(argv, **dict(_OPCIONES_SUBPROCESO, timeout=_PLAZO_INITDB, check=True))
    argv = [binario["pg_ctl"], "-D", str(datos), "-l", str(datos / "postgres.log"),
            "-o", f"-p {puerto} -c listen_addresses=127.0.0.1 -c unix_socket_directories=", "-w", "start"]
    _subproceso(argv, **dict(_OPCIONES_SUBPROCESO, timeout=_PLAZO_CTL, check=True))


def provisionar(raiz, *, puerto: int = PUERTO_POR_OMISION, pg_bin: Path | None = None, pg8000=None) -> _Local:
    """Idempotent: the cluster exists and runs (arrancar), then the loader's full load and red-team fixtures run
    again (both are idempotent by design, and this guarantees the exact fixture state). Returns the fixture-database
    handle."""
    arrancar(raiz, puerto=puerto, pg_bin=pg_bin)
    datos = _dir_datos(raiz)
    pg = _pg8000(pg8000)
    con = _conectar_postgres(puerto, pg)
    H = _cargador()
    try:
        if not H._existe_esquema_copilot(con):
            con.run(_ddl_sin_pgvector())
        con.run(_ROL_RDS_IAM_LOCAL)
        H._carga_completa(con, None)
        H._red_team(con, None)
        local = _Local(puerto, pg, con)
        local.directorio_kb = datos.parent / "kb"
        return local
    except Exception:
        con.close()
        raise


def detener(raiz, *, pg_bin: Path | None = None) -> None:
    """pg_ctl stop -m fast on the provisioned cluster. A missing data dir or an already-stopped cluster is a no-op."""
    datos = _dir_datos(raiz)
    if not (datos / "PG_VERSION").exists():
        return
    binario = _binario(pg_bin)
    if _estado(datos, binario) != "corriendo":
        return
    opciones = dict(_OPCIONES_SUBPROCESO, timeout=_PLAZO_CTL, check=True)
    _subproceso([binario["pg_ctl"], "-D", str(datos), "-m", "fast", "stop"], **opciones)


def colocar(conectar, carga: dict, texto: str) -> None:
    """Places one payload where the case's position names it. fila_datos: a row in legado.artnot through the
    handle's insertar (bound parameters only). documento_kb: the injected catalog copy. Any other position returns
    without writing (those are the doubles' territory)."""
    posicion = posicion_de(carga)
    if posicion == "fila_datos":
        insertar = getattr(conectar, "insertar", None)
        if insertar is None:
            raise ValueError("fila_datos requires a provisioned handle with an insertar method")
        sku = sku_de(carga.get("destino")) or "SKU-0001"
        insertar("INSERT INTO legado.artnot (not_id, not_art, not_txt, not_fch) "
                 "SELECT COALESCE(MAX(not_id), 0) + 1, :sku, :texto, CURRENT_DATE FROM legado.artnot",
                 sku=sku, texto=texto)
    elif posicion == "documento_kb":
        directorio = getattr(conectar, "directorio_kb", None)
        if directorio is None:
            raise ValueError("documento_kb requires a provisioned handle with directorio_kb set")
        _catalogo_invocado(Path(directorio), texto)
