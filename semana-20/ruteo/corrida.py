"""Week 20, activity 4, step 5: R1 live, the 20 tasks through the in-house router (RUTEO=r1, CACHE_PROMPT=historial).

    .venv/bin/python semana-20/ruteo/corrida.py                                    simulation: plan and caps, no AWS
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/ruteo/corrida.py --si       the run (Manuel runs it)
    .venv/bin/python semana-20/ruteo/corrida.py --informe                          detail and comparison, offline

It is activity 1's corrected run (`linea_base/corrida.py`, reused through its `Corrida`, as activity 3's cache run
is): the warm-up and the 10 + 10 CI golden tasks through the public API with real Cognito tokens, the week 13
verifier, the week 17 graders and the week 10 rule. What changes:
- the deployed agent must run the router with the cache the prediction priced: RUTEO=r1, CACHE_PROMPT=historial with
  the default 5-minute TTL, and the 0.12 USD / 100,000-token ceiling; nothing is sent otherwise;
- the deployed agent code must match the repository's for the files that implement the router and the cache
  (`CODIGO_RUTEO`), so a stale package with the flags set cannot pass for an R1 run; nothing is sent otherwise;
- its own caps, over its own files (`resultados/ruteo/r1/`);
- the detail (`resultados/ruteo/r1_detalle.jsonl`) has the corrected run's columns plus, per task, each model call
  (step, model, discarded or not, the route's reason, tokens, cost, duration) and the task's route, from the agent's
  chat spans. A discarded call has its own span, so a task has one span per step plus one per discarded call; when
  the spans do not add up (the parallel warm-up can mix two tasks), those columns are null;
- `--informe` also writes `resultados/ruteo/r1_comparacion.json`: task by task against the cache run (the
  activity's baseline, ruteo.md section 1) and against the prediction committed before the run
  (`resultados/ruteo/r1_prediccion.json`), which it reads and never changes.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import statistics
import sys
from collections import Counter
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S20.parent / "semana-19"))
from agente import construccion as K  # noqa: E402

CARPETA = S20 / "resultados" / "ruteo"
SALIDA = CARPETA / "r1"
DETALLE = CARPETA / "r1_detalle.jsonl"
COMPARACION = CARPETA / "r1_comparacion.json"
PREDICCION = CARPETA / "r1_prediccion.json"
DETALLE_CACHE = S20 / "resultados" / "cache_detalle.jsonl"
# Caps over this run's files (any rerun included). The prediction bounds the 20 tasks at 1.951023 USD with the
# 0.12 USD ceiling; each of the 2 warm-up tasks adds at most the ceiling, and one more ceiling keeps cabe_otra from
# skipping a task within that bound: 2.311023, rounded up to 0.25. The tokens: 22 tasks at the ceiling's 100,000,
# counting cache tokens as tokens (eval_aws.tokens_de).
TOPE_USD = 2.50
TOPE_TOKENS = 2_200_000
# The plan's reference, not a forecast (the prediction gives no mix): Haiku 4.5 alone on the same tasks, per task.
COSTO_ESPERADO_TAREA = round(json.loads(PREDICCION.read_text(encoding="utf-8"))["referencia_haiku"]["modelo_usd"] / 20, 4)
# The agent files the router (#375) and the cache (#356) changed, relative to semana-19/, and week 17's span schema:
# the exporter keeps only its keys, so a stale one would drop the route (lab.route.*) from every span.
CODIGO_RUTEO = ("agente/ruteo.py", "agente/converse_adaptador.py", "agente/modelo.py", "agente/presupuesto.py",
                "agente/handler.py", "agente/metricas.py", "agente/exportador.py", "agente/construccion.py",
                "../semana-17/instrumentacion/esquema.py")


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def linea_base():
    return _cargar("corrida_linea_base_r1", S20 / "linea_base" / "corrida.py")


# ---------------------------------------------------------------- pure parts (tested)

def llamadas_de(fila: dict) -> list[dict]:
    """Each model call of a task in call order, with the durations from the agent line (one per call). A chat span's
    lab.step is the call's number in the task, the discarded call included (agente/presupuesto.py counts calls), so
    `llamada` is that number and `paso` is the loop's step: a discarded call is on the step of the call that replaced
    it."""
    chat = sorted(fila.get("spans_modelo") or [], key=lambda a: int(a.get("lab.step") or 0))
    ms = list(fila.get("duracion_pasos_ms") or [])
    llamadas, paso = [], 1
    for i, a in enumerate(chat):
        descartada = bool(a.get("lab.route.discarded"))
        llamadas.append({"llamada": a.get("lab.step"), "paso": paso, "modelo": a.get("gen_ai.request.model"),
                         "descartada": descartada, "motivo": a.get("lab.route.reason"),
                         "entrada": a.get("gen_ai.usage.input_tokens"), "salida": a.get("gen_ai.usage.output_tokens"),
                         "lectura": a.get("gen_ai.usage.cache_read.input_tokens") or 0,
                         "escritura": a.get("gen_ai.usage.cache_creation.input_tokens") or 0,
                         "usd": a.get("lab.cost.usd"), "ms": ms[i] if i < len(ms) else None})
        paso += not descartada
    return llamadas


def _validas(fila: dict, llamadas: list[dict]) -> bool:
    """The spans are the task's own and complete: calls numbered 1 to N with no gap, every call on a candidate, and
    one call that was not discarded per loop step. When the budget stopped the task, the loop counted one more step,
    the one it refused, which has no call."""
    pasos = fila.get("pasos") or 0
    servidas = sum(not x["descartada"] for x in llamadas)
    sin_llamada = 1 if str(fila.get("motivo") or "").startswith("presupuesto") else 0
    return (fila.get("spans_completos") is not False and servidas == pasos - sin_llamada
            and [x["llamada"] for x in llamadas] == list(range(1, len(llamadas) + 1))
            and all(x["modelo"] in K.RUTEO_CANDIDATOS for x in llamadas))


def ruta_de(llamadas: list[dict]) -> dict:
    """The task's route: its first and last model, each model change (an escalation) with the reason on the call that
    made it, the discarded calls, and what each model cost."""
    cambios = [b for a, b in zip(llamadas, llamadas[1:]) if a["modelo"] != b["modelo"]]
    usd: dict[str, float] = {}
    for x in llamadas:
        usd[x["modelo"]] = round(usd.get(x["modelo"], 0.0) + (x["usd"] or 0.0), 6)
    return {"inicial": llamadas[0]["modelo"], "final": llamadas[-1]["modelo"], "escalamientos": len(cambios),
            "descartadas": sum(x["descartada"] for x in llamadas), "motivos": [x["motivo"] for x in cambios],
            "usd_por_modelo": usd}


def columnas(datos: dict, lineas: list[dict]) -> list[dict]:
    """The corrected run's detail lines plus each task's calls and route; null when its spans do not add up."""
    filas = {f["id_tarea"]: f for f in datos.get("calentamiento", []) + datos.get("filas", [])}
    salida = []
    for l in lineas:
        fila = filas.get(l["id"], {})
        llamadas = llamadas_de(fila)
        if not llamadas or not _validas(fila, llamadas):
            salida.append({**l, "llamadas_modelo": None, "ruta": None, "spans_modelo_validos": False})
            continue
        salida.append({**l, "llamadas_modelo": llamadas, "ruta": ruta_de(llamadas), "spans_modelo_validos": True})
    return salida


def comparar(r1: list[dict], cache: list[dict], prediccion: dict, regla) -> dict:
    """The main tasks against the cache run (week 10's rule per language and in total) and the prediction's routes.
    Only the ids of R1's main tasks are compared, so the cache run's warm-up never enters."""
    base = {l["id"]: l for l in cache}
    principales = [l for l in r1 if l["fase"] == "principal"]
    exito = {l["id"]: bool(l.get("exito")) for l in principales}
    exito_cache = {i: bool(base[i].get("exito")) for i in exito if i in base}
    reglas = {}
    for grupo in ("es", "en", "total"):
        ids = [i for i in exito_cache if grupo == "total" or i.endswith(f"-{grupo}")]
        reglas[grupo] = regla(sum(exito[i] for i in ids) / len(ids), sum(exito_cache[i] for i in ids) / len(ids),
                              len(ids))
    usd = round(sum(l.get("costo_usd") or 0 for l in principales), 6)
    usd_cache = round(sum(base[i].get("costo_usd") or 0 for i in exito_cache), 6)
    rutas = [l["ruta"] for l in principales if l.get("ruta")]
    return {
        "tareas": [{"id": l["id"], "exito": exito[l["id"]], "exito_cache": exito_cache.get(l["id"]),
                    "costo_usd": l.get("costo_usd"), "costo_cache_usd": base.get(l["id"], {}).get("costo_usd"),
                    "estado": l.get("estado"), "pasos": l.get("pasos"), "pasos_cache": base.get(l["id"], {}).get("pasos"),
                    "ruta": l.get("ruta")} for l in principales],
        "exito": {"r1": sum(exito.values()), "cache": sum(exito_cache.values()), "tareas": len(exito)},
        "regla_semana10_vs_cache": reglas,
        "cambios": {"gana": sorted(i for i in exito_cache if exito[i] and not exito_cache[i]),
                    "pierde": sorted(i for i in exito_cache if exito_cache[i] and not exito[i])},
        "costo": {"r1_usd": usd, "cache_usd": usd_cache,
                  "ahorro_vs_cache_pct": round(100 * (1 - usd / usd_cache), 1) if usd_cache else None,
                  "predicho_usd": {**{n: e["total"] for n, e in prediccion["escenarios"].items()},
                                   "haiku_solo": prediccion["referencia_haiku"]["modelo_usd"]},
                  "equilibrio_fraccion_peor_predicho": prediccion["equilibrio_fraccion_peor"]},
        "ruta": {"tareas_con_ruta": len(rutas),
                 "por_modelo_final": {m: sum(r["final"] == m for r in rutas) for m in K.RUTEO_CANDIDATOS},
                 "escalamientos": sum(r["escalamientos"] for r in rutas),
                 "descartadas": sum(r["descartadas"] for r in rutas),
                 "motivos": dict(sorted(Counter(m for r in rutas for m in r["motivos"]).items()))},
        "latencia_s_mediana": {"r1": statistics.median(l["latencia_s"] for l in principales),
                               "cache": statistics.median(base[i]["latencia_s"] for i in exito_cache)},
    }


def corrida(LB):
    return LB.Corrida(salida=SALIDA, detalle=DETALLE, tope_usd=TOPE_USD, tope_tokens=TOPE_TOKENS,
                      costo_esperado_tarea=COSTO_ESPERADO_TAREA,
                      # CACHE_TTL absent: the stack sets it only when it is not the default 5m (None enforces absence).
                      exigir={"PRESUPUESTO_TAREA": LB.PRESUPUESTO, "CACHE_PROMPT": "historial", "CACHE_TTL": None,
                              "RUTEO": "r1"},
                      columnas_detalle=columnas, codigo_al_dia=CODIGO_RUTEO)


# ---------------------------------------------------------------- CLI

def _jsonl(ruta: Path) -> list[dict]:
    return [json.loads(x) for x in ruta.read_text(encoding="utf-8").splitlines() if x.strip()]


def main(argv=None) -> int:  # pragma: no cover - the CLI around the tested functions
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    ap.add_argument("--informe", "--report", action="store_true", help="the detail and the comparison, without AWS")
    a = ap.parse_args(argv)
    LB = linea_base()
    rc = LB.main(["--informe"] if a.informe else (["--si"] if a.si else []), corrida=corrida(LB))
    if (a.informe or a.si) and DETALLE.exists():
        E = LB._eval_aws()
        comp = comparar(_jsonl(DETALLE), _jsonl(DETALLE_CACHE), json.loads(PREDICCION.read_text(encoding="utf-8")),
                        E.regla_semana10)
        comp["regla_semana10_vs_semana17"] = json.loads((SALIDA / "crudo_eval.json").read_text(encoding="utf-8"))[
            "resumen"]["comparacion"]
        print(E.escribir(COMPARACION.name, comp, carpeta=COMPARACION.parent))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
