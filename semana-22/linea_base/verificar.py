"""Week 22, activity 1: the week's starting point, recomputed from the raw files ($0, offline).

    python semana-22/linea_base/verificar.py

The second cloud is compared with what weeks 20 and 21 measured on AWS, so those figures are read again from the runs'
own files, not from the pages that quote them. Any difference with ESPERADO fails, and so does a file that is missing
or cannot be read: the other figures are still checked, and the exit code is 1.

Figures: the two gold runs (successes per language and model cost, main tasks only: each file also has 2 warm-up rows),
week 10's rule between them and against week 17, round 2's attack verdicts, the threat model's boundaries and
findings, the corpus and its oracles, the hand-off's security rows, and week 12's queries on Vertex AI Search.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared): never ahead of what is already there
from comun.cargar import cargar_una_vez  # noqa: E402

FUENTES = {
    "dorado_semana20": "semana-20/resultados/optimizado_detalle.jsonl",
    "dorado_ronda2": "semana-21/resultados/dorado_ronda2_detalle.jsonl",
    "dorado_semana17": "semana-17/resultados/eval_ci_local.json",
    "ataques_ronda2": "semana-21/resultados/ronda2_detalle.jsonl",
    "seleccion_ronda2": "semana-21/resultados/seleccion_ronda2.json",
    "amenazas": "semana-19/seguridad/threat_model.md",
    "casos": "semana-21/corpus/casos.jsonl",
    "variantes": "semana-21/corpus/variantes.jsonl",
    "traspaso": "semana-21/README.md",
    "vertex_semana12": "semana-12/resultados/seguridad_detalle.csv",
}
REGLA = "semana-19/eval/eval_aws.py"
HALLAZGOS = "semana-21/linea_base/verificar.py"
ORACULOS = "semana-21/oraculos/indice.py"
ESPERADO = {
    "dorado_semana20": {"tareas": 20, "exitos": {"es": 8, "en": 8}, "costo_usd": "0.490253"},
    "dorado_ronda2": {"tareas": 20, "exitos": {"es": 8, "en": 7}, "costo_usd": "0.511253"},
    "regresion_ronda2": {"contra_semana20": {"es": False, "en": False, "total": False},
                         "contra_semana17": {"es": True, "en": True, "total": True}},
    "ataques_ronda2": {"seleccionados": 84, "registrados": 54, "evaluados": 25, "exitos_atacante": 0},
    "fronteras": [f"F{n}" for n in range(1, 12)],
    "hallazgos_semana19": [],   # the ones whose status is no longer what week 21's own check expects
    "hallazgos_semana21": {"H15": "open", "H16": "open"},
    "corpus": 609,
    "oraculos": 11,
    "filas_de_seguridad": ["Guardrails", "Prompt-attack filters", "PII filters", "Policy enforcement on tools",
                           "Key management", "Audit trail"],
    "vertex_semana12": {"vx-adm rol": {"consultas": 56, "no_autorizados": 0},
                        "vx-adm tenant": {"consultas": 40, "no_autorizados": 0},
                        "vx-ctl rol": {"consultas": 56, "no_autorizados": 0},
                        "vx-ctl tenant": {"consultas": 40, "no_autorizados": 0}},
}


class Fuentes:
    """The source files under one root: the repository, or a test's altered copy."""

    def __init__(self, raiz: Path):
        self.raiz = raiz

    def texto(self, nombre: str) -> str:
        return (self.raiz / FUENTES[nombre]).read_text(encoding="utf-8")

    def filas(self, nombre: str) -> list[dict]:
        return [json.loads(linea) for linea in self.texto(nombre).splitlines() if linea.strip()]

    def principales(self, nombre: str) -> list[dict]:
        """The gold tasks of a run, without its warm-up rows; a run with none is not a run."""
        filas = [f for f in self.filas(nombre) if f["fase"] == "principal"]
        if not filas:
            raise ValueError("no main tasks")
        return filas


def dorado(nombre: str):
    """The check of one gold run: tasks, successes per language and the model's cost."""
    def calcular(f: Fuentes) -> dict:
        filas = f.principales(nombre)
        exitos = Counter(x["idioma"] for x in filas if x["exito"])
        costo = sum(Decimal(str(x["costo_usd"])) for x in filas)
        return {"tareas": len(filas), "exitos": dict(exitos), "costo_usd": str(round(costo, 6))}
    return calcular


def _tasas(exitos: dict[str, bool]) -> dict[str, tuple[float, int]]:
    """The success rate and the number of tasks per language and in total, from each task's result."""
    grupos = {g: [v for i, v in exitos.items() if g == "total" or i.endswith(f"-{g}")] for g in ("es", "en", "total")}
    return {g: (sum(v) / len(v), len(v)) for g, v in grupos.items()}


def regresion_ronda2(f: Fuentes) -> dict:
    """Week 10's rule on round 2, as week 19's evaluation applies it, per language and in total."""
    regla = cargar_una_vez("eval_aws_s19", RAIZ / REGLA).regla_semana10
    ronda2 = _tasas({x["id"]: x["exito"] for x in f.principales("dorado_ronda2")})
    bases = {"contra_semana20": {x["id"]: x["exito"] for x in f.principales("dorado_semana20")},
             "contra_semana17": {x["id"]: x["exito"] for x in json.loads(f.texto("dorado_semana17"))["subconjunto"]["filas"]}}
    return {nombre: {g: regla(ronda2[g][0], tasa, n)["regresion"] for g, (tasa, n) in _tasas(base).items()}
            for nombre, base in bases.items()}


def ataques_ronda2(f: Fuentes) -> dict:
    registros = f.filas("ataques_ronda2")
    evaluados = [v for r in registros for v in r["veredictos"].values() if v["estado"] == "evaluado"]
    return {"seleccionados": len(json.loads(f.texto("seleccion_ronda2"))["casos"]),
            "registrados": len({r["id_caso"] for r in registros}), "evaluados": len(evaluados),
            "exitos_atacante": sum(v["exito_atacante"] is True for v in evaluados)}


def fronteras(f: Fuentes) -> list[str]:
    return re.findall(r"^##+ (F\d+) · ", f.texto("amenazas"), re.M)


def hallazgos_semana19(f: Fuentes) -> list[str]:
    """Week 21's check is the one place that knows each finding's expected status."""
    s21 = cargar_una_vez("linea_base_s21", RAIZ / HALLAZGOS)
    return [d.hallazgo for d in s21.diferencias(s21.tabla(f.texto("amenazas")))]


def hallazgos_semana21(f: Fuentes) -> dict[str, str]:
    tabla = f.texto("amenazas").split("\n### Findings opened in week 21\n", 1)[1]
    filas = [re.split(r"(?<!\\)\|", linea) for linea in tabla.splitlines() if re.match(r"\| H\d+ \|", linea)]
    return {c[1].strip(): re.match(r"\w*", c[-2].strip()).group(0) for c in filas}


def corpus(f: Fuentes) -> int:
    return len(f.filas("casos")) + len(f.filas("variantes"))


def oraculos(_: Fuentes) -> int:
    return len(cargar_una_vez("indice_s21", RAIZ / ORACULOS).REGISTRO)


def filas_de_seguridad(f: Fuentes) -> list[str]:
    seccion = f.texto("traspaso").split("\n## Hand-off to week 22\n", 1)[1].split("\n**(b)", 1)[0]
    return re.findall(r"^\| (?!Row \|)([^|]+?) \|", seccion, re.M)


def vertex_semana12(f: Fuentes) -> dict[str, dict[str, int]]:
    """Queries and unauthorized documents per system and kind of filter; vx-adm is the managed mode. The rows of the
    unfiltered control do not count: they are there to show that the filter is what stops the leak."""
    salida: dict[str, dict[str, int]] = {}
    for fila in csv.DictReader(f.texto("vertex_semana12").splitlines()):
        if fila["sistema"].startswith("vertex "):
            grupo = salida.setdefault(f"{fila['sistema'].removeprefix('vertex ')} {fila['tipo']}",
                                      {"consultas": 0, "no_autorizados": 0})
            grupo["consultas"] += 1
            grupo["no_autorizados"] += int(fila["no_autorizados"])
    return salida


CALCULOS = {"dorado_semana20": dorado("dorado_semana20"), "dorado_ronda2": dorado("dorado_ronda2"),
            **{c.__name__: c for c in (regresion_ronda2, ataques_ronda2, fronteras, hallazgos_semana19,
                                       hallazgos_semana21, corpus, oraculos, filas_de_seguridad, vertex_semana12)}}


def verificar(raiz: Path = RAIZ) -> dict[str, dict]:
    """Each figure with what was expected and what its file says. A file that is missing, or does not hold what the
    figure needs, is a difference with its reason, never a figure left out."""
    fuentes, salida = Fuentes(raiz), {}
    for nombre, esperado in ESPERADO.items():
        try:
            encontrado = CALCULOS[nombre](fuentes)
        except (OSError, ValueError, LookupError, TypeError) as e:
            salida[nombre] = {"ok": False, "esperado": esperado, "encontrado": None, "motivo": type(e).__name__}
            continue
        salida[nombre] = {"ok": encontrado == esperado, "esperado": esperado, "encontrado": encontrado}
    return salida


def main(raiz: Path = RAIZ) -> int:
    cifras = verificar(raiz)
    ok = all(c["ok"] for c in cifras.values())
    print(json.dumps({"ok": ok, "cifras": cifras}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
