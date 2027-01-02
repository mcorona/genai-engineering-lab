"""Check the map of the exam's competencies and fill its page, or check that the page is up to date. Offline.

    python semana-28/exam/build_exam_map.py            # fail on a defect, or if the page is out of date
    python semana-28/exam/build_exam_map.py --write    # write the page

One verdict per competency, with the shape and the rules of week 25's verdicts, and the clauses of ISO/IEC 42001 that it uses.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).absolute().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "semana-26" / "toolkit"), str(ROOT / "semana-25" / "register")]

import check_system  # noqa: E402
from build_assessment import build  # noqa: E402
from build_pages import coverage_cells, coverage_totals, markdown_table  # noqa: E402
from check_assessment import topics  # noqa: E402
from check_references import AIMS, load, shape_defects  # noqa: E402, F401  (load: for the tests)
from jsonschema import Draft202012Validator  # noqa: E402

FILE = HERE / "map.json"
PAGE = HERE.parent / "results" / "exam_map.md"
COVERAGES = ("covered", "partial", "gap")
# What the exam adds to a verdict. Week 25's schema checks the rest of the file.
EXAM = Draft202012Validator({
    "type": "object",
    "required": ["domains", "clauses", "entries"],
    "properties": {
        "domains": {"type": "array", "items": {
            "type": "object",
            "additionalProperties": False,
            "required": ["name", "questions", "competencies"],
            "properties": {
                "name": {"type": "string", "pattern": "^[A-Za-z ,]+$"},
                "questions": {"type": "integer", "minimum": 1},
                "competencies": {"type": "integer", "minimum": 1},
            },
        }},
        "clauses": {"type": "object", "additionalProperties": {"type": "array", "minItems": 1, "uniqueItems": True}},
        "entries": {"type": "object", "additionalProperties": {"type": "object", "required": ["coverage"]}},
    },
})
ExamMap = dict[str, Any]


def competencies(number: int, domain: dict[str, Any]) -> list[str]:
    """The numbers of the competencies of a domain, such as 3.9."""
    return [f"{number}.{place}" for place in range(1, domain["competencies"] + 1)]


def _clause_defects(clauses: dict[str, list[str]], names: list[str]) -> list[str]:
    known = topics(AIMS)
    found = [f"{name}: not a competency of the exam" for name in clauses if name not in names]
    return found + [f"{name}: not in the standard's index: {clause}" for name, cited in clauses.items() for clause in cited if clause not in known]


def defects(data: Any) -> list[str]:
    if found := shape_defects(EXAM, data):
        return found
    names = [name for number, domain in enumerate(data["domains"], 1) for name in competencies(number, domain)]
    verdicts = {key: value for key, value in data.items() if key not in ("domains", "clauses")}
    return check_system.defects(verdicts, names, ROOT) or _clause_defects(data["clauses"], names)


def _totals(entries: list[dict[str, Any]]) -> list[int]:
    count = Counter(entry["coverage"] for entry in entries)
    return [len(entries), *(count[coverage] for coverage in COVERAGES)]


def _row(name: str, data: ExamMap) -> tuple[str, ...]:
    entry = data["entries"][name]
    return f"{name} {entry['reason']}", ", ".join(data["clauses"].get(name, [])) or "–", *coverage_cells(entry)[:3]


def content(data: ExamMap) -> str:
    domains = [(f"{number}. {domain['name']}", domain["questions"], competencies(number, domain)) for number, domain in enumerate(data["domains"], 1)]
    found = {title: [data["entries"][name] for name in names] for title, _, names in domains}
    rows = [(title, str(questions), *map(str, _totals(found[title]))) for title, questions, _ in domains]
    everything = [sum(questions for _, questions, _ in domains), *_totals([entry for entries in found.values() for entry in entries])]
    summary = markdown_table("Domain | Questions | Competencies | Covered | Partial | Gap",
                             [*rows, ("**All**", *(f"**{total}**" for total in everything))])
    return "\n\n".join([summary, *(
        f"### {title}: {coverage_totals(found[title])}\n\n"
        + markdown_table("Competency | Clauses | Status | What the lab can show | Missing", [_row(name, data) for name in names])
        for title, _, names in domains)])


def main(argv: list[str] | None = None) -> int:
    return build(argv, FILE, PAGE, defects, content)


if __name__ == "__main__":
    raise SystemExit(main())
