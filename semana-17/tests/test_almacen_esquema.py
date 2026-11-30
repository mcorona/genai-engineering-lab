"""The approvals store's schema name is the one value that reaches its SQL as text, not as a parameter.

`Almacen` puts the schema into every statement (`{s}.solicitudes`, `DROP SCHEMA ... {s}`), and `correr_eval.py`
takes it from `--esquema` on the command line. The constructor is the boundary: it accepts only a plain lowercase
identifier and refuses anything else before any connection is opened. These tests pin that refusal (sec-mode:
validate at the boundary, reject, never sanitize and continue). No database is needed.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aprobaciones.almacen import Almacen  # noqa: E402

HOSTILES = [
    "hitl; DROP SCHEMA legado CASCADE; --",
    'hitl"."solicitudes',
    "legado.artmst",
    "hitl --",
    "hitl\n",
    "Hitl",
    "1hitl",
    "",
    "h" * 42,
    "hitl’",
]


@pytest.mark.parametrize("esquema", HOSTILES)
def test_un_nombre_de_esquema_que_no_es_identificador_simple_se_rechaza(esquema):
    with pytest.raises(ValueError, match="plain lowercase identifier"):
        Almacen("postgresql://nadie@localhost/nada", esquema=esquema)


@pytest.mark.parametrize("esquema", ["hitl", "hitl_eval_0a1b2c3d", "_x", "h" * 41])
def test_un_identificador_simple_se_acepta_y_es_el_que_usan_las_consultas(esquema):
    assert Almacen("postgresql://nadie@localhost/nada", esquema=esquema).s == esquema
