"""Check the clause index of the ISO standards, references.json. Offline.

    python semana-26/toolkit/check_references.py

The standards are sold, so the index holds clause numbers and a topic in our own words, with what confirms each number. The
topics end up in public pages: they follow the rules of week 25's register, and a length that leaves no room for a copy.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

HERE = Path(__file__).absolute().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "semana-25" / "register"))

from check_register import UNSAFE, is_prose, shape_defects  # noqa: E402
from jsonschema import Draft202012Validator, FormatChecker  # noqa: E402

INDEX = HERE / "references.json"
SCHEMA = Draft202012Validator(json.loads((HERE / "references_schema.json").read_text(encoding="utf-8")), format_checker=FormatChecker())
HOSTS = {"preview": "cdn.standards.iteh.ai", "crosswalk": "airc.nist.gov"}
AIMS, CONTROLS = "ISO/IEC 42001:2023", 38


def _no_repeats(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """JSON keeps the last of two equal keys and says nothing."""
    if repeated := [key for key, count in Counter(key for key, _ in pairs).items() if count > 1]:
        raise ValueError(f"written twice: {', '.join(repeated)}")
    return dict(pairs)


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_repeats)


def _group_defects(standard: str, group: dict[str, Any]) -> list[str]:
    basis, url = group["basis"], group["source_url"]
    found = [f"{standard} {number}: {UNSAFE}" for number, topic in group["clauses"].items() if not is_prose(topic)]
    if urlsplit(url).hostname != HOSTS[basis]:
        found.append(f"{standard}: not a {basis} source: {url}")
    return found


def _standard_defects(standard: str, groups: list[dict[str, Any]]) -> list[str]:
    found = [defect for group in groups for defect in _group_defects(standard, group)]
    numbers = Counter(number for group in groups for number in group["clauses"])
    found += [f"{standard} {number}: repeated" for number, count in numbers.items() if count > 1]
    controls = sum(number.startswith("A.") for number in numbers)
    if standard == AIMS and controls != CONTROLS:
        found.append(f"{standard}: {controls} controls, and Annex A has {CONTROLS}")
    return found


def defects(index: Any) -> list[str]:
    """Every defect of the shape or, when the shape is right, the ones between fields."""
    return shape_defects(SCHEMA, index) or [defect for standard, groups in index.items() for defect in _standard_defects(standard, groups)]


def known(index: dict[str, Any]) -> set[str]:
    """The references that a page may cite, for example "ISO/IEC 42001:2023 6.1.4"."""
    return {f"{standard} {number}" for standard, groups in index.items() for group in groups for number in group["clauses"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the clause index of the ISO standards.")
    parser.add_argument("--file", type=Path, default=INDEX, help="the index")
    index = load(parser.parse_args(argv).file)
    found = defects(index)
    print("\n".join(found) or f"{len(known(index))} clauses checked")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
