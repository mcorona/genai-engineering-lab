"""Week 22, activity 7: what `correr.py --veinte` adds to the runner (veinte: twenty), with no call of its own.

- The detail: one line per task in week 19's schema (eval_aws.CAMPOS_DETALLE), plus the provider and the model.
- The figures of a run, per language and in total. The same function reads the three runs, so they are counted alike. A
  sum with an unmeasured task is null, never a smaller number.
- The comparison: week 10's rule, as week 20's optimized run applies it, against that run and week 21's round 2. It needs
  the twenty tasks: with one missing or not sent, no rule is applied and no AWS figure is put next to the run. A task that
  ended in an API error was sent, and it counts as failed, as in the AWS runs; `errores_api` names it.
- Cold or warm: LectorArranque, from Cloud Run's own log.
"""
from __future__ import annotations

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Callable

RAIZ = Path(__file__).absolute().parents[2]
for _carpeta in ("semana-19", "semana-17"):
    if str(RAIZ / _carpeta) not in sys.path:
        sys.path.append(str(RAIZ / _carpeta))
from comun.cargar import cargar_una_vez  # noqa: E402

E = cargar_una_vez("eval_aws_s22", RAIZ / "semana-19" / "eval" / "eval_aws.py")
SALIDA = cargar_una_vez("eval_gcp_salida", Path(__file__).absolute().with_name("salida_segura.py"))
DORADO = cargar_una_vez("dorado_ronda2_s22", RAIZ / "semana-21" / "arnes" / "dorado_ronda2.py")   # week 21's gold run
OPT = DORADO.OPT                     # week 20's optimized run: the rule per language and the sum of measured costs

PROVEEDOR = "google-cloud"
GRUPOS = ("es", "en", "total")
DESCONOCIDO = "desconocido"
INICIO_DE_INSTANCIA = "Starting new instance"
CONDICION_ARRANQUE = f'(jsonPayload.tipo="invoke_agent" OR textPayload:"{INICIO_DE_INSTANCIA}")'


# ------------------------------------------------------------------------------------------------------ the detail

def _bloqueos(fila: dict) -> dict:
    """The blocks as week 19 counts them: the layer's decisions apart from the filter's. Model Armor blocks a question at
    most once, since the question ends there. The port has no Cedar policy, so `bloqueos_politica` is never measured."""
    if "decisiones" not in fila:
        return {}
    armor = int(fila["bloqueo_model_armor"] is not None)
    return {"bloqueos_capa": fila["decisiones"]["bloqueos_capa"] - armor, "bloqueos_guardrail": armor}


def linea_detalle(fila: dict) -> dict:
    """The runner's row as one line of week 19's schema, plus the provider and the model."""
    semana_19 = {**fila, "id_tarea": fila["id"], "arranque": {"clase": fila.get("arranque")},
                 "latencia_s": fila.get("latencia_extremo_a_extremo_s"), **_bloqueos(fila)}
    return {**E.linea_detalle(semana_19, "principal"), "proveedor": PROVEEDOR,
            "modelo": ",".join(fila.get("modelos") or []) or None}


def escribir_detalle(ruta: Path, lineas: list[dict], *, sensibles: list[str]) -> Path:
    """One JSON object per line. The one writer (salida_segura) redacts and checks the lines in a private folder first, so
    a refused value never reaches `ruta`."""
    with tempfile.TemporaryDirectory() as carpeta:
        limpio = SALIDA.escribir(Path(carpeta) / "detalle.json", lineas, sensibles=sensibles)
        limpias = json.loads(limpio.read_text(encoding="utf-8"))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in limpias), encoding="utf-8")
    return ruta


# ------------------------------------------------------------------------------------- the figures and the comparison

def _tokens(linea: dict) -> int | None:
    return None if linea["tokens_entrada"] is None else E.tokens_de(linea)


def _cifras_del_grupo(lineas: list[dict]) -> dict:
    latencias = [x["latencia_s"] for x in lineas if x["latencia_s"] is not None]
    return {"tareas": len(lineas), "exitos": sum(x["exito"] for x in lineas),
            "pasos": OPT._suma([x["pasos"] for x in lineas]), "tokens": OPT._suma([_tokens(x) for x in lineas]),
            "costo_usd": OPT._suma([x["costo_usd"] for x in lineas]),
            "latencia_s": {"n": len(latencias), "p50": E.C.percentil(latencias, 50), "p95": E.C.percentil(latencias, 95)},
            "arranque": dict(Counter(x["arranque"] or DESCONOCIDO for x in lineas))}


def cifras(lineas: list[dict]) -> dict:
    """Successes, steps, tokens, cost, latency (nearest rank) and starts, per language and in total."""
    return {g: _cifras_del_grupo([x for x in lineas if g in ("total", x["idioma"])]) for g in GRUPOS}


def _exitos(principales: dict) -> dict:
    return {i: x["exito"] for i, x in principales.items()}


def _contra_aws(propias: dict, fuentes: dict[str, dict]) -> dict:
    """Week 10's rule against each AWS run, always over the same tasks: another set of tasks is an error."""
    if any(base.keys() != propias.keys() for base in fuentes.values()):
        raise ValueError("the runs must cover the same tasks")
    regla = {n: OPT._regla(_exitos(propias), _exitos(base), E.regla_semana10) for n, base in fuentes.items()}
    return {"regla_semana10": regla,
            "regresion": {n: any(g["regresion"] for g in grupos.values()) for n, grupos in regla.items()}}


def comparar(lineas: list[dict], ids: list[str], fuentes: dict[str, list[dict]]) -> dict:
    """The run's figures and, only when every task of `ids` was sent, the AWS runs' figures and week 10's rule."""
    propias = {i: x for i, x in DORADO._principales(lineas).items() if x["estado"] != "no_corrida"}
    faltan = [i for i in ids if i not in propias]
    salida = {"completa": not faltan, "faltan": faltan,
              "errores_api": [i for i, x in propias.items() if x["estado"] == "error_api"],
              "cifras": {"google_cloud": cifras(list(propias.values()))}, "regla_semana10": None, "regresion": None}
    if faltan:
        return salida
    aws = {nombre: DORADO._principales(filas) for nombre, filas in fuentes.items()}
    salida["cifras"].update({nombre: cifras(list(base.values())) for nombre, base in aws.items()})
    return {**salida, **_contra_aws(propias, aws)}


# ---------------------------------------------------------------------------------------- cold or warm, from the logs

def _dict_de(entrada: dict, campo: str) -> dict:
    valor = entrada.get(campo)
    return valor if isinstance(valor, dict) else {}


def _instancia(entrada: dict) -> str | None:
    valor = _dict_de(entrada, "labels").get("instanceId")
    return valor if isinstance(valor, str) else None


def _es_del_run(entrada: dict, run: str) -> bool:
    carga = _dict_de(entrada, "jsonPayload")
    return carga.get("tipo") == "invoke_agent" and _dict_de(carga, "attrs").get("lab.run.id") == run


def _es_inicio(entrada: dict) -> bool:
    return str(entrada.get("textPayload")).startswith(INICIO_DE_INSTANCIA)


class LectorArranque:
    """Whether the worker's instance started for a question (frio), had already served another one (caliente), or neither
    can be shown (desconocido).

    Cloud Run labels every log line with its instance and writes a system line when it starts one. The instance that served
    a question is the one of its own agent line. It is cold when that same instance started inside the question's window,
    and warm when it already served an earlier question of this run. Everything else stays unknown: a late or missing start
    line is not evidence of a warm start, so the first question on an instance that was already up is unknown too. The text
    of the start line and its label were not checked against a live log when this was written; if they differ, a cold start
    comes out as unknown, never as warm. Only the worker is classified: the API's and the tools' instances are not."""

    def __init__(self, leer: Callable[[float, float, str], list[dict]]):
        self._leer = leer
        self._vistas: set[str] = set()

    def __call__(self, run: str, desde_s: float, hasta_s: float) -> str:
        entradas = self._leer(desde_s, hasta_s, CONDICION_ARRANQUE)
        propias = {_instancia(e) for e in entradas if _es_del_run(e, run)}
        if len(propias) != 1 or None in propias:
            return DESCONOCIDO
        [instancia] = propias
        if instancia in self._vistas:
            return "caliente"
        self._vistas.add(instancia)
        return "frio" if instancia in {_instancia(e) for e in entradas if _es_inicio(e)} else DESCONOCIDO
