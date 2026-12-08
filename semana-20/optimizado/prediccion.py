"""Week 20, activity 9, step 2: the optimized run's prediction, versioned before the live run ($0, ADR 0021 §3, §6).

    .venv/bin/python semana-20/optimizado/prediccion.py      writes resultados/optimizado_prediccion.json

- Per query, v3 unchanged: nothing in the optimized configuration changes the price of a model call against activity 3,
  so its prediction (`cache_prediccion.json`) stands. The central scenario is the optimistic one, because activity 3
  measured every call that could read reading (`cache_comparacion.json`). The pessimistic and worst scenarios are the
  bounds, and activity 3's real run is the reference.
- Per hour, v4 (`costos/modelo.py`): the fixed lines counted from the synthesized stack.
- Per month, v4: lab at 100 queries a day, prod at activity 6's three volumes (`capacidad/aprovisionado.VOLUMENES`),
  both with the quotation's 8-hour day.
- The alarms that should and should not fire during the run: activity 3's dearest and largest tasks against the
  thresholds of `infra/cdk/tablero.py` (read as constants, so CDK is not needed) and the task ceiling the run uses.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
S19 = S20.parent / "semana-19"
sys.path.insert(0, str(S19))
from costos import modelo as M  # noqa: E402
from agente import perillas  # noqa: E402

RESULTADOS = S20 / "resultados"
SALIDA = RESULTADOS / "optimizado_prediccion.json"
TABLERO = S19 / "infra" / "cdk" / "tablero.py"
FECHA = "2026-12-08"
PRESUPUESTO = "techo_semana20"       # ADR 0021 §1
VOLUMENES = ("10", "100", "1000")    # activity 6 (capacidad/aprovisionado.VOLUMENES), queries a day
ESCENARIOS = ("optimista", "pesimista", "peor")


def constante(ruta: Path, nombre: str):
    """A module-level constant of a Python file, read without importing it."""
    for nodo in ast.parse(ruta.read_text(encoding="utf-8")).body:
        if isinstance(nodo, ast.Assign) and any(getattr(t, "id", None) == nombre for t in nodo.targets):
            return ast.literal_eval(nodo.value)
    raise KeyError(nombre)


def _json(nombre: str) -> dict:
    return json.loads((RESULTADOS / nombre).read_text(encoding="utf-8"))


def _detalle(nombre: str) -> list[dict]:
    return [json.loads(x) for x in (RESULTADOS / nombre).read_text(encoding="utf-8").splitlines() if x.strip()]


def por_consulta() -> dict:
    cache, comp = _json("cache_prediccion.json"), _json("cache_comparacion.json")
    return {"version": "v3", "central": "optimista",
            "escenarios": {e: {k: cache["escenarios"][e][k] for k in ("total", "con_calentamiento_usd", "mediana", "p95")}
                           for e in ESCENARIOS},
            "aciertos_actividad_3": {k: comp["aciertos"][k] for k in ("posibles", "leyeron")},
            "real_actividad_3": comp["costo"]["cache"]}


def _hora(perfil: str, version: str) -> dict:
    return M.modelo(M.Parametros(perfil=perfil, version=version))


def por_hora() -> dict:
    salida = {}
    for perfil in ("lab", "prod"):
        v3, v4 = _hora(perfil, "v3"), _hora(perfil, "v4")
        salida[perfil] = {"v3": round(v3["costo_por_hora_usd"], 6), "v4": round(v4["costo_por_hora_usd"], 6),
                          "parcial": any(l["costo_usd"] is None for l in v4["fijas_por_hora"]),
                          "lineas_v4": [{k: l[k] for k in ("partida", "cantidad", "marca")}
                                        | {"usd": None if l["costo_usd"] is None else round(l["costo_usd"], 6)}
                                        for l in v4["fijas_por_hora"]]}
    return salida


def _mes(perfil: str, consultas: str) -> dict:
    r = M.modelo(M.Parametros(perfil=perfil, version="v4", consultas_dia=float(consultas)))
    return {"total_mes_usd": round(r["total_mes_usd"], 4), "costo_fijo_mes_usd": round(r["costo_fijo_mes_usd"], 4),
            "costo_por_consulta_usd": round(r["costo_por_consulta_usd"], 8), "parcial": r["parcial"],
            "partidas_no_medidas": r["partidas_no_medidas"]}


def por_mes() -> dict:
    return {"horas_dia": M.Parametros().horas_dia, "lab": {"100": _mes("lab", "100")},
            "prod": {v: _mes("prod", v) for v in VOLUMENES}}


def _tokens(l: dict) -> int:
    return sum(l.get(k) or 0 for k in ("tokens_entrada", "tokens_salida", "tokens_cache_lectura", "tokens_cache_escritura"))


def alarmas(consulta: dict) -> dict:
    """ADR 0021 §6: which alarm should fire, from activity 3's tasks; a firing alarm is the alarm working."""
    detalle = _detalle("cache_detalle.jsonl")
    mayor = max(detalle, key=_tokens)
    cara = max(detalle, key=lambda l: l.get("costo_usd") or 0)
    umbral_tokens = constante(TABLERO, "UMBRAL_TOKENS")
    umbral_hora = constante(TABLERO, "UMBRAL_GASTO_HORA_USD")
    techo = perillas.tope_de_la_tarea(PRESUPUESTO)["usd"]
    hora = consulta["escenarios"]["optimista"]["con_calentamiento_usd"]
    return {"tokens": {"umbral": umbral_tokens, "maximo_actividad_3": {"id": mayor["id"], "tokens": _tokens(mayor)},
                       "predice_disparo": _tokens(mayor) > umbral_tokens},
            "costo_por_consulta": {"umbral_usd": techo, "maximo_actividad_3": {"id": cara["id"],
                                                                              "usd": round(cara["costo_usd"], 6)},
                                   "predice_disparo": cara["costo_usd"] > techo},
            "gasto_por_hora": {"umbral_usd": umbral_hora, "corrida_optimista_usd": hora,
                               "predice_disparo": hora > umbral_hora}}


def predecir() -> dict:
    consulta = por_consulta()
    return {"fecha": FECHA, "adr": "0021", "presupuesto_tarea": PRESUPUESTO,
            "fuente": "resultados/cache_prediccion.json, cache_comparacion.json, cache_detalle.jsonl; "
                      "semana-19/costos/modelo.py v3 and v4, precios.json; infra/cdk/tablero.py; agente/perillas.py",
            "por_consulta": consulta, "por_hora": por_hora(), "por_mes": por_mes(), "alarmas": alarmas(consulta)}


def main() -> int:  # pragma: no cover - writes the file the tests pin
    SALIDA.write_text(json.dumps(predecir(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(SALIDA)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
