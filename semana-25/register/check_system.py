"""Check one system's assessment: a verdict for every entry of the register, and evidence for every claim. Offline.

    python semana-25/register/check_system.py                    # LegacyBridge
    python semana-25/register/check_system.py --file other.json

The register says what a law asks; the assessment says how one system stands before it. The texts end up in public pages, so
they follow the register's rules.
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Collection
from pathlib import Path
from typing import Any

from check_register import HERE, ROOT, UNSAFE, Entry, is_plain, is_prose, load, shape_defects
from jsonschema import Draft202012Validator, FormatChecker

RISKS = "nist-genai-"
SCALE = ("low", "medium", "high")
GRID = {"high": ("medium", "high", "high"), "medium": ("low", "medium", "high"), "low": ("low", "low", "medium")}
LEGACYBRIDGE = HERE.parent / "systems" / "legacybridge.json"
SCHEMA = Draft202012Validator(json.loads((HERE / "system_schema.json").read_text(encoding="utf-8")), format_checker=FormatChecker())


def _text_defect(entry: Entry) -> str | None:
    evidence = entry.get("evidence", [])
    prose = [entry["reason"], *(item["shows"] for item in evidence), *filter(None, [entry.get("missing"), entry.get("risk", {}).get("why")])]
    return None if all(map(is_prose, prose)) and all(is_plain(item["path"]) for item in evidence) else UNSAFE


def _coverage_defect(entry: Entry) -> str | None:
    """Whether the coverage agrees with the evidence, what is missing and the next step."""
    if entry["verdict"] != "applies":
        return None
    coverage, evidence = entry["coverage"], entry["evidence"]
    if (coverage == "gap") == bool(evidence):
        return "gap has no evidence" if evidence else f"{coverage} needs evidence"
    pending = bool(entry["missing"]), entry["next"] != "none"
    if coverage == "covered":
        return "covered, so nothing is missing and there is no next step" if any(pending) else None
    return None if all(pending) else f"{coverage} needs what is missing and a next step"


def level(risk: dict[str, str]) -> str:
    """The cell of the lab's grid of likelihood by impact (ADR 0022)."""
    return GRID[risk["likelihood"]][SCALE.index(risk["impact"])]


def _risk_defect(name: str, entry: Entry) -> str | None:
    expected = name.startswith(RISKS) and entry["verdict"] == "applies"
    if expected == ("risk" in entry):
        return None
    return "a NIST risk needs its likelihood and impact" if expected else "only a NIST risk has a likelihood and an impact"


def file_defect(name: str, root: Path) -> str | None:
    path = Path(name)
    outside = path.is_absolute() or ".." in path.parts
    return f"not a file of the repository: {path}" if outside or not (root / path).is_file() else None


def _evidence_defect(entry: Entry, root: Path) -> str | None:
    return next((reason for item in entry.get("evidence", []) if (reason := file_defect(item["path"], root))), None)


def defects(system: Any, ids: Collection[str], root: Path) -> list[str]:
    if found := shape_defects(SCHEMA, system):
        return found
    entries = system["entries"]
    found = [f"{name}: no verdict" for name in ids if name not in entries]
    found += [f"{name}: not in the register" for name in entries if name not in ids]
    for name, entry in entries.items():
        reasons = _text_defect(entry), _coverage_defect(entry), _risk_defect(name, entry), _evidence_defect(entry, root)
        found += [f"{name}: {reason}" for reason in reasons if reason]
    return found


def register_ids(folder: Path) -> list[str]:
    return [entry["id"] for entries in load(folder).values() for entry in entries]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a system's assessment against the register.")
    parser.add_argument("--file", type=Path, default=LEGACYBRIDGE, help="the assessment")
    system = json.loads(parser.parse_args(argv).file.read_text(encoding="utf-8"))
    found = defects(system, register_ids(HERE), ROOT)
    print("\n".join(found) or f"{system['name']}: {len(system['entries'])} verdicts checked")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
