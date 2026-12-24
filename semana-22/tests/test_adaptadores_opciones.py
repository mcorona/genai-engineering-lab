"""Week 22, activity 4: every adapter is chosen by one config value, AWS is the default, and a typo is an error ($0)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))

from adaptadores import estado, guardrail, modelo, secretos, trazas  # noqa: E402

ADAPTADORES = [
    (modelo, "PROVEEDOR_MODELO", ("aws", "vertex", "gemini")),
    (guardrail, "PROVEEDOR_GUARDARRAIL", ("aws", "modelarmor", "ninguno")),
    (estado, "PROVEEDOR_ESTADO", ("aws", "firestore")),
    (secretos, "PROVEEDOR_SECRETOS", ("aws", "archivo")),
    (trazas, "PROVEEDOR_TRAZAS", ("aws", "gcp")),
]


@pytest.mark.parametrize("adaptador, variable, proveedores", ADAPTADORES, ids=[v for _, v, _ in ADAPTADORES])
def test_aws_por_omision_y_un_valor_desconocido_falla(adaptador, variable, proveedores):
    assert adaptador.proveedor({}) == adaptador.proveedor({variable: ""}) == "aws"
    assert [adaptador.proveedor({variable: p}) for p in proveedores] == list(proveedores)
    with pytest.raises(RuntimeError, match=variable):
        adaptador.proveedor({variable: "otro"})
    with pytest.raises(ValueError):
        adaptador.crear("otro")
