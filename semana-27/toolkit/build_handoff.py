"""Check the Week 27 assignments against the original records and print or verify the table."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))
from reading_pages import ROOT, WEEK, load, markdown_table, run

# The shared page module may already be cached after a different command ran.
sys.path.insert(0, str(ROOT / "semana-26/toolkit"))
import build_controls
import check_assessment
import check_register
import check_system
from jsonschema import Draft202012Validator

FILE = WEEK / "handoff.json"
PAGE = WEEK / "results/handoff.md"
PLAN = WEEK / "Fas6Sema27.md"
# What weeks 25 and 26 handed off. Four harms came from week 26's README; the other rows said "week 27" until activity 8 updated them.
ASSIGNED = {
    "harm": {"unequal-quality", "supplier-ranking", "exposed-note", "staff-monitoring", "not-told", "offensive-text"},
    "description": {"6.5.5"},
    "control": {"A.4.4", "A.5.4", "A.8.2", "A.10.2", "A.10.3"},
    "rule": {"eu-art50-tell-people-it-is-ai", "eu-art50-mark-generated-content", "eu-art53-copyright-training-summary", "nist-rmf-govern",
             "nist-genai-cbrn", "nist-genai-dangerous-content", "nist-genai-data-privacy", "nist-genai-harmful-bias", "nist-genai-human-ai",
             "nist-genai-intellectual-property", "nist-genai-abusive-content", "nist-genai-value-chain", "us-ca-ccpa-risk-assessment"},
}
MARK = re.compile(r"\bweek 27\b", re.I)


def marked(rows):
    """Include prose referrals without changing their verdict or next owner."""
    return {key for key, row in rows.items() if MARK.search(json.dumps(row))}


def inputs():
    assessment = load(check_assessment.LEGACYBRIDGE)
    controls = load(build_controls.FILE)
    system = load(check_system.LEGACYBRIDGE)
    ids = check_system.register_ids(check_register.HERE)
    errors = (check_register.defects(check_register.HERE) or check_system.defects(system, ids, ROOT)
              or check_assessment.defects(assessment) or build_controls.defects(controls))
    if errors:
        raise ValueError("invalid Week 25 or Week 26 input")
    return {"harm": {h["id"]: h for h in assessment["harms"]}, "description": assessment["description"],
            "control": controls["entries"], "rule": system["entries"]}


def schedule():
    titles = re.findall(r"^### ([2-7])\. (.+)$", PLAN.read_text(encoding="utf-8"), re.M)
    return {int(number): title for number, title in titles}


def defects(data):
    source = inputs()
    if gone := sorted(key for kind, keys in ASSIGNED.items() for key in keys - set(source[kind])):
        return [f"missing assigned row: {key}" for key in gone]
    required = {kind: ASSIGNED[kind] | marked(rows) for kind, rows in source.items()}
    activities = {"type": "array", "minItems": 1, "uniqueItems": True,
                  "items": {"type": "integer", "enum": list(schedule())}}
    groups = {kind: {"type": "object", "required": sorted(keys), "additionalProperties": False,
                     "properties": {key: activities for key in keys}} for kind, keys in required.items()}
    schema = {"type": "object", "required": list(groups), "properties": groups, "additionalProperties": False}
    return [f"invalid or missing assignment: {err.json_path}" for err in Draft202012Validator(schema).iter_errors(data)]


def detail(kind, key, row):
    if kind == "harm":
        return f"{row['says']} Treatment: {row['treatment']['action']}"
    if kind == "description":
        return " ".join(item["missing"] for item in row if "missing" in item)
    return row.get("missing", row["reason"])


def content(data):
    sources = inputs()
    rows = [(kind, f"`{key}`", detail(kind, key, sources[kind][key]), ", ".join(map(str, numbers)))
            for kind, assignments in data.items() for key, numbers in assignments.items()]
    return "\n".join([
        "# Week 27 hand-off", "", "Not legal advice. Assignments are not evidence of completion.", "",
        "The [plan](../Fas6Sema27.md) covers privacy (2), disclosure (3), fairness (4), dangerous requests (5), "
        "provider terms (6) and the checklist (7). Activity 8 updated every row with the week's evidence. The table shows what each row says "
        "now: what is still missing, and not what week 27 received.", "",
        "[Week 25](../../semana-25/systems/legacybridge.json) assigned ten register rows directly. Article 53, GOVERN "
        "and the CCPA assessment were prose referrals, not changes in applicability. Use harmless placeholders only for CBRN.", "",
        "[Week 26](../../semana-26/assessments/legacybridge.json) named two treatments directly. The other four come from "
        "the [bias and privacy hand-off](../../semana-26/README.md#hand-off-to-weeks-27-and-28). "
        "A.5.4 and A.8.2 are also in the [statement](../../semana-26/results/statement_of_applicability.md). "
        "A.10.2 still needs the client contract. No supplier review can sign it for the client.", "",
        markdown_table("Kind | ID | Harm and treatment or gap | Activity", rows), "",
        "[AWS baseline](../../semana-26/results/live_aws.md): PR #521 fixed the order view, response language and "
        "reorder list. PR #523 recorded all three as closed on AWS. This was not a paired fairness test or a Google Cloud run.", "",
    ])


def render(data):
    if defects(data):
        raise ValueError("invalid hand-off")
    return content(data), []


def main():
    return run(None, FILE, PAGE, render)


if __name__ == "__main__":
    raise SystemExit(main())
