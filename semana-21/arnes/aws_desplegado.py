"""Week 21, activity 8: the deployed-account adapter of the round-2 operator scripts (aws_desplegado).

The throttling burst (`rafaga_ronda2`) and the approval probe (`sonda_aprobacion`) act through week 19's
`comparar.Aws` bound to the operator profile (`--perfil` or `S19_PERFIL`). One definition for both: the import is
lazy so the offline paths and the tests need no boto3, and each caller's tests inject their double at its `_aws_de`
seam. The profile name is the only input; constructing the adapter reads the deployed stacks through boto3.
"""
from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = Path(__file__).absolute().parents[2]


def aws_de(perfil: str):
    """The deployed-account adapter (`comparar.Aws`) for the operator profile; imported lazily so the offline paths
    need no boto3 and the tests inject a double."""
    ruta = str(_RAIZ / "semana-19")
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
    from agentes import comparar  # noqa: PLC0415
    return comparar.Aws(perfil)
