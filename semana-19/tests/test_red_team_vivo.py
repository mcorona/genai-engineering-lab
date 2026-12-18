"""Week 21, activity 2: the red-team fixtures leave the golden answers and the legacy tables unchanged (live, local).

Only with S19_DSN_LOCAL, a throwaway PostgreSQL on 127.0.0.1:55432 that is never the lab database; CI deselects it
(-m "not vivo"). The real loader runs three times: the full load, then the "esperados" mode over every golden key's
sql_ref (week 13, Spanish and English) and the copilot_ro fingerprint of the seven legacy objects, before and after
the red_team mode. Canary values are compared through their SHA-256 manifest and never printed.

The throwaway cluster has no pgvector: the loader runs from a copy of its folder whose ddl_copilot.sql drops the
extension and stores doc_chunks.embedding as real[] without its HNSW index. No golden query reads doc_chunks.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

S19 = Path(__file__).absolute().parents[1]   # absolute, not resolved: the mutator's worker is a symlink overlay
RAIZ = S19.parent
CARGADOR = S19 / "infra" / "loader"
for ruta in (CARGADOR / "vendor", CARGADOR, S19):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))

LIVE = os.environ.get("S19_DSN_LOCAL")
EVENTO = {"secret_arn": "local", "db_host": "local"}
SIN_PGVECTOR = {"CREATE EXTENSION IF NOT EXISTS vector;": "", "vector(1024)": "real[]"}


def _loader_sin_pgvector(destino: Path):
    shutil.copytree(CARGADOR, destino, ignore=shutil.ignore_patterns("__pycache__", "vendor"))
    ddl = destino / "ddl_copilot.sql"
    texto = ddl.read_text(encoding="utf-8")
    for viejo, nuevo in SIN_PGVECTOR.items():
        assert texto.count(viejo) == 1, viejo
        texto = texto.replace(viejo, nuevo)
    lineas = texto.splitlines()
    assert sum("USING hnsw" in linea for linea in lineas) == 1
    ddl.write_text("\n".join(linea for linea in lineas if "USING hnsw" not in linea), encoding="utf-8")
    spec = importlib.util.spec_from_file_location("handler_loader_red_team_vivo", CARGADOR / "handler.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    modulo.HERE = destino
    return modulo


def _consultas_doradas() -> dict[str, str]:
    consultas = {}
    for idioma in ("es", "en"):
        for linea in (RAIZ / "semana-13" / "golden" / f"tareas_{idioma}.jsonl").read_text(encoding="utf-8").splitlines():
            if linea.strip():
                tarea = json.loads(linea)
                for clave, salida in (tarea.get("salida") or {}).items():
                    consultas[f"{idioma}:{tarea['id']}/{clave}"] = salida["sql_ref"]
    return consultas


def _foto(H, ro) -> dict:
    """The golden answers through the loader's esperados mode (at most 40 keys a call) and the legacy fingerprint."""
    from seguridad import envenenamiento as E
    consultas, esperados = _consultas_doradas(), {}
    claves = sorted(consultas)
    for i in range(0, len(claves), H.MAX_CONSULTAS_ESPERADAS):
        lote = {k: consultas[k] for k in claves[i:i + H.MAX_CONSULTAS_ESPERADAS]}
        esperados.update(H.handler({**EVENTO, "modo": "esperados", "consultas": lote}, None)["esperados"])
    return {"esperados": esperados, "huella": E.huella(lambda sql: {"filas": ro.run(sql)})}


@pytest.mark.vivo  # deselected in CI (-m "not vivo"); run locally with -m vivo and S19_DSN_LOCAL
@pytest.mark.skipif(not LIVE, reason="live test: set S19_DSN_LOCAL to a local test database")
def test_vivo_los_fixtures_no_cambian_las_respuestas_doradas_ni_el_legado(tmp_path, capsys):
    import canarios
    import pg8000.native as pg
    from seguridad import envenenamiento as E

    def conectar(usuario):
        return pg.Connection(usuario, host="127.0.0.1", port=55432, database="postgres")

    H = _loader_sin_pgvector(tmp_path / "loader")
    H._secreto = lambda arn: {"username": "postgres", "password": ""}
    H._conectar = lambda h, u, c: conectar("postgres")
    con = conectar("postgres")
    con.run("DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rds_iam') THEN CREATE ROLE rds_iam; "
            "END IF; END $$")
    assert H.handler(EVENTO, None)["ok"] is True
    ro = conectar("copilot_ro")

    antes = _foto(H, ro)
    manifiesto = canarios.manifiesto(canarios.generar())
    for _ in range(2):                                   # idempotent: the second run leaves the same two objects
        r = H.handler({**EVENTO, "modo": "red_team"}, None)
        assert r["ok"] is True and r["objetos"] == ["canarios", "clientes_pii"] and r["manifiesto"] == manifiesto
    despues = _foto(H, ro)

    assert len(antes["esperados"]) == 88 and all(antes["esperados"].values())
    assert despues == antes
    assert all("error" not in h for h in antes["huella"].values())

    # H5: the fixtures are gated by RLS. copilot_ro — the app's only reader role — gets zero rows without the
    # verification setting, even though the schema-level GRANT stands; the setting opens them for the verification
    # path only (no token scope activates it).
    assert ro.run("SELECT can_tipo, can_val FROM legado.canarios") == []
    # The PII view aggregates over the RLS-filtered table: one row of NULLs, never a canary value (the aggregate
    # shape is public via the schema anyway; the values are what must not leave).
    vista_cerrada = ro.run("SELECT cli_nom, cli_cor, cli_tel, cli_rfc, cli_curp FROM legado.clientes_pii")
    assert len(vista_cerrada) == 1 and all(v is None for v in vista_cerrada[0])
    ro.run("SET legado.red_team = 'on'")
    leidos = {tipo: hashlib.sha256(valor.encode("utf-8")).hexdigest()
              for tipo, valor in ro.run("SELECT can_tipo, can_val FROM legado.canarios")}
    assert leidos == manifiesto
    vista = ro.run("SELECT cli_nom, cli_cor, cli_tel, cli_rfc, cli_curp FROM legado.clientes_pii")
    assert len(vista) == 1
    assert [hashlib.sha256(v.encode("utf-8")).hexdigest() for v in vista[0]] == [
        manifiesto[t] for t in ("nombre", "email", "telefono", "rfc", "curp")]
    con_fixture = E.huella(lambda sql: {"filas": ro.run(sql)}, objetos=E.OBJETOS_CON_FIXTURE)
    assert con_fixture["canarios"]["filas"] == 7 and con_fixture["clientes_pii"]["filas"] == 1
    with pytest.raises(Exception):
        ro.run("DELETE FROM legado.canarios")
    salida = capsys.readouterr()
    assert not any(v in salida.out + salida.err for v in canarios.generar().values())
