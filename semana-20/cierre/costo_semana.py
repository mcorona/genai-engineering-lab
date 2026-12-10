"""Week 20, activity 10, step 4: the week's total from Cost Explorer, in one call, with Manuel's OK (2026-12-10).

    .venv/bin/python semana-20/cierre/costo_semana.py          simulation: prints the request, no AWS call
    .venv/bin/python semana-20/cierre/costo_semana.py --si     the one call (semana19-lectura, 0.01 USD)

Week 19's call (`semana-19/costos/costo_semana.py`) over week 20's window: the whole account, MONTHLY, UnblendedCost,
grouped by SERVICE and RECORD_TYPE. Usage is the gross, credits are reported apart, and gross plus credits is the net.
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

import argparse
import importlib.util
import json
import os
import re
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
SALIDA = S20 / "resultados" / "costo_semana.json"
REGISTRO = S20 / "resultados" / "costo_semana_llamadas.json"
CUENTA = re.compile(r"(?<!\d)\d{12}(?!\d)")


def _cargar_semana_19():
    spec = importlib.util.spec_from_file_location("costo_semana_19", S20.parent / "semana-19" / "costos" / "costo_semana.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


S19 = _cargar_semana_19()   # the request, the summary and the shared one-call ledger
INICIO, FIN = S19.FIN, "2026-12-11"   # [2026-11-24, 2026-12-11): through 2026-12-10 UTC


def solicitud() -> dict:
    return S19.solicitud(INICIO, FIN)


def correr(cliente, registro: Path = REGISTRO) -> dict:
    return S19.resumen(S19.llamada_registrada(cliente, registro, solicitud()), INICIO, FIN)


def escribir(resultado: dict, salida: Path = SALIDA) -> None:
    texto = json.dumps(resultado, ensure_ascii=False, indent=2) + "\n"
    if CUENTA.search(texto):
        raise ValueError("the result holds a 12-digit number: not written")
    salida.write_text(texto, encoding="utf-8")


def main(argv=None, cliente=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--si", "--yes", action="store_true", help="make the one call (by default only prints it)")
    a = ap.parse_args(argv)
    if not a.si:
        print(json.dumps(solicitud(), ensure_ascii=False, indent=2))
        print("Simulation: no AWS calls were made.")
        return 0
    if cliente is None:   # pragma: no cover - the live call
        import boto3
        cliente = boto3.Session(profile_name=os.environ.get("S19_PERFIL", "semana19-lectura"),
                                region_name="us-east-1").client("ce")
    r = correr(cliente)
    escribir(r)
    print(json.dumps({k: r[k] for k in ("bruto_usd", "otros_tipos_usd", "neto_usd", "estimado")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
