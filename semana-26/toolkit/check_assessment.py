"""Check an impact assessment: complete, with a file behind each claim, and safe to publish. Offline.

    python semana-26/toolkit/check_assessment.py                    # LegacyBridge
    python semana-26/toolkit/check_assessment.py --file other.json
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from check_references import HERE, INDEX, ROOT, UNSAFE, is_prose, load, shape_defects
from check_register import HERE as REGISTER
from check_register import is_plain
from check_system import SCALE, file_defect, level, register_ids
from jsonschema import Draft202012Validator, FormatChecker

LEGACYBRIDGE = HERE.parent / "assessments" / "legacybridge.json"
SCHEMA = Draft202012Validator(json.loads((HERE / "assessment_schema.json").read_text(encoding="utf-8")), format_checker=FormatChecker())
METHOD = "ISO/IEC 42005:2025"
DESCRIBED = ("6.2", "6.3", "6.4", "6.5", "6.6")
SOURCES = ("intended_use", "failure", "misuse")
PROSE = ("says", "missing", "who", "why", "action")


def topics(standard: str = METHOD) -> dict[str, str]:
    """The clauses of a standard and their topics, from the index."""
    return {number: topic for group in load(INDEX)[standard] for number, topic in group["clauses"].items()}


def description_clauses() -> list[str]:
    return [number for number in topics() if number.startswith(DESCRIBED)]


def _items(data: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Everything with a text or a file: the claims, the parties, the benefits, the harms, their treatment and the decision."""
    for claims in data["description"].values():
        yield from claims
    for part in ("parties", "benefits", "harms"):
        yield from data[part]
    yield from (harm["treatment"] for harm in data["harms"])
    yield data["decision"]


def _content_defects(data: dict[str, Any]) -> list[str]:
    items = list(_items(data))
    texts = [item[field] for item in items for field in PROSE if field in item]
    files = dict.fromkeys(path for item in items for path in item.get("evidence", []))
    found = [f"{UNSAFE}: {text}" for text in texts if not is_prose(text)]
    return found + [reason for path in files if (reason := None if is_plain(path) else UNSAFE) or (reason := file_defect(path, ROOT))]


def _description_defects(data: dict[str, Any]) -> list[str]:
    expected = description_clauses()
    found = [f"{clause}: not described" for clause in expected if clause not in data["description"]]
    return found + [f"{clause}: not a clause of the description" for clause in data["description"] if clause not in expected]


def _party_defects(data: dict[str, Any]) -> list[str]:
    parties = [party["id"] for party in data["parties"]]
    affected = dict.fromkeys(item["party"] for part in ("benefits", "harms") for item in data[part])
    ids = Counter(parties) + Counter(harm["id"] for harm in data["harms"])
    found = [f"{name}: repeated id" for name, count in ids.items() if count > 1]
    found += [f"{party}: no benefit and no harm" for party in parties if party not in affected]
    return found + [f"{party}: not in the list of parties" for party in affected if party not in parties]


def _harm_defects(data: dict[str, Any]) -> list[str]:
    register = register_ids(REGISTER)
    found = [f"{harm['id']}: not in the register: {name}" for harm in data["harms"] for name in harm["register"] if name not in register]
    considered = {harm["source"] for harm in data["harms"]}
    return found + [f"no harm from {source}" for source in SOURCES if source not in considered]


def _treatment_defect(harm: dict[str, Any]) -> str | None:
    option, left = harm["treatment"]["option"], harm["treatment"]["left"]
    changes = [SCALE.index(left[side]) - SCALE.index(harm[side]) for side in ("likelihood", "impact")]
    if max(changes) > 0:
        return "what is left is worse than today"
    if option == "accept":
        if level(harm) == "high":
            return "a high harm cannot just be accepted"
        return "to accept changes nothing" if any(changes) else None
    must_lower = option in ("reduce", "avoid") and harm["likelihood"] != "low"
    return f"to {option} must lower the likelihood or the impact" if must_lower and not any(changes) else None


def _decision_defects(data: dict[str, Any]) -> list[str]:
    found = [f"{harm['id']}: {reason}" for harm in data["harms"] if (reason := _treatment_defect(harm))]
    accepted = data["decision"]["accepts"]
    high = [harm["id"] for harm in data["harms"] if level(harm["treatment"]["left"]) == "high"]
    found += [f"{name}: it stays high and the decision does not name it" for name in high if name not in accepted]
    found += ["the decision is signed before the assessment"] * (data["decision"].get("signed_on", data["assessed_on"]) < data["assessed_on"])
    return found + [f"{name}: the decision names it and it does not stay high" for name in accepted if name not in high]


def defects(data: Any) -> list[str]:
    """Every defect of the shape or, when the shape is right, the ones between fields."""
    checks = _content_defects, _description_defects, _party_defects, _harm_defects, _decision_defects
    return shape_defects(SCHEMA, data) or [defect for check in checks for defect in check(data)]


def _count(items: list[Any], one: str, many: str) -> str:
    return f"{len(items)} {one if len(items) == 1 else many}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check an impact assessment.")
    parser.add_argument("--file", type=Path, default=LEGACYBRIDGE, help="the assessment")
    data = load(parser.parse_args(argv).file)
    if found := defects(data):
        print("\n".join(found))
        return 1
    parties, harms = _count(data["parties"], "party", "parties"), _count(data["harms"], "harm", "harms")
    print(f"{data['name']}: {parties}, {harms} and {_count(data['benefits'], 'benefit', 'benefits')} checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
