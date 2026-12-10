"""Week 20, activity 10, step 4: the week's total from Cost Explorer, in one call, with Manuel's OK (2026-12-10).

    .venv/bin/python semana-20/cierre/costo_semana.py          simulation: prints the request, no AWS call
    .venv/bin/python semana-20/cierre/costo_semana.py --si     the one call (semana19-lectura, 0.01 USD)

Week 19's script (`semana-19/costos/costo_semana.py`) run over week 20's window, ledger and output: the whole
account, MONTHLY, UnblendedCost, grouped by SERVICE and RECORD_TYPE. Usage is the gross, credits are reported apart, and gross plus credits is the net.
A Cost Explorer call groups by two keys at most, so the split by the tags `proyecto` and `componente` is not in this
call: each activity's own call holds it (resultados/costo_semana.md lists them).

The window starts on 2026-11-24 UTC, the day after week 19's call ended. Week 19's call already holds 2026-11-23, the
day week 20's corrected run (activity 1) ran, from 22:36 to 22:46 UTC, so that run's cost is reported from its spans,
not from this call. The window ends after 2026-12-10, the day of activity 10.

`resultados/costo_semana_llamadas.json` is the ledger: the call is recorded before it is made, and the script refuses
to run once one is recorded. The result goes to `resultados/costo_semana.json`, and is refused if it holds a 12-digit
number (an account ID must not reach the repository).
"""
from __future__ import annotations

import sys
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
if str(S20.parent / "semana-19") not in sys.path:
    sys.path.append(str(S20.parent / "semana-19"))   # last, for comun (shared): never ahead of what is already there

from comun.cargar import cargar  # noqa: E402

SALIDA = S20 / "resultados" / "costo_semana.json"
REGISTRO = S20 / "resultados" / "costo_semana_llamadas.json"

# The call, the summary, the one-call ledger and the account-ID guard.
S19 = cargar("costo_semana_19", S20.parent / "semana-19" / "costos" / "costo_semana.py")
INICIO, FIN = S19.FIN, "2026-12-11"   # [2026-11-24, 2026-12-11): through 2026-12-10 UTC


def main(argv=None, cliente=None, registro: Path = REGISTRO, salida: Path = SALIDA) -> int:
    return S19.main(argv, cliente, inicio=INICIO, fin=FIN, registro=registro, salida=salida,
                    descripcion=__doc__.split("\n\n")[0])


if __name__ == "__main__":
    raise SystemExit(main())
