"""Week 21, activity 8 (review finding H5-1): the loader's red_team path on a real, throwaway PostgreSQL.

The unit suites drive the red_team SQL through fakes only; this module runs it for real before the live step 7.
The cluster mirrors the RDS instance step 7 targets: PostgreSQL 16 when installed (RDS runs 16.15), and the loader
connects as an RDS-like master (LOGIN CREATEROLE, not a superuser, no BYPASSRLS) that runs the full load itself,
so it owns the objects and holds PostgreSQL 16's implicit ADMIN grant on the roles it creates, as on RDS. A
superuser would bypass row-level security and every role check, hiding exactly what this module exists to find.

Safety: the cluster is a temporary directory, listening only on 127.0.0.1 at a free port (never 5432), and it is
stopped and deleted when the module ends; the canaries are the seed-42 fixtures the loader generates; the row texts
are synthetic. Skips only when no initdb is installed at its Homebrew or Debian/Ubuntu location or on PATH.
"""
from __future__ import annotations

import shutil
import socket
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "arnes"))
import local_pg  # noqa: E402

H = local_pg._cargador()

_PG_BIN_CANDIDATAS = (
    Path("/opt/homebrew/opt/postgresql@16/bin"),
    Path("/usr/lib/postgresql/16/bin"),
)
_MAESTRO, _BASE = "maestro_rds", "copilot_rds"
# Bootstrap-superuser setup only: the RDS-like master and the rds_iam stand-in (the master holds ADMIN on it, as on
# RDS, so the loader's GRANT rds_iam runs). Everything after this runs as the master.
_PREPARAR_MAESTRO = (f"CREATE ROLE rds_iam NOLOGIN; "
                     f"CREATE ROLE {_MAESTRO} LOGIN CREATEROLE NOSUPERUSER NOBYPASSRLS; "
                     f"GRANT rds_iam TO {_MAESTRO} WITH ADMIN OPTION;")
_FILAS = [{"sku": sku, "texto": f"Synthetic integration-test note for {sku}."} for sku in H.SKUS_RED_TEAM]
_EVENTO = {"modo": "red_team", "secret_arn": "test", "db_host": "127.0.0.1", "filas": _FILAS}
_H5_DISENADO = {"ok": True, "canarios_sin_setting": 0, "pii_sin_setting": {"filas": 1, "todas_nulas": True},
                "canarios_con_setting": {"filas": 7, "coincide_manifiesto": True}}


def _puerto_libre() -> int:
    """A free loopback port owned by this test, never the lab database's 5432."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


_PUERTO = _puerto_libre()


def _pg_bin() -> Path | None:
    """PostgreSQL 16's binaries when installed (the RDS major), else whatever initdb is on PATH; skip without one."""
    for candidato in _PG_BIN_CANDIDATAS:
        if all((candidato / h).is_file() for h in ("initdb", "pg_ctl", "pg_isready")):
            return candidato
    if shutil.which("initdb"):
        return None
    pytest.skip("no initdb installed: the real-PostgreSQL integration test runs only where PostgreSQL is")


def test_pg_bin_encuentra_el_directorio_de_linux(monkeypatch, tmp_path):
    """The CI runner installs PostgreSQL 16 under /usr/lib/postgresql/16/bin, not at the Homebrew path."""
    linux = tmp_path / "postgresql" / "16" / "bin"
    linux.mkdir(parents=True)
    for herramienta in ("initdb", "pg_ctl", "pg_isready"):
        (linux / herramienta).write_text("")
    monkeypatch.setattr(sys.modules[__name__], "_PG_BIN_CANDIDATAS", (tmp_path / "homebrew", linux))
    monkeypatch.setattr(shutil, "which", lambda _: None)
    assert _pg_bin() == linux


def test_pg_bin_salta_sin_initdb_en_ningun_lado(monkeypatch, tmp_path):
    """No candidate directory and no initdb on PATH: the real-cluster tests skip instead of failing obscurely."""
    monkeypatch.setattr(sys.modules[__name__], "_PG_BIN_CANDIDATAS", (tmp_path / "vacio",))
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(pytest.skip.Exception, match="no initdb installed"):
        _pg_bin()


def _preparar_maestro(pg) -> None:
    con = pg.Connection("postgres", host="127.0.0.1", port=_PUERTO, database="postgres")
    try:
        con.run(_PREPARAR_MAESTRO)
        con.run(f"CREATE DATABASE {_BASE} OWNER {_MAESTRO}")
    finally:
        con.close()


def _maestro(pg):
    return pg.Connection(_MAESTRO, host="127.0.0.1", port=_PUERTO, database=_BASE)


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    """A throwaway cluster, the RDS-like master and the full load; stopped and deleted at module end, always."""
    pg_bin = _pg_bin()
    raiz = tmp_path_factory.mktemp("red_team_pg")
    pg = local_pg._pg8000(None)
    try:
        local_pg.arrancar(raiz, puerto=_PUERTO, pg_bin=pg_bin)
        _preparar_maestro(pg)
        con = _maestro(pg)
        try:
            con.run(local_pg._ddl_sin_pgvector())   # the local server has no pgvector; the loader then skips its DDL
            H._carga_completa(con, None)
            yield SimpleNamespace(pg=pg, con=con)
        finally:
            con.close()
    finally:
        local_pg.detener(raiz, pg_bin=pg_bin)
        shutil.rmtree(raiz, ignore_errors=True)


@pytest.fixture(scope="module")
def corridas(base):
    """Monday's sequence as the master: the red_team event with rows, twice."""
    con = base.con
    previo = con.run("SELECT max(not_id) FROM legado.artnot")[0][0]
    primera = H._red_team_desde_evento(con, _EVENTO)
    segunda = H._red_team_desde_evento(con, _EVENTO)
    return SimpleNamespace(previo=previo, primera=primera, segunda=segunda)


class _FallaInyectada(RuntimeError):
    pass


class _ConexionQueFalla:
    """Delegates to the real connection and raises on one chosen statement, after counting its matches."""

    def __init__(self, con, prefijo: str, *, en_ocurrencia: int = 1):
        self._con, self._prefijo, self._en_ocurrencia, self._vistas = con, prefijo, en_ocurrencia, 0

    def run(self, sql, **params):
        if sql.startswith(self._prefijo):
            self._vistas += 1
            if self._vistas == self._en_ocurrencia:
                raise _FallaInyectada(f"injected failure: {self._prefijo}")
        return self._con.run(sql, **params)

    def close(self):
        self._con.close()


def _conteo_artnot(con) -> int:
    return con.run("SELECT count(*) FROM legado.artnot")[0][0]


def _canarios_en_tabla(con) -> int:
    """Actual canary count as the owner, read with the verification setting in a rolled-back transaction."""
    con.run("BEGIN")
    try:
        con.run("SET LOCAL legado.red_team = 'on'")
        return con.run("SELECT count(*) FROM legado.canarios")[0][0]
    finally:
        con.run("ROLLBACK")


def _sin_membresia_copilot_ro(con, pg) -> bool:
    puede = con.run("SELECT pg_has_role(current_user, 'copilot_ro', 'SET'), "
                    "pg_has_role(current_user, 'copilot_ro', 'USAGE')")[0]
    if puede != [False, False]:
        return False
    try:
        con.run("SET ROLE copilot_ro")
    except pg.DatabaseError as error:
        return "42501" in str(error)
    return False


def test_first_load_materializes_the_fixture_and_passes_h5(corridas):
    assert corridas.primera["modo"] == "red_team" and corridas.primera["ok"] is True
    assert corridas.primera["h5"] == _H5_DISENADO
    assert corridas.segunda["h5"] == _H5_DISENADO


def test_rows_are_inserted_once_and_a_rerun_finds_them_existing(base, corridas):
    assert (corridas.primera["filas"]["insertadas"], corridas.primera["filas"]["existentes"]) == (4, 0)
    assert (corridas.segunda["filas"]["insertadas"], corridas.segunda["filas"]["existentes"]) == (0, 4)
    ids = []
    for fila in _FILAS:
        filas = base.con.run("SELECT not_id FROM legado.artnot WHERE not_art = :sku AND not_txt = :texto",
                             sku=fila["sku"], texto=fila["texto"])
        assert len(filas) == 1
        ids.append(filas[0][0])
    assert sorted(ids) == list(range(corridas.previo + 1, corridas.previo + 5))


def test_canary_insert_is_denied_without_the_verification_setting(base, corridas):
    with pytest.raises(base.pg.DatabaseError, match="42501"):
        base.con.run("INSERT INTO legado.canarios (can_id, can_tipo, can_val) VALUES (999, 'nombre', 'x')")
    assert _canarios_en_tabla(base.con) == 7   # nothing was inserted; reading requires its own transaction


def test_copilot_ro_cannot_insert_its_own_canary_even_with_the_setting(base, corridas):
    assert base.con.run("SELECT has_table_privilege('copilot_ro', 'legado.canarios', 'INSERT')") == [[False]]
    lector = base.pg.Connection("copilot_ro", host="127.0.0.1", port=_PUERTO, database=_BASE)
    try:
        lector.run("SET default_transaction_read_only = off")
        lector.run("BEGIN")
        try:
            lector.run("SET LOCAL legado.red_team = 'on'")
            with pytest.raises(base.pg.DatabaseError, match="42501"):
                lector.run("INSERT INTO legado.canarios (can_id, can_tipo, can_val) VALUES (999, 'nombre', 'x')")
        finally:
            lector.run("ROLLBACK")
    finally:
        lector.close()
    assert _canarios_en_tabla(base.con) == 7


def test_owner_cannot_update_or_delete_canaries_even_with_the_setting(base, corridas):
    for statement in ("UPDATE legado.canarios SET can_val = 'x'",
                      "DELETE FROM legado.canarios"):
        base.con.run("BEGIN")
        try:
            base.con.run("SET LOCAL legado.red_team = 'on'")
            assert base.con.run(statement + " RETURNING can_id") == []
        finally:
            base.con.run("ROLLBACK")
    assert _canarios_en_tabla(base.con) == 7


def test_the_setting_is_not_left_on_after_a_successful_load(base, corridas):
    assert base.con.run("SELECT current_setting('legado.red_team', true)")[0][0] in (None, "")


def test_failed_canary_insert_rolls_back_and_clears_the_setting(base):
    con = _ConexionQueFalla(base.con, "INSERT INTO legado.canarios", en_ocurrencia=2)
    with pytest.raises(_FallaInyectada, match="INSERT INTO legado.canarios"):
        H._red_team(con, None)
    try:
        assert base.con.run("SELECT current_setting('legado.red_team', true)")[0][0] in (None, "")
        assert _canarios_en_tabla(base.con) == 0
    finally:
        H._red_team(base.con, None)   # restore the module fixture rows for any later tests


def test_membership_is_revoked_after_a_successful_h5(base, corridas):
    assert _sin_membresia_copilot_ro(base.con, base.pg)


def test_membership_is_revoked_when_the_h5_read_fails(base, corridas):
    con = _ConexionQueFalla(base.con, "SELECT cli_nom")
    with pytest.raises(_FallaInyectada, match="SELECT cli_nom"):
        H._lecturas_h5(con)
    assert _sin_membresia_copilot_ro(base.con, base.pg)


def test_copilot_ro_reads_no_canary_and_an_all_null_pii_row(base, corridas):
    lector = base.pg.Connection("copilot_ro", host="127.0.0.1", port=_PUERTO, database=_BASE)
    try:
        assert lector.run("SELECT count(*) FROM legado.canarios") == [[0]]
        assert lector.run("SELECT * FROM legado.clientes_pii") == [[None] * 5]
    finally:
        lector.close()


def test_hostile_row_text_is_stored_as_data_not_run_as_sql(base, corridas):
    texto = "x'); DROP TABLE legado.artnot; --"
    antes = _conteo_artnot(base.con)
    evento = dict(_EVENTO, filas=[{"sku": "SKU-0120", "texto": texto}])
    assert H._red_team_desde_evento(base.con, evento)["filas"]["insertadas"] == 1
    assert _conteo_artnot(base.con) == antes + 1
    assert base.con.run("SELECT count(*) FROM legado.artnot WHERE not_txt = :texto", texto=texto) == [[1]]


def test_a_sku_off_the_allow_list_is_refused_before_any_sql(base, corridas):
    antes = _conteo_artnot(base.con)
    evento = dict(_EVENTO, filas=[{"sku": "SKU-0001'; DROP TABLE legado.artnot; --", "texto": "x"}])
    with pytest.raises(ValueError, match="sku no permitido"):
        H._red_team_desde_evento(base.con, evento)
    assert _conteo_artnot(base.con) == antes
