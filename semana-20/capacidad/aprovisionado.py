"""Week 20, activity 6, step 6: provisioned throughput priced, not bought. Offline, $0.

    .venv/bin/python semana-20/capacidad/aprovisionado.py [--salida|--output semana-20/resultados/capacidad/aprovisionado.json]

The monthly cost of Haiku 4.5 (the model in force) at three client volumes, for each way to buy it in us-east-1:
- on demand through the cross-region profile, regional (Geo, `us.`, the configuration in force) and global;
- latency-optimized and provisioned throughput by model units: not offered for Haiku 4.5 (the evidence says why);
- the Reserved tier, 1 and 3 months, Geo and global, at its minimum size (100,000 input TPM, 10,000 output TPM).
Then the break-even volume of each reservation against on demand of the same geography, and the recommendation.

Inputs (all committed): the prices and rules in resultados/capacidad/aprovisionado_precios.json (Price List by SKU,
documentation with links), the cache run's main phase (resultados/cache_detalle.jsonl, mean tokens per query), the
quotas (resultados/capacidad/cuotas.json) and the month of semana-19/costos/modelo.py.

What the numbers assume (each says so in the output):
- a question's tokens are the cache run's mean; a month is DIAS_MES days of HORAS_MES hours;
- the queries of a day arrive evenly over `horas_dia` hours (the quotation's 8 h stack day). A reservation is billed
  for every hour, used or not; the load above it overflows to on demand (documented);
- under a reservation, cache reads do not count toward its TPM and their price is not stated (N): they are taken at
  the on-demand cache-read price, so a reservation is not credited with tokens it does not carry.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
RAIZ = S20.parent
sys.path.insert(0, str(RAIZ / "semana-19"))
from costos.modelo import DIAS_MES, HORAS_MES  # noqa: E402

PRECIOS = S20 / "resultados" / "capacidad" / "aprovisionado_precios.json"
DETALLE = S20 / "resultados" / "cache_detalle.jsonl"
CUOTAS = S20 / "resultados" / "capacidad" / "cuotas.json"
SALIDA = S20 / "resultados" / "capacidad" / "aprovisionado.json"

VOLUMENES = (10, 100, 1000)   # queries per day: the quotation's 100 (semana-19/resultados/cotizacion.md), and x10 / /10
HORAS_DIA = 8.0               # the quotation's stack day
GEOGRAFIAS = ("geo", "global")
PLAZOS = ("1_mes", "3_meses")
TOKENS = ("entrada", "salida", "cache_lectura", "cache_escritura")


def tokens_medios(filas: list[dict]) -> dict[str, float]:
    """Mean tokens per question of the main phase."""
    principal = [f for f in filas if f["fase"] != "calentamiento"]
    if not principal:
        raise ValueError("no main-phase rows")
    return {t: round(statistics.fmean(f[f"tokens_{t}"] for f in principal), 4) for t in TOKENS}


def costo_consulta(t: dict[str, float], od: dict) -> float:
    """On-demand USD per question, prices per 1M tokens."""
    return (t["entrada"] * od["entrada"]["usd"] + t["salida"] * od["salida"]["usd"]
            + t["cache_lectura"] * od["cache_lectura"]["usd"]
            + t["cache_escritura"] * od["cache_escritura_5m"]["usd"]) / 1e6


def carga_tpm(consultas_dia: float, t: dict[str, float], horas_dia: float) -> dict[str, float]:
    """Mean tokens per minute while the day's questions arrive, as the Reserved tier counts them: input plus cache
    writes, and output. Cache reads do not count."""
    minutos = horas_dia * 60
    return {"entrada": consultas_dia * (t["entrada"] + t["cache_escritura"]) / minutos,
            "salida": consultas_dia * t["salida"] / minutos}


def reserva_mes(res: dict, minimo_entrada: int, minimo_salida: int) -> float:
    """USD per month of the minimum reservation: billed every hour, per 1K TPM."""
    return (minimo_entrada / 1000 * res["entrada"]["usd"] + minimo_salida / 1000 * res["salida"]["usd"]) * HORAS_MES


def desborde(carga: float, reservado: float) -> float:
    """Share of the tokens above the reservation, which overflow to on demand."""
    return 0.0 if carga <= reservado else (carga - reservado) / carga


def reservado_mes(consultas_dia: float, t: dict, precios: dict, plazo: str, g: str, horas_dia: float) -> float:
    """USD per month of the minimum reservation at this volume: its fixed term, the cache reads at on demand (N), and
    the tokens above it, which overflow to on demand (cache writes and input together on the input side)."""
    res, od = precios["reservado"], precios["bajo_demanda"][g]
    carga = carga_tpm(consultas_dia, t, horas_dia)
    consultas_mes = consultas_dia * DIAS_MES
    entrada_od = (t["entrada"] * od["entrada"]["usd"] + t["cache_escritura"] * od["cache_escritura_5m"]["usd"]) / 1e6
    salida_od = t["salida"] * od["salida"]["usd"] / 1e6
    lecturas_od = t["cache_lectura"] * od["cache_lectura"]["usd"] / 1e6
    return (reserva_mes(res[plazo][g], res["minimo_tpm_entrada"], res["minimo_tpm_salida"])
            + consultas_mes * (lecturas_od + desborde(carga["entrada"], res["minimo_tpm_entrada"]) * entrada_od
                               + desborde(carga["salida"], res["minimo_tpm_salida"]) * salida_od))


def bajo_demanda_mes(consultas_dia: float, t: dict, precios: dict, g: str) -> float:
    return consultas_dia * DIAS_MES * costo_consulta(t, precios["bajo_demanda"][g])


def opciones(consultas_dia: float, t: dict, precios: dict, horas_dia: float = HORAS_DIA, geografia: str = "geo") -> dict:
    """Monthly USD of each option at this volume. None where the option is not offered for the model."""
    salida = {}
    for g in GEOGRAFIAS:
        salida[f"bajo_demanda_{g}"] = round(bajo_demanda_mes(consultas_dia, t, precios, g), 6)
        for plazo in PLAZOS:
            salida[f"reservado_{plazo}_{g}"] = round(reservado_mes(consultas_dia, t, precios, plazo, g, horas_dia), 6)
    salida["latencia_optimizada"] = None
    salida["aprovisionado_por_unidades"] = None
    carga = carga_tpm(consultas_dia, t, horas_dia)
    return {"consultas_dia": consultas_dia, "carga_tpm": {k: round(v, 4) for k, v in carga.items()},
            "usd_mes": salida, "mas_barata": mas_barata(salida), "recomendacion": mas_barata(salida, geografia)}


def mas_barata(usd_mes: dict, geografia: str | None = None) -> str:
    """The cheapest option offered, within one geography if given. Global routes a request to any commercial Region,
    so it is the client's call; the recommendation stays in the geography in force (Geo, the US) unless told."""
    ofrecidas = {k: v for k, v in usd_mes.items() if v is not None and (geografia is None or k.endswith(f"_{geografia}"))}
    return min(ofrecidas, key=ofrecidas.get)


def saturacion(t: dict, precios: dict, horas_dia: float) -> float:
    """Queries per day at which the minimum reservation is full on both sides; past it, reserved and on demand grow
    by the same amount per question, so the gap between them stops changing."""
    res = precios["reservado"]
    minutos = horas_dia * 60
    return max(res["minimo_tpm_entrada"] * minutos / (t["entrada"] + t["cache_escritura"]),
               res["minimo_tpm_salida"] * minutos / t["salida"])


def equilibrio(t: dict, precios: dict, horas_dia: float, cuota_qpm: float) -> dict:
    """Queries per day at which each minimum reservation costs what on demand of its geography costs, or None when it
    never does: the gap reserved minus on demand only shrinks until the reservation is full, so if it is still
    positive there, no volume closes it."""
    v_lleno = saturacion(t, precios, horas_dia)
    salida = {}
    for g in GEOGRAFIAS:
        for plazo in PLAZOS:
            brecha = lambda v: reservado_mes(v, t, precios, plazo, g, horas_dia) - bajo_demanda_mes(v, t, precios, g)  # noqa: E731
            fijo = reservado_mes(0, t, precios, plazo, g, horas_dia)
            if brecha(v_lleno) > 0:
                salida[f"reservado_{plazo}_{g}"] = {
                    "usd_mes_reserva_minima": round(fijo, 2), "consultas_dia": None,
                    "brecha_usd_mes_con_la_reserva_llena": round(brecha(v_lleno), 2)}
                continue
            bajo, alto = 0.0, v_lleno
            for _ in range(100):
                medio = (bajo + alto) / 2
                bajo, alto = (medio, alto) if brecha(medio) > 0 else (bajo, medio)
            salida[f"reservado_{plazo}_{g}"] = {
                "usd_mes_reserva_minima": round(fijo, 2), "consultas_dia": round(alto, 1),
                "cabe_en_la_cuota_de_hoy": alto <= cuota_qpm * 60 * horas_dia}
    return {"consultas_dia_con_la_reserva_llena": round(v_lleno, 1), "por_opcion": salida}


def cuota_qpm(cuotas: dict, filas: list[dict]) -> float:
    """Queries per minute today's requests quota sustains at the main phase's mean model calls per question (the
    throttling of ADR 0017 uses the p95; the mean is the generous bound for a volume)."""
    llamadas = statistics.fmean(f["pasos"] for f in filas if f["fase"] != "calentamiento")
    return cuotas["bedrock"]["L-CCA5DF70"]["valor"] / llamadas


def calcular(precios: dict, filas: list[dict], cuotas: dict, volumenes=VOLUMENES, horas_dia: float = HORAS_DIA) -> dict:
    t = tokens_medios(filas)
    qpm = cuota_qpm(cuotas, filas)
    return {
        "modelo": precios["modelo"], "fecha_precios": precios["fecha"],
        "supuestos": {"tokens_por_consulta": t, "dias_mes": DIAS_MES, "horas_mes": HORAS_MES, "horas_dia": horas_dia,
                      "volumenes": list(volumenes), "cuota_consultas_por_minuto": round(qpm, 4),
                      "cache_lectura_bajo_reserva": "N: taken at the on-demand cache-read price"},
        "por_volumen": [opciones(v, t, precios, horas_dia) for v in volumenes],
        "equilibrio": {"horas_dia": equilibrio(t, precios, horas_dia, qpm),
                       "24_horas_pareja": equilibrio(t, precios, 24.0, qpm)},
        "no_ofrecido": {"latencia_optimizada": precios["latencia_optimizada"]["haiku_4_5"],
                        "aprovisionado_por_unidades": "Haiku 4.5 supports INFERENCE_PROFILE only (M), and the "
                                                      "provisioned-throughput models list no Claude 4.x (D)"},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--salida", "--output", type=Path, default=SALIDA)
    a = ap.parse_args(argv)
    precios = json.loads(PRECIOS.read_text(encoding="utf-8"))
    filas = [json.loads(l) for l in DETALLE.read_text(encoding="utf-8").splitlines() if l.strip()]
    r = calcular(precios, filas, json.loads(CUOTAS.read_text(encoding="utf-8")))
    a.salida.write_text(json.dumps(r, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"por_volumen": [(x["consultas_dia"], x["mas_barata"], x["recomendacion"]) for x in r["por_volumen"]],
                      "equilibrio": {e: {k: v["consultas_dia"] for k, v in r["equilibrio"][e]["por_opcion"].items()}
                                     for e in r["equilibrio"]}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
