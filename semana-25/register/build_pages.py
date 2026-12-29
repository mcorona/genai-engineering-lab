"""Fill the tables of the results pages from the register and LegacyBridge's assessment, or check them. Offline.

    python semana-25/register/build_pages.py            # fail if a page is out of date
    python semana-25/register/build_pages.py --write    # write the tables

Only the text between the two markers changes; the rest of each page is written by hand.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import check_register
import check_system
from check_register import HERE, ROOT, Entry, load

PAGES = {"eu": "eu_ai_act.md", "nist": "nist.md", "us": "us_laws.md"}
CLASSIFICATION, CROSSWALK = "legacybridge_classification.md", "evidence_crosswalk.md"
START, END = "<!-- register:start -->", "<!-- register:end -->"
STATUS = {"in_force": ("In force", " since "), "scheduled": ("Scheduled", ": "), "proposed": ("Proposed", ": "), "voluntary": ("Voluntary", "")}
VERDICTS = {"applies": "Applies today", "conditional": "Would apply if the use changed", "does_not_apply": "Does not apply"}
REGIMES = {"eu": "EU AI Act", "nist": "NIST", "us": "U.S. laws"}
Register = dict[str, list[Entry]]


def markdown_table(head: str, rows: list[tuple[str, ...]]) -> str:
    return "\n".join([f"| {head} |", "|---" * (head.count("|") + 1) + "|", *(f"| {' | '.join(row)} |" for row in rows)])


def _rule(entry: Entry) -> str:
    return f"[{entry['regime']}, {entry['section']}]({entry['source_url']})"


def _status(entry: Entry) -> str:
    name, joint = STATUS[entry["status"]]
    dated = f"{name}{joint}{entry['effective_date']}" if entry["effective_date"] else name
    return dated + ", challenged" * entry["challenged"] + ", **unverified**" * (not entry["verified"])


def table(entries: list[Entry]) -> str:
    return markdown_table("Rule | Who | When it applies | What it asks | Status", [
        (_rule(e), ", ".join(e["roles"]).replace("gpai_provider", "GPAI provider"), e["trigger"], e["obligation"], _status(e))
        for e in entries])


def _risk_levels(register: Register, system: dict[str, Any]) -> list[str]:
    """The NIST risks, from the highest level to the lowest; in the register's order within a level."""
    found = [(e, risk) for entries in register.values() for e in entries if (risk := system["entries"][e["id"]].get("risk"))]
    found.sort(key=lambda pair: -check_system.SCALE.index(check_system.level(pair[1])))
    rows = [(f"[{e['trigger'].split(':')[0]}]({e['source_url']})", check_system.level(risk).replace("high", "**high**"),
             risk["likelihood"], risk["impact"], risk["why"]) for e, risk in found]
    return ["### The twelve NIST risks, by level\n\n" + markdown_table("Risk | Level | Likelihood | Impact | Why", rows)] if rows else []


def classification(register: Register, system: dict[str, Any]) -> str:
    """One table per verdict, in the register's order, and the levels of the NIST risks."""
    blocks = []
    for verdict, title in VERDICTS.items():
        rows = [(_rule(e), found["reason"], e["obligation"], _status(e)) for entries in register.values() for e in entries
                if (found := system["entries"][e["id"]])["verdict"] == verdict]
        if rows:
            blocks.append(f"### {title} ({len(rows)})\n\n" + markdown_table("Rule | Why | What it asks | Status", rows))
    return "\n\n".join(blocks + _risk_levels(register, system))


def coverage_cells(found: Entry) -> tuple[str, ...]:
    """How something that applies is covered: the coverage, its evidence, what is missing and who works on it next."""
    proofs = "<br>".join(f"[{item['path']}](../../{item['path']}): {item['shows']}" for item in found["evidence"])
    coverage = "**gap**" if found["coverage"] == "gap" else found["coverage"]
    return coverage, proofs or "–", found["missing"] or "–", found["next"].replace("none", "–")


def coverage_totals(entries: Iterable[Entry]) -> str:
    count = Counter(entry.get("coverage") for entry in entries)
    return f"{count['covered']} covered, {count['partial']} partial, {count['gap']} gap{'' if count['gap'] == 1 else 's'}"


def crosswalk(register: Register, system: dict[str, Any]) -> str:
    """One table per regime, with only what applies today."""
    blocks = []
    for regime, entries in register.items():
        found = [(e, system["entries"][e["id"]]) for e in entries]
        rows = [(_rule(e), e["obligation"], *coverage_cells(item)) for e, item in found if item["verdict"] == "applies"]
        if rows:
            blocks.append(f"### {REGIMES[regime]}: {coverage_totals(item for _, item in found)}\n\n"
                          + markdown_table("Rule | What it asks | Coverage | Evidence | Missing | Next", rows))
    return "\n\n".join(blocks)


def fill(page: str, content: str) -> str:
    before, start, rest = page.partition(START)
    _, end, after = rest.partition(END)
    if not (start and end) or START in rest or END in before + after:
        raise ValueError("the page needs one pair of markers, in order")
    return f"{before}{START}\n\n{content}\n\n{END}{after}"


def update(path: Path, built: str, write: bool) -> list[str]:
    """Write a generated file, or say that it is out of date."""
    if write:
        path.write_text(built, encoding="utf-8")
    elif built != path.read_text(encoding="utf-8"):
        return [f"{path.name} is out of date: run again with --write"]
    return []


def update_page(path: Path, content: str, write: bool) -> list[str]:
    """The same for a page that is only generated between its markers."""
    return update(path, fill(path.read_text(encoding="utf-8"), content), write)


def contents(register: Register, system: dict[str, Any]) -> dict[str, str]:
    """What goes between the markers of each page."""
    return {PAGES[regime]: table(entries) for regime, entries in register.items()} | {
        CLASSIFICATION: classification(register, system), CROSSWALK: crosswalk(register, system)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the tables of the results pages.")
    parser.add_argument("--week", type=Path, default=HERE.parent, help="the folder with register/, systems/ and results/")
    parser.add_argument("--write", action="store_true", help="write the pages")
    args = parser.parse_args(argv)
    folder = args.week / "register"
    system = json.loads((args.week / "systems" / "legacybridge.json").read_text(encoding="utf-8"))
    found = check_register.defects(folder) or check_system.defects(system, check_system.register_ids(folder), ROOT)
    for name, content in ({} if found else contents(load(folder), system)).items():
        found += update_page(args.week / "results" / name, content, args.write)
    print("\n".join(found) or "pages up to date")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
