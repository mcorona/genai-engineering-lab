"""Week 20, activity 9: the optimized run, every adopted optimization at once, against the corrected run (ADR 0021).

    .venv/bin/python semana-20/optimizado/corrida.py                                 simulation: plan and caps, no AWS
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/optimizado/corrida.py --si    the run (Manuel runs it)
    .venv/bin/python semana-20/optimizado/corrida.py --informe                       detail and comparison, offline
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/optimizado/corrida.py --cost-explorer --si   next day, 0.01 USD

It is activity 1's corrected run (`linea_base/corrida.py`), reused through its `Corrida` as activity 3 did. What
changes (ADR 0021 §1, §2):
- the deployed agent must run exactly ADR 0021's configuration: CACHE_PROMPT=historial with the default TTL, no
  RUTEO, no TRAZAS_OTLP, the direct tools path and the 0.12 USD / 100,000-token ceiling; nothing is sent otherwise;
- every `.py` file under `semana-19/agente/` must match the deployed zip, not only the cache's six; nothing is sent
  otherwise;
- its own caps over its own files (`resultados/optimizado/`): 1.50 USD and 2,200,000 tokens;
- the detail (`resultados/optimizado_detalle.jsonl`) has activity 3's columns plus `modelos`, each call's model from
  the chat spans;
- `--informe` also writes `resultados/optimizado_comparacion.json`: the saving split exactly into cache, routing and
  the rest (§4); success by week 10's rule against the corrected run and against activity 3, the silently-wrong
  tasks and the latencies (§5); the 20-task total against the prediction committed before the run, which it reads
  and never changes (§3).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
S19 = S20.parent / "semana-19"
RES = S20 / "resultados"
SALIDA = RES / "optimizado"
DETALLE = RES / "optimizado_detalle.jsonl"
DETALLE_CORREGIDA = RES / "corrida_corregida_detalle.jsonl"
DETALLE_CACHE = RES / "cache_detalle.jsonl"
PREDICCION = RES / "optimizado_prediccion.json"
COMPARACION = RES / "optimizado_comparacion.json"
# Caps over this run's files (ADR 0021 §2): v3's worst case is 1.175 USD for the 22 tasks, plus one task at 0.12.
TOPE_USD = 1.50
TOPE_TOKENS = 2_200_000
TAREAS_CON_CALENTAMIENTO = 22
# Every agent file, relative to semana-19/ (ADR 0021 §1): activity 6 changed more than the cache's six.
CODIGO_AGENTE = tuple(sorted(p.relative_to(S19).as_posix() for p in (S19 / "agente").glob("*.py")))

sys.path.insert(0, str(S19))
from costos import modelo as M  # noqa: E402


# Activity 3's run module, loaded from its file; its loader then loads the rest.
_spec = importlib.util.spec_from_file_location("cache_corrida_optimizado", S20 / "cache" / "corrida.py")
_CACHE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_CACHE)
_cargar = _CACHE._cargar


def linea_base():
    return _cargar("corrida_linea_base_optimizado", S20 / "linea_base" / "corrida.py")


_R0 = _cargar("r0_local_optimizado", S20 / "ruteo" / "r0_local.py")
# The model name the agent writes on its chat spans (handler.MODELO), read without importing the agent.
HAIKU = _cargar("prediccion_optimizado", S20 / "optimizado" / "prediccion.py").constante(
    S19 / "agente" / "handler.py", "MODELO")


# ---------------------------------------------------------------- the detail

def columnas(datos: dict, lineas: list[dict]) -> list[dict]:
    """Activity 3's columns plus `modelos`: each call's model in step order, None when the spans do not match."""
    filas = {f["id_tarea"]: f for f in datos.get("calentamiento", []) + datos.get("filas", [])}
    salida = []
    for l in _CACHE.columnas(datos, lineas):
        chat = sorted(filas.get(l["id"], {}).get("spans_modelo") or [], key=lambda a: int(a.get("lab.step") or 0))
        modelos = [a.get("gen_ai.request.model") for a in chat] if l["spans_modelo_validos"] else None
        salida.append({**l, "modelos": modelos})
    return salida


# ---------------------------------------------------------------- §4: the saving

def sin_cache_usd(linea: dict, precios: dict) -> float:
    """The task's calls priced with no cache: read and written tokens at the input price (precios.json, Haiku 4.5)."""
    entrada = linea["tokens_entrada"] + linea["tokens_cache_lectura"] + linea["tokens_cache_escritura"]
    return M.costo_cache_usd([{"sin_cache": entrada, "lectura": 0, "escritura": 0}], linea["tokens_salida"], precios)


def atribuir(opt: dict, corregida: dict, precios: dict) -> dict:
    """The corrected run's cost minus the optimized run's, split into cache + routing + the rest, which add up exactly.
    Routing is 0 only when every call was Haiku 4.5; with another model, or unknown models, it is None and the
    pricing without cache does not hold, so the other two parts are None too."""
    real, base = opt["costo_usd"], corregida["costo_usd"]
    modelos = opt.get("modelos")
    otros = sorted({m for m in modelos if m != HAIKU}) if modelos else None
    salida = {"ahorro_usd": base - real, "otros_modelos": otros}
    if not modelos or otros:
        return {**salida, "cache_usd": None, "ruteo_usd": None, "resto_usd": None}
    sin = sin_cache_usd(opt, precios)
    return {**salida, "cache_usd": sin - real, "ruteo_usd": 0, "resto_usd": base - sin}


def _suma(valores: list) -> float | None:
    return None if any(v is None for v in valores) else round(sum(valores), 6)


def _costo(tareas: list[dict], prediccion: dict) -> dict:
    pc = prediccion["por_consulta"]
    central = pc["escenarios"][pc["central"]]["total"]
    total = round(sum(t["costo_usd"] for t in tareas), 6)
    return {"optimizada_usd": total,
            "corregida_usd": round(sum(t["corregida_usd"] for t in tareas), 6),
            "actividad_3_usd": _suma([t["actividad_3_usd"] for t in tareas]),
            "predicho_usd": central,
            "rango_predicho_usd": {n: e["total"] for n, e in pc["escenarios"].items()},
            "error_total_pct": round(100 * (total - central) / central, 1),
            "ahorro": {"total_usd": _suma([t["ahorro"]["ahorro_usd"] for t in tareas]),
                       **{f"{k}_usd": _suma([t["ahorro"][f"{k}_usd"] for t in tareas]) for k in ("cache", "ruteo", "resto")},
                       "otros_modelos": sorted({m for t in tareas for m in t["ahorro"]["otros_modelos"] or []})}}


# ---------------------------------------------------------------- §5: quality and latency

def _regla(exito: dict, base: dict, regla) -> dict:
    """Week 10's rule per language and in total, over the tasks both runs have."""
    salida = {}
    for grupo in ("es", "en", "total"):
        ids = [i for i in base if i in exito and (grupo == "total" or i.endswith(f"-{grupo}"))]
        salida[grupo] = regla(sum(exito[i] for i in ids) / len(ids), sum(base[i] for i in ids) / len(ids), len(ids))
    return salida


def _calidad(principales: list[dict], corregida: dict, cache: dict, regla) -> dict:
    exito = {l["id"]: bool(l.get("exito")) for l in principales}
    base = {i: bool(l.get("exito")) for i, l in corregida.items()}
    a3 = {i: bool(l.get("exito")) for i, l in cache.items()}
    filas = lambda ls: {l["id"]: {"estado": l.get("estado"), "exito": bool(l.get("exito"))} for l in ls}  # noqa: E731
    return {"exito": {"optimizada": sum(exito.values()), "corregida": sum(base.values()), "actividad_3": sum(a3.values()),
                      "tareas": len(exito)},
            "regla_semana10": {"vs_corregida": _regla(exito, base, regla), "vs_actividad_3": _regla(exito, a3, regla)},
            "silenciosamente_equivocadas": {
                "optimizada": _R0.silenciosamente_equivocadas(filas(principales)),
                "corregida": _R0.silenciosamente_equivocadas(filas(corregida.values())),
                "actividad_3": _R0.silenciosamente_equivocadas(filas(cache.values()))}}


def comparar(opt: list[dict], corregida: list[dict], cache: list[dict], prediccion: dict, regla) -> dict:
    """The 20 main tasks against the corrected run (saving, week 10's rule) and activity 3 (week 10's rule)."""
    precios = M.cargar_precios()
    base = {l["id"]: l for l in corregida if l["fase"] == "principal"}
    a3 = {l["id"]: l for l in cache if l["fase"] == "principal"}
    principales = [l for l in opt if l["fase"] == "principal"]
    tareas = [{"id": l["id"], "costo_usd": l["costo_usd"], "corregida_usd": base[l["id"]]["costo_usd"],
               "actividad_3_usd": a3.get(l["id"], {}).get("costo_usd"), "sin_cache_usd": sin_cache_usd(l, precios),
               "ahorro": atribuir(l, base[l["id"]], precios), "exito": l.get("exito"), "estado": l.get("estado"),
               "pasos": l.get("pasos"), "pasos_corregida": base[l["id"]].get("pasos"), "modelos": l.get("modelos")}
              for l in principales]
    return {"tareas": tareas, "costo": _costo(tareas, prediccion), "calidad": _calidad(principales, base, a3, regla),
            "latencia": {"frio": _CACHE._latencias(opt, "frio"), "caliente": _CACHE._latencias(opt, "caliente")},
            "cortes_por_presupuesto": {"optimizada": _CACHE._cortes(opt), "corregida": _CACHE._cortes(corregida)}}


def corrida(LB):
    pc = json.loads(PREDICCION.read_text(encoding="utf-8"))["por_consulta"]
    esperado = pc["escenarios"][pc["central"]]["con_calentamiento_usd"] / TAREAS_CON_CALENTAMIENTO
    return LB.Corrida(salida=SALIDA, detalle=DETALLE, tope_usd=TOPE_USD, tope_tokens=TOPE_TOKENS,
                      costo_esperado_tarea=esperado,
                      # None enforces absence: the stack sets CACHE_TTL only off the default 5m, RUTEO only for r1 and
                      # TRAZAS_OTLP only when on.
                      exigir={"PRESUPUESTO_TAREA": LB.PRESUPUESTO, "CACHE_PROMPT": "historial", "CACHE_TTL": None,
                              "RUTEO": None, "TRAZAS_OTLP": None, "CAMINO_HERRAMIENTAS": "directo"},
                      columnas_detalle=columnas, codigo_al_dia=CODIGO_AGENTE)


# ---------------------------------------------------------------- CLI

def _jsonl(ruta: Path) -> list[dict]:
    return [json.loads(x) for x in ruta.read_text(encoding="utf-8").splitlines() if x.strip()]


def main(argv=None) -> int:  # pragma: no cover - the CLI around the tested functions
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    ap.add_argument("--informe", "--report", action="store_true", help="the detail and the comparison, without AWS")
    ap.add_argument("--cost-explorer", action="store_true", help="GetCostAndUsage for the run's day (0.01 USD)")
    a = ap.parse_args(argv)
    LB = linea_base()
    if a.cost_explorer:
        A = _cargar("atribucion_para_optimizado", S20 / "atribucion" / "corrida.py")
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
    rc = LB.main(["--informe"] if a.informe else (["--si"] if a.si else []), corrida=corrida(LB))
    if (a.informe or a.si) and DETALLE.exists():
        E = LB._eval_aws()
        comp = comparar(_jsonl(DETALLE), _jsonl(DETALLE_CORREGIDA), _jsonl(DETALLE_CACHE),
                        json.loads(PREDICCION.read_text(encoding="utf-8")), E.regla_semana10)
        resumen = json.loads((SALIDA / "crudo_eval.json").read_text(encoding="utf-8"))["resumen"]
        comp["regla_semana10_vs_semana17"] = resumen["comparacion"]
        comp["trayectoria"] = resumen["trayectoria"]
        comp["latencia_p50_p95"] = resumen["latencia"]
        print(E.escribir(COMPARACION.name, comp, carpeta=COMPARACION.parent))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
