"""Check the statement of applicability of ISO/IEC 42001 and fill its page, or check that the page is up to date. Offline.

    python semana-26/toolkit/build_controls.py            # fail on a defect, or if the page is out of date
    python semana-26/toolkit/build_controls.py --write    # write the page

One verdict per control of Annex A and per clause from 4 to 10, with the shape and the rules of week 25's verdicts.
"""
from __future__ import annotations

from typing import Any

import check_assessment
import check_system
from build_assessment import build
from build_pages import END, START, VERDICTS, coverage_cells, coverage_totals, markdown_table  # noqa: F401  (END and START: for the tests)
from check_references import AIMS, HERE, ROOT, shape_defects
from check_register import HERE as REGISTER
from jsonschema import Draft202012Validator

FILE = HERE.parent / "assessments" / "controls.json"
PAGE = HERE.parent / "results" / "statement_of_applicability.md"
NO_COVERAGE = ("–", "–", "–")
# The links from a control to the entries of week 25's register. Week 25's schema checks the rest of the file.
LINKS = Draft202012Validator({
    "type": "object",
    "required": ["register"],
    "properties": {"register": {
        "type": "object",
        "additionalProperties": {"type": "array", "minItems": 1, "uniqueItems": True, "items": {"type": "string"}},
    }},
})
Statement = dict[str, Any]


def asked() -> dict[str, str]:
    """The clauses and controls of ISO/IEC 42001 and their topics."""
    return check_assessment.topics(AIMS)


def _is_control(number: str) -> bool:
    return number.startswith("A.")


def _link_defects(links: dict[str, list[str]], entries: dict[str, Any]) -> list[str]:
    controls = {number for number in asked() if _is_control(number) and entries[number]["verdict"] == "applies"}
    rules = check_system.register_ids(REGISTER)
    found = [f"{number}: not a control that applies" for number in links if number not in controls]
    return found + [f"{number}: not in the register: {rule}" for number, names in links.items() for rule in names if rule not in rules]


def defects(data: Any) -> list[str]:
    if found := shape_defects(LINKS, data):
        return found
    verdicts = {key: value for key, value in data.items() if key != "register"}
    return check_system.defects(verdicts, asked(), ROOT) or _link_defects(data["register"], data["entries"])


def _row(number: str, topic: str, entry: dict[str, Any]) -> tuple[str, ...]:
    verdict = entry["verdict"]
    cells = coverage_cells(entry) if verdict == "applies" else (VERDICTS[verdict].lower(), *NO_COVERAGE)
    return f"{number} {topic}", entry["reason"], *cells


def _block(title: str, head: str, entries: list[dict[str, Any]], rows: list[tuple[str, ...]]) -> str:
    return f"### {title} ({len(rows)}): {coverage_totals(entries)}\n\n" + markdown_table(head, rows)


def content(data: Statement) -> str:
    topics, entries = asked(), data["entries"]
    controls = [number for number in topics if _is_control(number)]
    clauses = [number for number in topics if not _is_control(number)]
    return "\n\n".join([
        _block("The controls of Annex A", "Control | Why it applies, or not | Coverage | What covers it | Missing | Next | Rules",
               [entries[number] for number in controls],
               [(*_row(number, topics[number], entries[number]), ", ".join(data["register"].get(number, [])) or "–") for number in controls]),
        _block("The management system, clauses 4 to 10", "Clause | Why it matters | Coverage | What covers it | Missing | Next",
               [entries[number] for number in clauses], [_row(number, topics[number], entries[number]) for number in clauses]),
    ])


def main(argv: list[str] | None = None) -> int:
    return build(argv, FILE, PAGE, defects, content)


if __name__ == "__main__":
    raise SystemExit(main())
