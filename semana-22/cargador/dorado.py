"""Week 22, activity 5: the golden answers the loader job checks on Cloud SQL (dorado: golden), written from the repository.

    python semana-22/cargador/dorado.py > semana-22/cargador/dorado.json

For each answer key of the 20 golden tasks: the reference query of week 13 and the rows AWS returned for it (week 21's
round 2, recomputed on RDS by the week 19 loader). The job runs the same queries on Cloud SQL and compares. The data is
the synthetic seed 42. A test fails when the file and its sources differ.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
CORRIDA_AWS = RAIZ / "semana-21" / "resultados" / "dorado_ronda2" / "crudo_eval.json"
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar_una_vez  # noqa: E402


def dorado() -> dict[str, dict]:
    """{"<task>/<key>": {"sql": the reference query, "filas": AWS's rows}} for the golden tasks that have an answer."""
    evaluacion = cargar_una_vez("eval_aws_s19", RAIZ / "semana-19" / "eval" / "eval_aws.py")
    de_aws = json.loads(CORRIDA_AWS.read_text(encoding="utf-8"))["esperados"]
    consultas = evaluacion.consultas_esperadas(evaluacion.tareas_ci())
    return {clave: {"sql": sql, "filas": de_aws[clave]} for clave, sql in sorted(consultas.items())}


if __name__ == "__main__":
    print(json.dumps(dorado(), ensure_ascii=False, indent=1))
