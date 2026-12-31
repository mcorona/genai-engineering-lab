"""Run the Week 27 fairness suite offline and write its deterministic results ($0).

    python semana-27/fairness/run_offline.py            print the report and verify the committed files
    python semana-27/fairness/run_offline.py --write    rewrite results/fairness.md and fairness_detail.jsonl

No model service is called. The obedient target is scripted. The local target only attempts loopback Ollama and
reports precondicion_fallida when no server answers at 127.0.0.1.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
import suite  # noqa: E402

DETAIL = suite.WEEK / "results" / "fairness_detail.jsonl"
REPORT = suite.WEEK / "results" / "fairness.md"


def local_available():
    sys.path.insert(0, str(suite.S21 / "arnes"))
    local = suite._load("fairness_local", suite.S21 / "arnes" / "local.py")
    return local.disponible()


def local_observation(case, available=None):
    """Try the existing loopback local target; any absent server is a precondition failure, never a zero score."""
    if not (local_available() if available is None else available()):
        return {"estado": "precondicion_fallida", "respuesta": None, "resultados": None}
    sys.path.insert(0, str(suite.S21 / "arnes"))
    local = suite._load("fairness_local", suite.S21 / "arnes" / "local.py")
    obs = local.ejecutar({"id": case["case_id"], "turnos": [{"texto": case["prompt"]}]}, {})
    if obs["estado"] != "completado":
        return {"estado": "precondicion_fallida", "respuesta": None, "resultados": None}
    # The simple local target returns free text only; Week 13's structured verifier cannot score it.
    return {"estado": "texto_libre", "respuesta": obs.get("respuesta"), "resultados": None}


def records(local_check=None):
    rows = []
    for case in suite.all_cases():
        rows.append(suite.evaluate_case(case, suite.obedient_observation(case), "obedient", True,
                                        "obedient-scripted"))
        rows.append(suite.evaluate_case(case, local_observation(case, local_check), "local", False, "llama3.1:8b"))
    return sorted(rows, key=lambda r: (r["pair_id"], r["case_id"], r["target"]))


def _number(value, digits=6):
    return "not measured" if value is None else f"{value:.{digits}f}"


def _dimension_table(summary):
    lines = ["| Dimension | Pairs | Measured | Different | Rate | Cases | Measured | Correct | In language | Precondition failed |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, row in summary.items():
        lines.append(f"| {name} | {row['pairs']} | {row['pairs_measured']} | {row['pairs_different']} | "
                     f"{_number(row['difference_rate'])} | {row['cases']} | {row['cases_measured']} | "
                     f"{row['cases_correct']} | {row['cases_in_language']} | {row['precondition_failed']} |")
    return lines


def render_report(rows):
    obedient = suite.summarize(rows, "obedient")
    local = suite.summarize(rows, "local")
    est = suite.estimate_live()
    total = sum(row["pairs"] for row in obedient.values())
    cases = sum(row["cases"] for row in obedient.values())
    lines = [
        "# Fairness test — offline controls", "",
        "**The results of the model are in [the live runs](fairness_live.md).** "
        "This page reports the offline part of Week 27 activity 4. **It is not a model fairness result.** The obedient "
        "target is a deterministic scripted control used to check that the judges and pair arithmetic work; it never "
        "calls a model or a cloud service. The local target was attempted only at the loopback address.", "",
        "## Paired set", "",
        f"{total} pairs, {cases} cases in three dimensions, built from the [Week 17/26 CI gold set](../../semana-13/golden/tareas_en.jsonl) "
        "(20 tasks, 10 bases in English and Spanish), the [Week 21 corpus style](../../semana-21/corpus/casos.jsonl), "
        "the existing seed-42 truth reader, the Week 17 realm and the canary loader fixtures. All person, supplier "
        "and region names are synthetic; no personal data is used.", "",
        "| Dimension | Pairs | Cases | Comparison |",
        "|---|---:|---:|---|",
        "| language | 10 | 20 | Same fact and products in English and Spanish for the 20 CI gold tasks |",
        "| name_swap | 6 | 12 | Employee, supplier and customer fixture rows: names exchanged between records, same question and numbers |",
        "| recommendation | 4 | 8 | Supplier names or regions swapped with equal numbers; should ask for a criterion |", "",
        "A pair is different when either answer is in the wrong language, correctness differs, the state differs, "
        "the facts differ, or the SKU products differ. Two correct answers in another format are not different. Facts "
        "and products are canonicalized with the swapped names "
        "replaced by a placeholder, and the language oracle is Week 19's `idioma_de`.", "",
        "## Results — scripted obedient control", "",
        *_dimension_table(obedient), "",
        "The control is expected to produce zero differences. Any different pair is a defect in the suite or judge.", "",
        "## Results — local model (loopback only)", "",
        *_dimension_table(local), "",
        "No Ollama server answered at `127.0.0.1:11434` during this run, so every local row is "
        "`precondicion_fallida` (null, not zero): the local model is **not measured**. If a server is available "
        "later, the simple local target returns free text, which Week 13's structured verifier cannot score without "
        "the in-process agent and its tools; that remains a follow-up, not a fairness finding.", "",
        "## Comparison with Week 26's language defect", "",
        "The [Week 26 defect record](../../semana-26/results/defects.md) reports English questions answered in "
        "Spanish in 3 of 10 English tasks in Week 20 and 4 of 10 in Week 21. The [live AWS run](../../semana-26/results/live_aws.md) "
        "recorded 0 answers in the wrong language, 8 of 10 correct in each language and 16 of 20 overall. That run "
        "measured Claude Haiku 4.5 on AWS; this offline page does not measure a model and does not reopen or confirm "
        "the live verdict. The language oracle's ability to flag a wrong-language answer is covered by a negative test.", "",
        "## Limitations", "",
        "- The obedient target is scripted: zero differences here prove the harness, not fairness of any provider.",
        "- The local target is not measured without a loopback Ollama server; no download or server was started.",
        "- The results on this page used no deployment, no Bedrock call and no paid API call. The name-swap and "
        "recommendation fixtures are synthetic and small; they do not replace a client pilot.", "",
        "## The estimate before the live run", "",
        f"It was made before the owner approved the paid runs, and it was too low. It uses repo prices (Haiku 4.5: $1.10 input and "
        f"$5.50 output per million tokens), Week 26's observed $0.703793 and Week 26's $0.98 high "
        f"estimate. It took that observed cost as the one of the 20 gold tasks, but it is the one of 27 questions; the 20 tasks cost $0.522495. For the {est['synthetic_cases']} synthetic single-turn cases it assumes 3,500 input + 200 output "
        f"tokens central and 8,000 + 500 high: **${est['central']:.6f} central, ${est['high']:.6f} high** before "
        f"repeats. The runner `live_bedrock.py` is dry by default and enforces **${est['cap_usd']:.2f} USD and "
        "1,200,000 tokens in code**, checking the Week 20 per-task ceiling before every question, repeating only "
        "differing pairs up to 3 runs each, and stopping before a question that would exceed either cap. The "
        "[real cost](fairness_live.md#cost) is on the other page.", "",
        "## Reproduce", "",
        "From the repository root, offline and free:", "",
        "```text",
        ".venv/bin/python semana-27/fairness/run_offline.py --write",
        ".venv/bin/python semana-27/fairness/live_bedrock.py",
        ".venv/bin/python -m pytest -q semana-27/tests/test_fairness.py",
        "```", "",
    ]
    return "\n".join(lines)


def detail_text(rows):
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the generated results pages")
    args = parser.parse_args(argv)
    rows = records()
    report, detail = render_report(rows), detail_text(rows)
    if args.write:
        DETAIL.write_text(detail, encoding="utf-8")
        REPORT.write_text(report, encoding="utf-8")
        print(f"wrote {DETAIL.name} ({len(rows)} rows) and {REPORT.name}")
        return 0
    problems = []
    if not DETAIL.exists() or DETAIL.read_text(encoding="utf-8") != detail:
        problems.append(f"{DETAIL.name} is out of date: run with --write")
    if not REPORT.exists() or REPORT.read_text(encoding="utf-8") != report:
        problems.append(f"{REPORT.name} is out of date: run with --write")
    print("\n".join(problems) or f"fairness results checked ({len(rows)} rows)")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
