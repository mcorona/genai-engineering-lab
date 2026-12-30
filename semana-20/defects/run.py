"""Week 26: the live run on AWS that shows whether the three LegacyBridge defects are closed.

    .venv/bin/python semana-20/defects/run.py                                   simulation: plan and caps, no AWS
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/defects/run.py --yes     the run (Manuel runs it)
    .venv/bin/python semana-20/defects/run.py --report                          the verdicts again, offline

It is week 20's optimized run, with the same configuration, the same check of the deployed agent's code and the same caps
(1.50 USD and 2,200,000 tokens), plus five repeats of s02-es, the question whose list left out a critical product. The
repeats are not part of the pass rate. Everything goes to semana-26/results/live_aws/, so no earlier evidence changes.

The approval check runs apart and leaves its file in the same folder:

    S19_PERFIL=manuel-admin .venv/bin/python semana-19/eval/aprobacion_e2e.py --yes --output semana-26/results/live_aws

The verdicts follow semana-26/results/defects.md. A defect is "open" when something shows it, "closed" only when everything
was measured and nothing shows it, and "not_measured" otherwise. The exit code is 0 only when the three are closed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "semana-19"))
from agente import idioma  # noqa: E402
from comun.cargar import cargar  # noqa: E402

LIVE = ROOT / "semana-26" / "results" / "live_aws"
APPROVAL = "aprobacion_e2e.json"      # semana-19/eval/aprobacion_e2e.py
LIST_TASK, REPEATS = "s02-es", 5      # with the warm-up, six answers
CAP_USD, CAP_TOKENS = 1.50, 2_200_000
APPROVAL_STEPS = [0, 1, 2, 3, 4, 5]
NOT_RUN = ("no_corrida", "error_api", "sin_respuesta", "en_curso")

OPT = cargar("optimized_run_for_defects", ROOT / "semana-20" / "optimizado" / "corrida.py")


def run_settings(LB):
    optimized = OPT.corrida(LB)
    return LB.Corrida(salida=LIVE, detalle=LIVE / "detail.jsonl", tope_usd=CAP_USD, tope_tokens=CAP_TOKENS,
                      costo_esperado_tarea=optimized.costo_esperado_tarea, exigir=optimized.exigir,
                      columnas_detalle=OPT.columnas, codigo_al_dia=optimized.codigo_al_dia,
                      repeticiones=(LIST_TASK,) * REPEATS)


def baseline() -> dict[str, bool]:
    """The 20 tasks of week 20's optimized run: did each one pass?"""
    return {line["id"]: bool(line["exito"]) for line in OPT._jsonl(OPT.DETALLE) if line["fase"] == "principal"}


def _status(shown: bool, complete: bool) -> str:
    return "open" if shown else "closed" if complete else "not_measured"


def _ran(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r["estado"] not in NOT_RUN]


def _passed(row: dict) -> bool:
    return bool((row.get("verificacion") or {}).get("exito"))


def language_verdict(data: dict, base: dict[str, bool], week_10_rule: Callable) -> dict:
    """No answer in the other language in any task, and a pass rate not lower than the baseline by week 10's rule."""
    rows = _ran(data["calentamiento"] + data["filas"] + data["repeticiones"])
    wrong = [r["id_tarea"] for r in rows if idioma.en_otro_idioma(r, r["idioma"])]
    confirmed = sum(r["idioma"] == "en" and idioma.idioma_de(r.get("respuesta")) == "en" for r in rows)
    passed = {r["id_tarea"]: _passed(r) for r in _ran(data["filas"])}
    complete = passed.keys() == base.keys()
    rule = OPT._regla(passed, base, week_10_rule) if complete else None
    worse = complete and any(group["regresion"] for group in rule.values())
    return {"status": _status(bool(wrong) or worse, complete), "wrong_language": wrong,
            "english_answers_confirmed": confirmed, "rule": rule}


def list_verdict(data: dict) -> dict:
    """The list is right every time: the warm-up and the repeats."""
    rows = _ran([r for r in data["calentamiento"] + data["repeticiones"] if r["id_tarea"] == LIST_TASK])
    right = sum(map(_passed, rows))
    return {"status": _status(right < len(rows), len(rows) == REPEATS + 1), "right": right, "measured": len(rows)}


def approver_verdict(approval: dict | None) -> dict:
    """The approval check passes from start to end. Its step 3 reads the order before approving it."""
    steps = (approval or {}).get("pasos") or []
    failed = [s["paso"] for s in steps if not s["ok"]]
    return {"status": _status(bool(failed), [s["paso"] for s in steps] == APPROVAL_STEPS), "failed_steps": failed}


def verdicts(data: dict, approval: dict | None, base: dict[str, bool], week_10_rule: Callable) -> dict:
    return {"approver_view": approver_verdict(approval), "language": language_verdict(data, base, week_10_rule),
            "list": list_verdict(data)}


def _json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def report(week_10_rule: Callable) -> int:
    data = _json(LIVE / "crudo_eval.json")
    if data is None:
        raise SystemExit("there is no saved run yet: run it with --yes")
    result = verdicts(data, _json(LIVE / APPROVAL), baseline(), week_10_rule)
    text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (LIVE / "verdicts.json").write_text(text, encoding="utf-8")
    print(text)
    return 0 if all(v["status"] == "closed" for v in result.values()) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    ap.add_argument("--report", action="store_true", help="the verdicts from the saved run, without AWS")
    a = ap.parse_args(argv)
    LB = OPT.linea_base()
    # Before the run: it loads week 13's `agente`, and week 19's eval cannot be loaded after it (live, 2026-12-30).
    week_10_rule = LB._eval_aws().regla_semana10
    if a.report:
        return report(week_10_rule)
    code = LB.main(["--si"] if a.si else [], corrida=run_settings(LB))
    return report(week_10_rule) if a.si and code == 0 else code


if __name__ == "__main__":
    raise SystemExit(main())
