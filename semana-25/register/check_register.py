"""Check the register of obligations: eu.json, nist.json and us.json of this folder. Offline.

    python semana-25/register/check_register.py            # shape, sources, dates and evidence
    python semana-25/register/check_register.py --fresh    # the same, and nothing is past its review date

The entries' text ends up in public pages, so markup, links in prose and any character outside plain
English are refused, not cleaned.
"""
from __future__ import annotations

import argparse
import json
import string
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).absolute().parent
ROOT = HERE.parents[1]
REGIMES = ("eu", "nist", "us")
OFFICIAL = (".europa.eu", ".gov")
REVIEW_DAYS, REVIEW_DAYS_MOVING = 180, 90
PROSE = ("regime", "section", "trigger", "obligation")
PLAIN = set(string.ascii_letters + string.digits + string.punctuation + " §") - set("<>|[]@`\\")
Entry = dict[str, Any]

SCHEMA = Draft202012Validator(json.loads((HERE / "schema.json").read_text(encoding="utf-8")), format_checker=FormatChecker())


def _shape_defects(entry: Any) -> list[str]:
    return [f"{error.json_path}: {error.message}" for error in SCHEMA.iter_errors(entry)]


def _text_defect(entry: Entry) -> str | None:
    """An allowed set, because no list of invisible characters is complete. GitHub turns a bare address into a link."""
    texts = [*(value for value in entry.values() if isinstance(value, str)), *entry["evidence"]]
    clean = all(text.strip() and set(text) <= PLAIN for text in texts)
    linked = any(mark in entry[field].lower() for field in PROSE for mark in ("://", "www.", "&#"))
    return None if clean and not linked else "empty text, markup, a link or a character outside plain English"


def _source_defect(entry: Entry) -> str | None:
    official = (urlsplit(entry["source_url"]).hostname or "").endswith(OFFICIAL)
    return "verified needs an official source" if entry["verified"] and not official else None


def _status_defect(entry: Entry) -> str | None:
    """Whether the status agrees with the effective date, on the day the source was read."""
    status, effective = entry["status"], entry["effective_date"]
    if status == "voluntary":
        return "voluntary has no effective date" if effective else None
    if status == "proposed":
        return None
    if effective is None:
        return f"{status} needs an effective date"
    applied = effective <= entry["read_on"]
    if status == "in_force":
        return None if applied else "in force, but its date is after the day it was read"
    return "scheduled, but its date is not after the day it was read" if applied else None


def _review_defect(entry: Entry) -> str | None:
    moving = entry["challenged"] or entry["status"] in ("scheduled", "proposed")
    days = REVIEW_DAYS_MOVING if moving else REVIEW_DAYS
    wait = date.fromisoformat(entry["review_by"]) - date.fromisoformat(entry["read_on"])
    in_time = timedelta(0) < wait <= timedelta(days)
    return None if in_time else f"the review must come 1 to {days} days after the reading"


def _evidence_defect(entry: Entry, root: Path) -> str | None:
    coverage, evidence = entry["coverage"], entry["evidence"]
    if (coverage in ("covered", "partial")) != bool(evidence):
        return f"{coverage} has no evidence" if evidence else f"{coverage} needs evidence"
    for path in evidence:
        if Path(path).is_absolute() or ".." in Path(path).parts or not (root / path).is_file():
            return f"not a file of the repository: {path}"
    return None


def _entry_defects(entry: Any, regime: str, root: Path) -> list[str]:
    """Every defect of the shape or, when the shape is right, the ones between fields."""
    if found := _shape_defects(entry):
        return found
    prefix = None if entry["id"].startswith(f"{regime}-") else f"the id does not start with {regime}-"
    return list(filter(None, (prefix, _text_defect(entry), _source_defect(entry), _status_defect(entry), _review_defect(entry),
                              _evidence_defect(entry, root))))


def load(folder: Path) -> dict[str, Any]:
    return {regime: json.loads((folder / f"{regime}.json").read_text(encoding="utf-8")) for regime in REGIMES}


def _name(entry: Any) -> str:
    return str(entry.get("id", "entry without id")) if isinstance(entry, dict) else "entry that is not an object"


def defects(folder: Path, root: Path) -> list[str]:
    files = load(folder)
    if wrong := [f"{regime}.json: it is not a list of entries" for regime, entries in files.items() if not isinstance(entries, list)]:
        return wrong
    found = [f"{_name(entry)}: {reason}" for regime, entries in files.items() for entry in entries
             for reason in _entry_defects(entry, regime, root)]
    ids = Counter(_name(entry) for entries in files.values() for entry in entries)
    return found + [f"{name}: repeated id" for name, count in ids.items() if count > 1]


def _stale_reason(entry: Entry, today: str) -> str | None:
    """ISO dates compare as text."""
    if entry["read_on"] > today:
        return f"read on a future date, {entry['read_on']}"
    if entry["review_by"] < today:
        return f"its review was due on {entry['review_by']}"
    if entry["status"] == "scheduled" and entry["effective_date"] <= today:
        return f"scheduled, but it applies since {entry['effective_date']}"
    return None


def stale(entries: list[Entry], today: date) -> list[str]:
    return [f"{entry['id']}: {reason}" for entry in entries if (reason := _stale_reason(entry, today.isoformat()))]


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the register of obligations.")
    parser.add_argument("--folder", type=Path, default=HERE, help="the folder with the three files")
    parser.add_argument("--fresh", action="store_true", help="also fail on an entry past its review date")
    args = parser.parse_args(argv)
    found = defects(args.folder, ROOT)
    entries = [] if found else [entry for group in load(args.folder).values() for entry in group]
    if args.fresh:
        found += stale(entries, today or date.today())
    if found:
        print("\n".join(found))
        return 1
    print(f"{len(entries)} {'entry' if len(entries) == 1 else 'entries'} checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
