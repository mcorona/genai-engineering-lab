"""Week 20, activity 4: what R0 and R1 cost in Cost Explorer, in one call, only with Manuel's OK (given 2026-12-04).

    .venv/bin/python semana-20/ruteo/costo_infra.py          simulation: prints the request, no AWS call
    .venv/bin/python semana-20/ruteo/costo_infra.py --si     the one call (semana19-lectura, 0.01 USD)

One GetCostAndUsage call, DAILY, UnblendedCost, filtered by the tag proyecto=semana19 and grouped by the tag
componente and USAGE_TYPE (the same shape as activity 3's, atribucion/corrida.py), over 2026-11-28 and 2026-11-29 UTC:
R0 ran from the Mac around 00:50-01:16 UTC on 11-28, and R1's two deploy-and-teardown cycles between about 18:50 UTC
on 11-28 and 03:40 UTC on 11-29. A usage type with "token" in its name is the model; the rest is infrastructure.

`resultados/ruteo/cost_explorer_llamadas.json` is the ledger (week 19's costo_semana.llamada_registrada): the call is
recorded before it is made, and the script refuses to run once one is recorded. The result goes to `resultados/ruteo/cost_explorer.json`, and is refused if it
holds a 12-digit number (an account ID must not reach the repository).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import NamedTuple
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
if str(S20.parent / "semana-19") not in sys.path:
    sys.path.append(str(S20.parent / "semana-19"))   # last, for comun (shared): never ahead of what is already there

from comun.cargar import cargar  # noqa: E402

MAX_LLAMADAS = 1
SIN_ETIQUETA = "(sin etiqueta)"
CUENTA = re.compile(r"(?<!\d)\d{12}(?!\d)")

_COSTO_SEMANA = cargar("costo_semana", S20.parent / "semana-19" / "costos" / "costo_semana.py")   # the one-call ledger


class Ventana(NamedTuple):
    """One call's UTC days (end exclusive), where its result goes and its own ledger."""
    inicio: str
    fin: str
    salida: Path
    registro: Path


R1 = Ventana("2026-11-28", "2026-11-30", S20 / "resultados" / "ruteo" / "cost_explorer.json",
             S20 / "resultados" / "ruteo" / "cost_explorer_llamadas.json")   # 11-28 and 11-29 UTC


def solicitud(v: Ventana = R1) -> dict:
    return {"TimePeriod": {"Start": v.inicio, "End": v.fin}, "Granularity": "DAILY", "Metrics": ["UnblendedCost"],
            "Filter": {"Tags": {"Key": "proyecto", "Values": ["semana19"]}},
            "GroupBy": [{"Type": "TAG", "Key": "componente"}, {"Type": "DIMENSION", "Key": "USAGE_TYPE"}]}


def es_modelo(tipo_de_uso: str) -> bool:
    return "token" in tipo_de_uso.lower()


def _dia(periodo: dict) -> dict:
    filas, modelo, infra = [], 0.0, {}
    for g in periodo.get("Groups", []):
        etiqueta, uso = g["Keys"]
        componente = etiqueta.split("$", 1)[1] or SIN_ETIQUETA
        usd = float(g["Metrics"]["UnblendedCost"]["Amount"])
        filas.append({"componente": componente, "tipo_de_uso": uso, "usd": usd})
        if es_modelo(uso):
            modelo += usd
        else:
            infra[componente] = round(infra.get(componente, 0.0) + usd, 10)
    return {"dia": periodo["TimePeriod"]["Start"], "estimado": periodo.get("Estimated"),
            "modelo_usd": round(modelo, 10), "infra_usd": round(sum(infra.values()), 10),
            "infra_por_componente_usd": dict(sorted(infra.items())), "filas": filas}


def resumen(respuesta: dict, v: Ventana = R1) -> dict:
    dias = [_dia(p) for p in respuesta["ResultsByTime"]]
    return {"solicitud": solicitud(v), "dias": dias,
            "total": {"modelo_usd": round(sum(d["modelo_usd"] for d in dias), 10),
                      "infra_usd": round(sum(d["infra_usd"] for d in dias), 10)}}


def escribir(r: dict, ruta: Path) -> Path:
    texto = json.dumps(r, indent=2) + "\n"
    if CUENTA.search(texto):
        raise SystemExit("The result holds a 12-digit number (an account ID?): nothing was written.")
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def correr(cliente, ruta_registro: Path, v: Ventana = R1) -> dict:
    return resumen(_COSTO_SEMANA.llamada_registrada(cliente, ruta_registro, solicitud(v), MAX_LLAMADAS), v)


def main(argv=None, cliente=None, ventana: Ventana = R1) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--si", "--yes", action="store_true", help="make the one call (by default only prints it)")
    a = ap.parse_args(argv)
    if not a.si:
        print(json.dumps(solicitud(ventana), indent=2))
        print("Simulation: no AWS calls were made. Add --si (--yes) for the one call (0.01 USD).")
        return 0
    if cliente is None:  # pragma: no cover - the real client
        import boto3  # noqa: PLC0415
        cliente = boto3.Session(profile_name=os.environ.get("S19_PERFIL", "semana19-lectura"),
                                region_name="us-east-1").client("ce")
    r = correr(cliente, ventana.registro, ventana)
    escribir(r, ventana.salida)
    print(json.dumps({"dias": [{k: d[k] for k in ("dia", "estimado", "modelo_usd", "infra_usd")} for d in r["dias"]],
                      "total": r["total"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
