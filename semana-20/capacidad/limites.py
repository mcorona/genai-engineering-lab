"""Week 20, activity 6 (H1, H4): the HTTP API's throttling per route, the agent's reserved concurrency and its
deadlines, derived from the model quota and the measured steps. Offline, $0. ADR 0017 holds the reasoning.

    .venv/bin/python semana-20/capacidad/limites.py [--perfil lab|prod]     prints the values for spike/perfiles.json

Inputs (all committed):
- the cache run's per-query detail (resultados/cache_detalle.jsonl: caching on, router off, the current
  configuration), main phase only;
- the quotas read from Service Quotas (resultados/capacidad/cuotas.json), with how Bedrock counts a request against
  tokens per minute (cache reads do not count; output counts 5 times);
- the parameters of each profile in semana-19/spike/perfiles.json (`capacidad.parametros`).

The math, per profile:
1. Queries per minute the model quota sustains, two bounds: requests (quota RPM / model calls per query at the
   percentile) and tokens (quota TPM / quota tokens per query at the percentile). The lower one binds.
2. POST /consultas: that bound times the margin, per second; its burst is the agent's concurrency.
3. The agent's reserved concurrency: enough to run that rate at the percentile latency, so no event waits in
   Lambda's queue while the API admits it.
4. GET /consultas/{id}: each question in flight polls once per `sondeo_s`, with a slack factor.
5. POST and GET /aprobaciones/{id} and the stage's default route: a person deciding, `aprobaciones_rps`.
6. Deadlines: the loop stops early enough that its longest measured step (times a factor) and the final write still
   end before the Lambda timeout; a question still `en_curso` after the event's maximum age, the timeout and a margin
   can no longer be running.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
RAIZ = S20.parent
sys.path.insert(0, str(RAIZ / "semana-19"))
from costos.modelo import percentil  # noqa: E402

DETALLE = S20 / "resultados" / "cache_detalle.jsonl"
CUOTAS = S20 / "resultados" / "capacidad" / "cuotas.json"
PERFILES = RAIZ / "semana-19" / "spike" / "perfiles.json"
# Reserved concurrency of the stack's other functions (semana-19/infra/cdk/app.py: loader 1, guardrail creator 1,
# pre-token 2, token registration 2, order writer 2, tools 2, approval 2). The agent's and the questions function's
# come from this module.
OTRAS_RESERVADAS = 12
EDAD_MINIMA_S, EDAD_MAXIMA_S = 60, 21_600          # MaximumEventAgeInSeconds range (Lambda API reference)
TIMEOUT_MAXIMO_S = 900                              # Lambda's maximum timeout
RUTAS = ("POST /consultas", "GET /consultas/{id}", "POST /aprobaciones/{id}", "GET /aprobaciones/{id}", "$default")


@dataclass(frozen=True)
class Medicion:
    llamadas_mediana: float
    llamadas_p95: float
    llamadas_max: int
    tokens_cuota_p95: float
    tokens_cuota_max: int
    latencia_p95_s: float
    paso_max_s: float


def tokens_cuota(f: dict, burndown: int) -> int:
    """What one query takes from the tokens-per-minute quota: uncached input, cache writes, and output times the
    burndown rate. Cache reads are not counted (quotas-token-burndown)."""
    return f["tokens_entrada"] + f["tokens_cache_escritura"] + burndown * f["tokens_salida"]


def medir(filas: list[dict], p: float, *, burndown: int) -> Medicion:
    principales = [f for f in filas if f.get("fase") == "principal"]
    if not principales:
        raise ValueError("no main-phase rows to measure")
    # A corrected answer (week 26) is one more call in the same step.
    llamadas = [max(f["pasos"], len(f.get("pasos_modelo") or [])) for f in principales]
    tokens = [tokens_cuota(f, burndown) for f in principales]
    pasos_s = [x["ms"] / 1000 for f in principales for x in f.get("pasos_modelo") or []]
    return Medicion(llamadas_mediana=float(statistics.median(llamadas)), llamadas_p95=round(percentil(llamadas, p), 4),
                    llamadas_max=max(llamadas), tokens_cuota_p95=round(percentil(tokens, p), 1),
                    tokens_cuota_max=max(tokens), latencia_p95_s=round(percentil([f["latencia_s"] for f in principales], p), 4),
                    paso_max_s=round(max(pasos_s), 4) if pasos_s else 0.0)


def cotas(m: Medicion, cuotas: dict) -> dict:
    """Queries per minute each quota sustains."""
    return {"solicitudes_qpm": round(cuotas["rpm"] / m.llamadas_p95, 4),
            "tokens_qpm": round(cuotas["tpm"] / m.tokens_cuota_p95, 4)}


def _validar(par: dict) -> None:
    if not EDAD_MINIMA_S <= par["edad_maxima_evento_s"] <= EDAD_MAXIMA_S:
        raise ValueError(f"edad_maxima_evento_s outside {EDAD_MINIMA_S}..{EDAD_MAXIMA_S}")
    if not 0 < par["margen_cuota"] <= 1:
        raise ValueError("margen_cuota must be in (0, 1]")
    if par["timeout_agente_s"] > TIMEOUT_MAXIMO_S:      # the lower end is the deadline's check in calcular
        raise ValueError(f"timeout_agente_s above {TIMEOUT_MAXIMO_S}")
    if par["sondeo_s"] <= 0 or par["holgura_sondeo"] <= 0 or par["aprobaciones_rps"] <= 0:
        raise ValueError("sondeo_s, holgura_sondeo and aprobaciones_rps must be positive")


def calcular(par: dict, m: Medicion, cuotas: dict) -> dict:
    _validar(par)
    c = cotas(m, cuotas)
    manda = min(c, key=c.get)
    qpm = par["margen_cuota"] * c[manda]
    agente = math.ceil(qpm * m.latencia_p95_s / 60)
    get_rps = agente * (1 / par["sondeo_s"]) * par["holgura_sondeo"]
    humano = {"rate": par["aprobaciones_rps"], "burst": math.ceil(2 * par["aprobaciones_rps"])}  # >= 1: the rate is positive
    paso = math.ceil(m.paso_max_s * par["factor_paso"])
    plazo = par["timeout_agente_s"] - paso - par["escritura_s"]
    if plazo <= 0:
        raise ValueError("the timeout leaves no time for the loop")
    return {
        "medicion": asdict(m),
        "cotas_qpm": c,
        "cota_que_manda": manda,
        "throttling": {
            "POST /consultas": {"rate": round(qpm / 60, 4), "burst": agente},
            "GET /consultas/{id}": {"rate": round(get_rps, 4), "burst": int(2 * get_rps)},
            "POST /aprobaciones/{id}": humano,
            "GET /aprobaciones/{id}": dict(humano),
            "$default": dict(humano),
        },
        "concurrencia": {"agente": agente, "consultas": par["concurrencia_consultas"]},
        "plazo_bucle_s": plazo,
        "edad_maxima_evento_s": par["edad_maxima_evento_s"],
        "vencimiento_en_curso_s": par["edad_maxima_evento_s"] + par["timeout_agente_s"] + par["margen_lectura_s"],
    }


def cuotas_del_archivo(ruta: Path = CUOTAS) -> dict:
    d = json.loads(ruta.read_text(encoding="utf-8"))
    b = d["bedrock"]
    return {"rpm": b["L-CCA5DF70"]["valor"], "tpm": b["L-58BE175A"]["valor"],
            "burndown_salida": b["conteo_tpm"]["burndown_salida"]}


def desde_archivos(perfil: str = "lab") -> dict:
    par = json.loads(PERFILES.read_text(encoding="utf-8"))[perfil]["capacidad"]["parametros"]
    cuotas = cuotas_del_archivo()
    filas = [json.loads(l) for l in DETALLE.read_text(encoding="utf-8").splitlines() if l.strip()]
    return calcular(par, medir(filas, par["percentil"], burndown=cuotas["burndown_salida"]), cuotas)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--perfil", "--profile", choices=("lab", "prod"), default="lab")
    a = ap.parse_args(argv)
    print(json.dumps(desde_archivos(a.perfil), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
