"""Week 20, activity 5: the one Cost Explorer call (Manuel's OK of 2026-12-01; plan B of 2026-12-05, batch refused).

    .venv/bin/python semana-20/lote/cost_explorer.py          simulation: prints the request, no AWS call
    .venv/bin/python semana-20/lote/cost_explorer.py --si     the one call (semana19-lectura, 0.01 USD)

Activity 4's script (ruteo/costo_infra.py) with this activity's window: 2026-11-30 UTC, which holds all three of its
cycles (the on-demand run from 00:51 UTC, the judge, and the second batch try), and its own ledger and result.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("ruteo_costo_infra", S20 / "ruteo" / "costo_infra.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

VENTANA = C.Ventana("2026-11-30", "2026-12-01", S20 / "resultados" / "lote" / "cost_explorer.json",
                    S20 / "resultados" / "lote" / "cost_explorer_llamadas.json")


if __name__ == "__main__":
    raise SystemExit(C.main(ventana=VENTANA))
