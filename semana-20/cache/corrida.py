"""Week 20, activity 3, step 4: the 20 tasks with prompt caching on (CACHE_PROMPT=historial), against the corrected run.

    .venv/bin/python semana-20/cache/corrida.py                                    simulation: plan and caps, no AWS
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/cache/corrida.py --si       the run (Manuel runs it)
    .venv/bin/python semana-20/cache/corrida.py --informe                          detail and comparison, offline
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/cache/corrida.py --cost-explorer --si   next day, 0.01 USD

It is activity 1's corrected run (`linea_base/corrida.py`, reused through its `Corrida`, not copied): the warm-up and
the 10 + 10 CI golden tasks through the public API with real Cognito tokens, the week 13 verifier, the week 17
graders and the week 10 rule. What changes:
- the deployed agent must run CACHE_PROMPT=historial with the default 5-minute TTL (no CACHE_TTL) and the
  0.12 USD / 100,000-token ceiling; nothing is sent otherwise;
- the deployed agent code (Lambda GetFunction, its zip) must match the repository's for the files that implement the
  cache (`CODIGO_CACHE`), so a stale package with the flag set cannot pass for a cache run; nothing is sent otherwise;
- its own caps, over its own files (`resultados/cache/`);
- the detail (`resultados/cache_detalle.jsonl`) has the corrected run's columns plus, per task, each model call's
  tokens (input, output, cache read and written), cost and duration, from the agent's chat spans; when a task's chat
  spans do not match its steps (the parallel warm-up can mix them), those columns are null and
  `spans_modelo_validos` is false;
- `--informe` also writes `resultados/cache_comparacion.json`: task by task against the corrected run and against
  the prediction committed before the run (`resultados/cache_prediccion.json`), which it reads and never changes.

The Region that served each call is not recorded: Converse's response has no Region field (API reference, read
2026-11-25). The hit rate is measured from the tokens instead: a call that could read (the call before it wrote)
and read nothing was served elsewhere.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
if str(S20.parent / "semana-19") not in sys.path:
    sys.path.append(str(S20.parent / "semana-19"))   # last, for comun (shared): never ahead of what is already there

from comun.cargar import cargar  # noqa: E402

SALIDA = S20 / "resultados" / "cache"
DETALLE = S20 / "resultados" / "cache_detalle.jsonl"
DETALLE_CORREGIDA = S20 / "resultados" / "corrida_corregida_detalle.jsonl"
PREDICCION = S20 / "resultados" / "cache_prediccion.json"
COMPARACION = S20 / "resultados" / "cache_comparacion.json"
# Caps over this run's files (any rerun included). The prediction's worst case (no call ever reads, every write at
# 1.25x) is 1.175 USD for the 22 tasks; the cap leaves room for that plus one task at the 0.12 ceiling.
TOPE_USD = 1.50
TOPE_TOKENS = 2_200_000     # 22 tasks at the 100,000-token ceiling, counting cache tokens as tokens (eval_aws.tokens_de)
COSTO_ESPERADO_TAREA = 0.0257   # prediction, optimistic scenario with the warm-up: 0.565418 USD / 22
# The agent files the cache support changed (#356), relative to semana-19/: the deployed package must carry these bytes.
CODIGO_CACHE = ("agente/converse_adaptador.py", "agente/modelo.py", "agente/presupuesto.py", "agente/handler.py",
                "agente/idioma.py", "agente/reglas.py", "agente/exportador.py", "agente/construccion.py")


def linea_base():
    return cargar("corrida_linea_base_cache", S20 / "linea_base" / "corrida.py")


# ---------------------------------------------------------------- pure parts (tested)

def pasos_de(fila: dict) -> list[dict]:
    """Each model call of a task: the chat spans in step order, with the durations from the agent line."""
    chat = sorted(fila.get("spans_modelo") or [], key=lambda a: int(a.get("lab.step") or 0))
    ms = list(fila.get("duracion_pasos_ms") or [])
    return [{"paso": a.get("lab.step"), "entrada": a.get("gen_ai.usage.input_tokens"),
             "salida": a.get("gen_ai.usage.output_tokens"),
             "lectura": a.get("gen_ai.usage.cache_read.input_tokens") or 0,
             "escritura": a.get("gen_ai.usage.cache_creation.input_tokens") or 0,
             "usd": a.get("lab.cost.usd"), "ms": ms[i] if i < len(ms) else None} for i, a in enumerate(chat)]


def aciertos(pasos: list[dict]) -> dict:
    """Calls that could read (the call before them wrote) and how many did read."""
    posibles = [p for previo, p in zip(pasos, pasos[1:]) if previo["escritura"] > 0]
    leyeron = [p for p in posibles if p["lectura"] > 0]
    return {"posibles": len(posibles), "leyeron": len(leyeron),
            "tasa": round(len(leyeron) / len(posibles), 4) if posibles else None}


def columnas(datos: dict, lineas: list[dict]) -> list[dict]:
    """The corrected run's detail lines plus the cache columns of each task.
    The chat spans are not filtered by run id (agentes/comparar.py), so the parallel warm-up can mix two tasks' calls:
    a task whose chat spans do not match its calls (or whose spans are incomplete) gets no per-call columns. Its calls
    are its steps, or more when an answer was corrected (week 26): the agent line has one duration per call."""
    filas = {f["id_tarea"]: f for f in datos.get("calentamiento", []) + datos.get("filas", [])}
    salida = []
    for l in lineas:
        fila = filas.get(l["id"], {})
        llamadas = max(fila.get("pasos") or 0, len(fila.get("duracion_pasos_ms") or []))
        if not llamadas or len(fila.get("spans_modelo") or []) != llamadas or fila.get("spans_completos") is False:
            salida.append({**l, "pasos_modelo": None, "aciertos_cache": None, "latencia_primer_paso_ms": None,
                           "latencia_pasos_siguientes_ms_mediana": None, "spans_modelo_validos": False, "region": None})
            continue
        pasos = pasos_de(fila)
        ms = [p["ms"] for p in pasos if p["ms"] is not None]
        salida.append({**l, "pasos_modelo": pasos, "aciertos_cache": aciertos(pasos), "spans_modelo_validos": True,
                       "latencia_primer_paso_ms": ms[0] if ms else None,
                       "latencia_pasos_siguientes_ms_mediana": statistics.median(ms[1:]) if len(ms) > 1 else None,
                       "region": None})
    return salida


def _resumen(v: list[float], percentil) -> dict:
    return {"total": round(sum(v), 6), "mediana": round(statistics.median(v), 6), "p95": round(percentil(v, 0.95), 6)}


def _tarea(l: dict, b: dict, p: dict) -> dict:
    """One task of the cache run (l) beside the corrected run's (b) and the prediction's (p); b or p may be {}."""
    real, esperado = l.get("costo_usd"), p.get("optimista")
    return {"id": l["id"], "costo_usd": real, "corregida_usd": b.get("costo_usd"), "predicho_usd": esperado,
            "error_prediccion_pct": None if not (real and esperado) else round(100 * (real - esperado) / esperado, 1),
            "exito": l.get("exito"), "exito_corregida": b.get("exito"),
            "lectura": l.get("tokens_cache_lectura"), "escritura": l.get("tokens_cache_escritura"),
            "aciertos": l.get("aciertos_cache"), "pasos": l.get("pasos"), "pasos_corregida": b.get("pasos")}


def _costo(costos: list[float], base: dict, prediccion: dict, percentil) -> dict:
    optimista = prediccion["escenarios"]["optimista"]
    return {"cache": _resumen(costos, percentil),
            "corregida": _resumen([b["costo_usd"] for b in base.values()], percentil),
            "predicho_optimista": {k: optimista[k] for k in ("total", "mediana", "p95")},
            "rango_predicho": {k: prediccion["escenarios"][k]["total"] for k in ("optimista", "pesimista", "peor")},
            "error_total_pct": round(100 * (sum(costos) - optimista["total"]) / optimista["total"], 1) if costos else None}


def _aciertos(principales: list[dict], prediccion: dict) -> dict:
    cuentas = [l.get("aciertos_cache") or {} for l in principales]
    posibles = sum(a.get("posibles", 0) for a in cuentas)
    leyeron = sum(a.get("leyeron", 0) for a in cuentas)
    return {"posibles": posibles, "leyeron": leyeron, "tasa": round(leyeron / posibles, 4) if posibles else None,
            "equilibrio_predicho": prediccion["equilibrio_p_acierto"]}


def _mediana(lineas: list[dict], campo: str) -> float | None:
    """The median of a field over the lines that have it; None when none has it."""
    valores = [l[campo] for l in lineas if l.get(campo) is not None]
    return statistics.median(valores) if valores else None


def _latencias(cache: list[dict], clase: str) -> dict:
    de = [l for l in cache if l.get("arranque") == clase]
    return {"tareas": len(de), "primer_paso_ms_mediana": _mediana(de, "latencia_primer_paso_ms"),
            "pasos_siguientes_ms_mediana": _mediana(de, "latencia_pasos_siguientes_ms_mediana")}


def _cortes(lineas: list[dict]) -> int:
    return sum(1 for l in lineas if l.get("estado") == "limite_alcanzado")


def comparar(cache: list[dict], corregida: list[dict], prediccion: dict, percentil) -> dict:
    """Task by task against the corrected run and the prediction (its optimistic scenario is quote v3's central)."""
    base = {l["id"]: l for l in corregida if l["fase"] == "principal"}
    pred = {t["id"]: t for t in prediccion["por_tarea"]}
    principales = [l for l in cache if l["fase"] == "principal"]
    tareas = [_tarea(l, base.get(l["id"], {}), pred.get(l["id"], {})) for l in principales]
    costos = [t["costo_usd"] for t in tareas if t["costo_usd"] is not None]
    return {
        "tareas": tareas,
        "costo": _costo(costos, base, prediccion, percentil),
        "aciertos": _aciertos(principales, prediccion),
        "latencia": {"frio": _latencias(cache, "frio"), "caliente": _latencias(cache, "caliente")},
        "exito": {"cache": sum(1 for t in tareas if t["exito"]), "corregida": sum(1 for t in tareas if t["exito_corregida"]),
                  "tareas": len(tareas)},
        "cortes_por_presupuesto": {"cache": _cortes(cache), "corregida": _cortes(corregida)},
    }


def corrida(LB):
    return LB.Corrida(salida=SALIDA, detalle=DETALLE, tope_usd=TOPE_USD, tope_tokens=TOPE_TOKENS,
                      costo_esperado_tarea=COSTO_ESPERADO_TAREA,
                      # CACHE_TTL absent: the stack sets it only when it is not the default 5m (None enforces absence).
                      exigir={"PRESUPUESTO_TAREA": LB.PRESUPUESTO, "CACHE_PROMPT": "historial", "CACHE_TTL": None},
                      columnas_detalle=columnas, codigo_al_dia=CODIGO_CACHE)


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    ap.add_argument("--informe", "--report", action="store_true", help="the detail and the comparison, without AWS")
    ap.add_argument("--cost-explorer", action="store_true", help="GetCostAndUsage for the run's day (0.01 USD)")
    a = ap.parse_args(argv)
    LB = linea_base()
    c = corrida(LB)
    if a.cost_explorer:
        A = cargar("atribucion_para_cache", S20 / "atribucion" / "corrida.py")
        E = LB._eval_aws()
        consulta = A.consulta_cost_explorer(json.loads((SALIDA / "crudo_eval.json").read_text())["fecha"])
        if not a.si:
            print(json.dumps(consulta, indent=2))
            print("Simulation: no AWS calls were made. Add --si (--yes) to act (0.01 USD).")
            return 0
        import boto3  # noqa: PLC0415
        ce = boto3.Session(profile_name=os.environ.get("S19_PERFIL", "manuel-admin")).client("ce", region_name="us-east-1")
        r = ce.get_cost_and_usage(**consulta)
        grupos = [{"claves": g["Keys"], "usd": float(g["Metrics"]["UnblendedCost"]["Amount"])}
                  for d in r["ResultsByTime"] for g in d["Groups"]]
        print(E.escribir("cost_explorer.json", {"consulta": consulta, "grupos": grupos}, carpeta=SALIDA))
        return 0
    rc = LB.main(["--informe"] if a.informe else (["--si"] if a.si else []), corrida=c)
    if (a.informe or a.si) and DETALLE.exists():
        E = LB._eval_aws()
        cache = [json.loads(x) for x in DETALLE.read_text(encoding="utf-8").splitlines() if x.strip()]
        corregida = [json.loads(x) for x in DETALLE_CORREGIDA.read_text(encoding="utf-8").splitlines() if x.strip()]
        sys.path.insert(0, str(S20.parent / "semana-19"))
        from costos import modelo as M  # noqa: PLC0415
        comp = comparar(cache, corregida, json.loads(PREDICCION.read_text(encoding="utf-8")), M.percentil)
        datos = json.loads((SALIDA / "crudo_eval.json").read_text(encoding="utf-8"))
        comp["regla_semana_10"] = datos["resumen"]["comparacion"]
        print(E.escribir(COMPARACION.name, comp, carpeta=COMPARACION.parent))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
