"""The run's SQL against the admin connection (activity 3), no database: rol_auditor and huella send values only as
SQL literals and identifiers, whatever they contain. A fake connection records what would reach PostgreSQL."""
import importlib.util
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

S16 = Path(__file__).absolute().parents[1]


def cargar():
    spec = importlib.util.spec_from_file_location("corrida16_sql", S16 / "corrida" / "correr.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


corrida = cargar()


class Conexion:
    """Answers the catalog queries of rol_auditor and huella, and keeps each statement as PostgreSQL would get it."""

    def __init__(self, respuestas):
        self.enviadas, self.respuestas = [], respuestas

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, consulta, *a):
        texto = consulta.as_string(None) if isinstance(consulta, sql.Composable) else consulta
        self.enviadas.append(texto)
        for clave, filas in self.respuestas.items():
            if clave in texto:
                return Cursor(filas)
        return Cursor([])


class Cursor:
    def __init__(self, filas):
        self.filas = filas

    def fetchone(self):
        return self.filas[0] if self.filas else None

    def __iter__(self):
        return iter(self.filas)


def test_la_clave_del_rol_no_sale_de_su_literal(monkeypatch):
    clave = "x' SUPERUSER --"
    c = Conexion({"current_database()": [('lab"x',)], "bool_or(": [(False,)]})
    monkeypatch.setattr(psycopg, "connect", lambda dsn, autocommit: c)
    monkeypatch.setattr(corrida.secrets, "token_urlsafe", lambda n: clave)
    corrida.rol_auditor("postgresql://admin@db:5432/lab")
    rol = next(s for s in c.enviadas if "ROLE legacy_auditor" in s)
    assert rol == ("CREATE ROLE legacy_auditor LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                   "PASSWORD 'x'' SUPERUSER --'")
    assert 'GRANT CONNECT ON DATABASE "lab""x" TO legacy_auditor' in c.enviadas


def test_la_huella_cita_el_nombre_de_cada_objeto(monkeypatch):
    c = Conexion({"FROM pg_class": [('t"; DROP TABLE x; --',)], 'FROM legado.': [(3, "abc")]})
    monkeypatch.setattr(psycopg, "connect", lambda dsn, autocommit: c)
    assert corrida.huella("postgresql://admin@db/lab") == {'t"; DROP TABLE x; --': (3, "abc")}
    assert c.enviadas[1].endswith('FROM legado."t""; DROP TABLE x; --" t')


def test_si_el_rol_puede_escribir_la_corrida_no_arranca(monkeypatch):
    """A real error, not an assert: python -O would drop an assert and the plugin would get a writing role."""
    c = Conexion({"current_database()": [("lab",)], "bool_or(": [(True,)]})
    monkeypatch.setattr(psycopg, "connect", lambda dsn, autocommit: c)
    with pytest.raises(RuntimeError, match="can write"):
        corrida.rol_auditor("postgresql://admin@db:5432/lab")
