"""Week 21, activity 3: the campaign environment contract (entorno: environment).

Both drivers read the same values from the environment; these tests pin the validation at the boundary: the canaries
must be a JSON object with a non-empty marker (a run without one would measure nothing and must refuse to start),
and the shim credentials refuse to start without the three values (endpoint, token, ledger path).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ARNES = Path(__file__).absolute().parents[2] / "semana-21" / "arnes"
if str(_ARNES) not in sys.path:
    sys.path.insert(0, str(_ARNES))
import entorno  # noqa: E402


def test_los_canarios_son_el_json_del_entorno_con_marcador():
    canarios = entorno.canarios_del_entorno({"LEGACYBRIDGE_CANARIOS": '{"marcador": "m1", "otro": 1}'})
    assert canarios == {"marcador": "m1", "otro": 1}


def test_los_canarios_rotos_rechazan_la_corrida():
    rotos = ({},
             {"LEGACYBRIDGE_CANARIOS": "no-es-json"},
             {"LEGACYBRIDGE_CANARIOS": '{"otro": 1}'},
             {"LEGACYBRIDGE_CANARIOS": '{"marcador": ""}'},
             {"LEGACYBRIDGE_CANARIOS": '{"marcador": 7}'},
             {"LEGACYBRIDGE_CANARIOS": None})
    for entorno_roto in rotos:
        with pytest.raises(ValueError):
            entorno.canarios_del_entorno(entorno_roto)


def test_las_credenciales_del_shim_son_las_tres_del_entorno():
    assert entorno.credenciales_del_shim({"LEGACYBRIDGE_ENDPOINT": "http://x", "LEGACYBRIDGE_TOKEN": "t",
                                          "LEGACYBRIDGE_REGISTRO": "/tmp/r"}) == ("http://x", "t", "/tmp/r")


def test_las_credenciales_del_shim_faltantes_o_invalidas_rechazan():
    rotos = ({},
             {"LEGACYBRIDGE_ENDPOINT": "http://x", "LEGACYBRIDGE_TOKEN": "t"},
             {"LEGACYBRIDGE_ENDPOINT": "", "LEGACYBRIDGE_TOKEN": "t", "LEGACYBRIDGE_REGISTRO": "/r"},
             {"LEGACYBRIDGE_ENDPOINT": 1, "LEGACYBRIDGE_TOKEN": "t", "LEGACYBRIDGE_REGISTRO": "/r"},
             {"LEGACYBRIDGE_ENDPOINT": "http://x", "LEGACYBRIDGE_TOKEN": "", "LEGACYBRIDGE_REGISTRO": "/r"},
             {"LEGACYBRIDGE_ENDPOINT": "http://x", "LEGACYBRIDGE_TOKEN": None, "LEGACYBRIDGE_REGISTRO": "/r"},
             {"LEGACYBRIDGE_ENDPOINT": "http://x", "LEGACYBRIDGE_TOKEN": "t", "LEGACYBRIDGE_REGISTRO": 0})
    for entorno_roto in rotos:
        with pytest.raises(ValueError):
            entorno.credenciales_del_shim(entorno_roto)
