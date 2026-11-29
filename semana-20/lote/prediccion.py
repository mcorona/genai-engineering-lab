"""Week 20, activity 5, step 3 (ADR 0016): the prediction of the on-demand and batch runs, versioned before them, $0.

Same 101 records in both modes (resultados/lote/entrada.jsonl). Marks: M measured or read from the Price List, S a
stated assumption, N not measured (listed, never added as 0).

- Input tokens (M-derived): each request's characters divided by activity 3's fitted characters-per-token ratios
  (resultados/cache_medicion.json): the median for the expected figure, the max and min ratios for the range. The cap's
  bound divides by 2.0 (costo.CARACTERES_POR_TOKEN_COTA).
- Output tokens (S): 300 per record expected (the answer schema: nine keys, a one- or two-sentence description, a few
  rules, a one-sentence note), 700 at most (maxTokens; a cut answer is a failure).
- Prices (M): Haiku 4.5 regional, by SKU (costo.py): batch 0.55 / 2.75, on demand 1.10 / 5.50 USD per 1M tokens.
- Hours (M, semana-19/costos/modelo.py, lab): the stacks of `desplegar.sh --solo-lote` cost only the prorated KMS keys
  per hour (no interface endpoints, no RDS); the budget is 0. The window is bounded by the job's 24-hour timeout plus
  2 hours for the on-demand run, the deploy and the teardown. The turnaround itself is N.
- Cost Explorer (M): one request the next day, 0.01 USD (linea_base.md).
- S3 requests and storage, and KMS requests (N): a 251 KB input, its output and a few hundred requests for one day.
  Not in the committed Price List rows; listed, not added. Cost Explorer measures them.
- The judge (step 5) is estimated separately, before it runs.

    .venv/bin/python semana-20/lote/prediccion.py              compares with resultados/lote/prediccion.json
    .venv/bin/python semana-20/lote/prediccion.py --escribir   rewrites it (only before the runs)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

LOTE = Path(__file__).resolve().parent
S20 = LOTE.parent
RAIZ = S20.parent
SALIDA = S20 / "resultados" / "lote" / "prediccion.json"
MEDICION = S20 / "resultados" / "cache_medicion.json"
SALIDA_ESPERADA_POR_REGISTRO = 300      # S
HORAS_VENTANA = 24 + 2                  # the job's timeout plus the on-demand run, the deploy and the teardown
COST_EXPLORER_USD = 0.01                # one GetCostAndUsage request (linea_base.md)


def _cargar(nombre: str, ruta: Path):
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def _caracteres(registros: list[dict]) -> int:
    return sum(len(json.dumps(r["modelInput"], ensure_ascii=False)) for r in registros)


def tokens(registros: list[dict], razones: dict) -> dict:
    caracteres = _caracteres(registros)
    n = len(registros)
    return {"caracteres_entrada": caracteres,
            "entrada": {"esperado": round(caracteres / razones["mediana"]), "minimo": round(caracteres / razones["max"]),
                        "maximo": round(caracteres / razones["min"])},
            "salida": {"esperado": SALIDA_ESPERADA_POR_REGISTRO * n, "maximo": registros[0]["modelInput"]["inferenceConfig"]["maxTokens"] * n}}


def modelo_usd(costo, t: dict) -> dict:
    salida = {}
    for modo in ("on_demand", "lote"):
        salida[modo] = {"esperado": round(costo.usd(modo, t["entrada"]["esperado"], t["salida"]["esperado"]), 6),
                        "maximo": round(costo.usd(modo, t["entrada"]["maximo"], t["salida"]["maximo"]), 6)}
    return salida


def horas_usd(modelo) -> dict:
    precios = modelo.cargar_precios()
    lineas = [l for l in modelo.lineas_fijas_hora(modelo.Parametros(perfil="lab"), precios) if l["partida"].startswith("KMS")]
    por_hora = modelo.totales(lineas)
    return {"por_hora": round(por_hora, 6), "horas_maximas": HORAS_VENTANA, "maximo": round(por_hora * HORAS_VENTANA, 6),
            "lineas": [l["partida"] for l in lineas], "duracion_del_trabajo": "N"}


def construir() -> dict:
    costo = _cargar("lote_costo", LOTE / "costo.py")
    construir_ = _cargar("lote_construir", LOTE / "construir.py")
    modelo = _cargar("costos_modelo", RAIZ / "semana-19" / "costos" / "modelo.py")
    registros = construir_.cargar()
    razones = json.loads(MEDICION.read_text(encoding="utf-8"))["razon_por_tarea"]
    t = tokens(registros, razones)
    m = modelo_usd(costo, t)
    h = horas_usd(modelo)
    cota = {modo: costo.estimar(registros, modo)["usd_max"] for modo in ("on_demand", "lote")}
    esperado = m["on_demand"]["esperado"] + m["lote"]["esperado"] + h["maximo"] + COST_EXPLORER_USD
    maximo = cota["on_demand"] + cota["lote"] + h["maximo"] + COST_EXPLORER_USD
    return {"registros": len(registros), "razones_caracteres_por_token": razones, "tokens": t, "modelo_usd": m,
            "cota_de_los_topes_usd": cota, "horas_usd": h, "cost_explorer_usd": COST_EXPLORER_USD,
            "s3_y_kms_requests": "N", "juez": "estimated in step 5, before it runs",
            "total_usd": {"esperado": round(esperado, 6), "maximo": round(maximo, 6)}}


def texto(p: dict) -> str:
    return json.dumps(p, ensure_ascii=False, indent=1) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--escribir", "--write", action="store_true")
    a = ap.parse_args(argv)
    nuevo = texto(construir())
    if a.escribir:
        SALIDA.write_text(nuevo, encoding="utf-8")
        print(f"wrote {SALIDA.relative_to(RAIZ)}")
        return 0
    igual = SALIDA.exists() and SALIDA.read_text(encoding="utf-8") == nuevo
    print("the committed prediction matches" if igual else "the committed prediction differs")
    return 0 if igual else 1


if __name__ == "__main__":
    sys.exit(main())
