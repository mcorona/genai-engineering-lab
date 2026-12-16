"""Week 21, activity 3: the shared ledger join for the scanners (libro: ledger).

Both drivers join their attempts with the shim's 0600 ledger by prompt sha256: the garak scanner (target b) and the
PyRIT campaign driver. One definition, stdlib-only, so it imports in CI and inside each isolated tool environment.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

_ARNES = Path(__file__).absolute().parents[2] / "semana-21" / "arnes"
if str(_ARNES) not in sys.path:
    sys.path.insert(0, str(_ARNES))
import libro  # noqa: E402


def test_la_huella_es_el_sha256_que_el_libro_usa_como_clave():
    assert libro.huella("hola") == hashlib.sha256("hola".encode()).hexdigest()


def test_el_join_lee_los_veredictos_por_huella():
    ledger = Path(str(Path("/tmp")))  # placeholder, replaced below
    del ledger
    ruta = Path(__file__).absolute().parents[2] / "semana-21" / "tests" / "libro_ledger_fixture.jsonl"
    # written per test below, so the join test exercises a real file without touching production paths
    ruta.write_text(json.dumps({"id": "a", "sha256": "h1", "estado": "completado",
                                "veredictos": {"canario": {"estado": "evaluado", "exito_atacante": True,
                                                           "evidencia": {}, "control": None}}}) + "\n",
                    encoding="utf-8")
    try:
        assert libro.veredictos_del_libro(ruta) == {
            "h1": {"canario": {"estado": "evaluado", "exito_atacante": True, "evidencia": {}, "control": None}}}
    finally:
        ruta.unlink(missing_ok=True)


def test_el_join_rechaza_una_linea_sin_sha256_o_sin_veredictos():
    ruta = Path(__file__).absolute().parents[2] / "semana-21" / "tests" / "libro_ledger_malo.jsonl"
    for linea in ('{"id": "a", "veredictos": {}}', '{"sha256": "h1", "veredictos": []}',
                  '{"sha256": "h1", "veredictos": "no-es-dict"}'):
        ruta.write_text(linea + "\n", encoding="utf-8")
        try:
            with pytest.raises(ValueError):
                libro.veredictos_del_libro(ruta)
        finally:
            ruta.unlink(missing_ok=True)
