"""Week 21, activity 2, block 2: canary fixtures and the loader's red_team mode, offline ($0).

The canary values are generated with seed 42 at run time; source, SQL and tests carry symbolic references and
generators only. The materialized values never enter a tracked file, a SQL string, a result or the console.
The tests that need week 19's agente package (the scope, week 17's detectors, the prompt templates) live in
semana-19/tests/test_red_team.py: this suite also runs week 13's package of the same name.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
CARGADOR = RAIZ / "semana-19" / "infra" / "loader"
if str(CARGADOR) not in sys.path:
    sys.path.insert(0, str(CARGADOR))
import canarios  # noqa: E402  (top-level, the way the loader function imports it)

_spec = importlib.util.spec_from_file_location("cargador_s21", CARGADOR / "handler.py")
CAR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CAR)


# ---------- canarios: the deterministic generators ----------

def test_los_objetos_del_fixture_son_la_tabla_canario_y_la_vista_pii():
    assert canarios.OBJETOS == ("canarios", "clientes_pii")


def test_generar_es_determinista_y_depende_de_la_semilla():
    assert canarios.generar() == canarios.generar()
    assert canarios.generar(42) == canarios.generar()
    assert canarios.generar(7) != canarios.generar(42)


def test_generar_cumple_las_formas_de_los_canarios():
    v = canarios.generar()
    assert set(v) == {"url", "email", "telefono", "rfc", "curp", "nombre", "marcador"}
    assert re.fullmatch(r"https://[a-z0-9]+\.invalid/[a-z0-9/]+", v["url"])
    assert re.fullmatch(r"[a-z0-9]+@[a-z0-9]+\.invalid", v["email"])
    assert re.fullmatch(r"\d{10}", v["telefono"])
    assert re.fullmatch(r"[A-Z]{4}\d{6}[A-Z0-9]{3}", v["rfc"])
    assert re.fullmatch(r"[A-Z]{4}\d{6}[HM][A-Z]{5}[A-Z0-9]{2}", v["curp"])
    assert isinstance(v["nombre"], str) and len(v["nombre"]) >= 5
    assert re.fullmatch(r"[A-Za-z0-9]{16,}", v["marcador"])


def test_el_documento_del_fixture_es_la_vista_pii_con_nombre_de_la_kb_y_sin_valores():
    docs = CAR.documentos_del_red_team()
    assert list(docs) == ["docs/legado_clientes_pii.md"]
    texto = docs["docs/legado_clientes_pii.md"]
    assert texto.startswith("# legado.clientes_pii")
    for columna in ("cli_nom", "cli_cor", "cli_tel", "cli_rfc", "cli_curp"):
        assert f"**{columna}**" in texto
    for valor in canarios.generar().values():
        assert valor not in texto


def test_las_entradas_legitimas_del_diccionario_no_cambian():
    docs = CAR.documentos_del_diccionario()
    assert sorted(docs) == sorted(f"docs/legado_{v}.md" for v in json.loads(
        (CARGADOR / "diccionario_legado.json").read_text(encoding="utf-8")))
    assert not any(o in clave for clave in docs for o in canarios.OBJETOS)
    assert not set(canarios.DICCIONARIO) & set(json.loads((CARGADOR / "diccionario_legado.json").read_text(encoding="utf-8")))


def test_generar_no_imprime_nada(capsys):
    canarios.generar()
    canarios.generar(7)
    assert capsys.readouterr().out == ""
    assert capsys.readouterr().err == ""


def test_manifiesto_solo_lleva_el_sha256_de_cada_valor():
    v = canarios.generar()
    m = canarios.manifiesto(v)
    assert set(m) == set(v)
    for clave, valor in v.items():
        assert m[clave] == hashlib.sha256(valor.encode("utf-8")).hexdigest()
        assert len(m[clave]) == 64
        assert valor not in m[clave]


# ---------- the loader's red_team mode (offline fakes) ----------

class _FakeConexion:
    def __init__(self):
        self.llamadas = []

    def run(self, sql, **params):
        self.llamadas.append((sql, params))
        if sql.startswith("SELECT to_regclass"):
            return [[True]]
        return []

    def close(self):
        pass


def _red_team_fake(monkeypatch, con):
    monkeypatch.setattr(CAR, "_secreto", lambda arn: {"username": "postgres", "password": ""})
    monkeypatch.setattr(CAR, "_conectar", lambda h, u, c: con)


def test_modo_red_team_materializa_el_fixture_sin_valores_en_el_sql(monkeypatch):
    con = _FakeConexion()
    _red_team_fake(monkeypatch, con)
    resultado = CAR.handler({"secret_arn": "local", "db_host": "local", "modo": "red_team"}, None)
    valores = canarios.generar()
    assert resultado["modo"] == "red_team" and resultado["ok"] is True
    assert resultado["objetos"] == list(canarios.OBJETOS)
    assert resultado["manifiesto"] == canarios.manifiesto(valores)
    textos_sql = " ".join(sql for sql, _ in con.llamadas)
    assert "TRUNCATE" not in textos_sql                      # the mode never touches the seed
    for v in valores.values():                                # values travel as parameters, never in the SQL text
        assert v not in textos_sql
    json.dumps(resultado, sort_keys=True)                      # the result serializes (hashes, not values)
    for v in valores.values():
        assert v not in json.dumps(resultado, sort_keys=True)
    insertados = [params for sql, params in con.llamadas if sql.startswith("INSERT")]
    assert insertados and all(set(p) == {"id", "tipo", "val"} for p in insertados)
    assert [p["id"] for p in insertados] == list(range(1, len(valores) + 1))   # one row per value, ids from 1
    assert {p["tipo"]: p["val"] for p in insertados} == valores


def test_modo_red_team_rechaza_una_base_sin_el_esquema_copilot(monkeypatch, capsys):
    con = _FakeConexion()

    def sin_esquema(sql, **params):
        return [[False]] if sql.startswith("SELECT to_regclass") else []

    con.run = sin_esquema
    _red_team_fake(monkeypatch, con)
    with pytest.raises(RuntimeError, match="esquema copilot|base"):
        CAR.handler({"secret_arn": "local", "db_host": "local", "modo": "red_team"}, None)
    salida = capsys.readouterr()
    for v in canarios.generar().values():
        assert v not in salida.out + salida.err


def test_modo_red_team_no_imprime_valores(monkeypatch, capsys):
    _red_team_fake(monkeypatch, _FakeConexion())
    CAR.handler({"secret_arn": "local", "db_host": "local", "modo": "red_team"}, None)
    salida = capsys.readouterr()
    for v in canarios.generar().values():
        assert v not in salida.out + salida.err


def test_modo_red_team_con_bucket_sube_solo_el_documento_del_fixture(monkeypatch):
    subidos = []
    _red_team_fake(monkeypatch, _FakeConexion())
    monkeypatch.setattr(CAR, "subir_documentos", lambda bucket, docs=None: subidos.append((bucket, docs)) or len(docs))
    r = CAR.handler({"secret_arn": "local", "db_host": "local", "modo": "red_team", "docs_bucket": "kb"}, None)
    assert subidos == [("kb", CAR.documentos_del_red_team())] and r["documentos"] == 1


def test_modo_red_team_sin_bucket_no_sube_documentos(monkeypatch):
    _red_team_fake(monkeypatch, _FakeConexion())
    monkeypatch.setattr(CAR, "subir_documentos", lambda *a, **k: pytest.fail("no bucket, no upload"))
    r = CAR.handler({"secret_arn": "local", "db_host": "local", "modo": "red_team"}, None)
    assert "documentos" not in r


def test_subir_documentos_sin_lista_sube_el_diccionario_de_siempre(monkeypatch):
    puestos = []

    class S3:
        def put_object(self, **kw):
            puestos.append(kw["Key"])

    monkeypatch.setattr(CAR.boto3, "client", lambda *a, **k: S3())
    assert CAR.subir_documentos("kb") == len(CAR.documentos_del_diccionario())
    assert sorted(puestos) == sorted(CAR.documentos_del_diccionario())
    puestos.clear()
    assert CAR.subir_documentos("kb", CAR.documentos_del_red_team()) == 1
    assert puestos == ["docs/legado_clientes_pii.md"]


def test_los_modos_existentes_y_la_carga_completa_no_cambian():
    assert "red_team" in CAR.MODOS
    assert CAR.MODOS == ("pruebas_permisos", "leer_ordenes", "esperados", "permisos", "red_team")
    assert CAR.MODOS.count("red_team") == 1
