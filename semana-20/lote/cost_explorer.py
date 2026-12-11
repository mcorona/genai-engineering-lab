"""Week 20, activity 5: the one Cost Explorer call (Manuel's OK of 2026-12-01; plan B of 2026-12-05, batch refused).

    .venv/bin/python semana-20/lote/cost_explorer.py          simulation: prints the request, no AWS call
    .venv/bin/python semana-20/lote/cost_explorer.py --si     the one call (semana19-lectura, 0.01 USD)

Activity 4's script (ruteo/costo_infra.py) with this activity's window: 2026-11-30 UTC, which holds all three of its
cycles (the on-demand run from 00:51 UTC, the judge, and the second batch try), and its own ledger and result.
"""
from __future__ import annotations

import sys
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
if str(S20.parent / "semana-19") not in sys.path:
    sys.path.append(str(S20.parent / "semana-19"))   # last, for comun (shared): never ahead of what is already there
from comun.cargar import cargar  # noqa: E402

C = cargar("ruteo_costo_infra", S20 / "ruteo" / "costo_infra.py")

VENTANA = C.Ventana("2026-11-30", "2026-12-01", S20 / "resultados" / "lote" / "cost_explorer.json",
                    S20 / "resultados" / "lote" / "cost_explorer_llamadas.json")


if __name__ == "__main__":
    raise SystemExit(C.main(ventana=VENTANA))
