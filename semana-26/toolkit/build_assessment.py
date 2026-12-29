"""Fill the page of an impact assessment from its data, or check it. Offline.

    python semana-26/toolkit/build_assessment.py            # LegacyBridge: fail if the page is out of date
    python semana-26/toolkit/build_assessment.py --write    # write it
    python semana-26/toolkit/build_assessment.py --file clients/one.json --write    # its page is clients/one.md

Only the text between the two markers changes; the rest of the page is written by hand.
"""
from __future__ import annotations

import argparse
import os
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import check_assessment
from check_references import HERE, ROOT, load
from build_pages import END, START, fill, markdown_table, update_page  # noqa: F401  (END, START and fill: for the tests)
from check_system import SCALE, level

PAGE = HERE.parent / "results" / "impact_assessment.md"
SOURCES = {"intended_use": "Intended use", "failure": "Failure", "misuse": "Misuse"}
Assessment = dict[str, Any]


def _links(paths: Iterable[str]) -> str:
    return ", ".join(f"[{path}](../../{path})" for path in paths)


def _claim(claim: dict[str, Any]) -> str:
    return f"- **Missing:** {claim['missing']}" if "missing" in claim else f"- {claim['says']} ({_links(claim['evidence'])})"


def _description(data: Assessment) -> list[str]:
    topics = check_assessment.topics()
    return [f"### {topics[clause]} ({clause})\n\n" + "\n".join(map(_claim, data["description"][clause]))
            for clause in check_assessment.description_clauses()]


def _parties(data: Assessment) -> str:
    groups = [(title, "; ".join(party["who"] for party in data["parties"] if party["relation"] == relation))
              for relation, title in (("direct", "Directly"), ("other", "Others"))]
    return "### Who is affected\n\n" + "\n".join(f"- **{title}:** {who}." for title, who in groups if who)


def _benefits(data: Assessment, who: dict[str, str]) -> str:
    rows = [(who[item["party"]], item["says"], _links(item["evidence"]) or "–", item.get("missing", "–")) for item in data["benefits"]]
    return f"### Benefits ({len(rows)})\n\n" + markdown_table("Who | Benefit | What shows it | What was not measured", rows)


def _level(risk: dict[str, str]) -> str:
    return level(risk).replace("high", "**high**")


def _rating(harm: dict[str, Any]) -> tuple[str, ...]:
    rules = ", ".join(harm["register"]) or "–"
    why = f"{harm['why']} ({_links(harm['evidence'])})"
    return _level(harm), harm["likelihood"], harm["impact"], why, rules


def _ranked(harms: list[dict[str, Any]], rated: Callable[[dict[str, Any]], str]) -> tuple[list[dict[str, Any]], str]:
    """The harms from the highest level to the lowest, in the assessment's order within a level, and how many of each."""
    count = Counter(map(rated, harms))
    return sorted(harms, key=lambda harm: -SCALE.index(rated(harm))), ", ".join(f"{count[name]} {name}" for name in reversed(SCALE))


def _harms(data: Assessment, who: dict[str, str]) -> str:
    harms, totals = _ranked(data["harms"], level)
    rows = [(who[harm["party"]], harm["says"], SOURCES[harm["source"]], *_rating(harm)) for harm in harms]
    head = "Who | What could go wrong | Where it comes from | Level | Likelihood | Impact | Why | Rules"
    return f"### Harms ({len(rows)}): {totals}\n\n" + markdown_table(head, rows)


def _treatment(data: Assessment) -> str:
    harms, totals = _ranked(data["harms"], lambda harm: level(harm["treatment"]["left"]))
    rows = [(harm["says"], _level(harm), plan["option"].capitalize(), plan["action"], plan["owner"].capitalize(), plan["when"].capitalize(),
             _level(plan["left"])) for harm in harms if (plan := harm["treatment"])]
    head = "What could go wrong | Today | What to do | How | Who | When | What would be left"
    return f"### Treatment ({len(rows)}): what would be left is {totals}\n\n" + markdown_table(head, rows)


def _decision(data: Assessment) -> str:
    decision = data["decision"]
    signed = decision["status"] == "signed"
    title = f"signed by {decision['signed_by']} on {decision['signed_on']}" if signed else "proposed, not signed"
    kept = [f"- {harm['says']}" for harm in data["harms"] if harm["id"] in decision["accepts"]]
    names = ["Harms that would stay high, which whoever signs has to accept by name:", "\n".join(kept)] if kept else []
    return "\n\n".join([f"### Decision: {title}", decision["says"], *names])


def content(data: Assessment) -> str:
    who = {party["id"]: party["who"] for party in data["parties"]}
    title = f"**System:** {data['name']}. **Assessed on:** {data['assessed_on']}."
    return "\n\n".join([title, *_description(data), _parties(data), _benefits(data, who), _harms(data, who), _treatment(data), _decision(data)])


def _linked_from(page: Path, text: str) -> str:
    """The links start two folders below the root; here they start from the folder of the page."""
    return text.replace("](../../", f"]({os.path.relpath(ROOT, page.absolute().parent)}/")


def build(argv: list[str] | None, file: Path, page: Path, check: Callable[[Any], list[str]], built: Callable[[Any], str]) -> int:
    """The command that checks some data and writes its page, or checks that the page is up to date."""
    parser = argparse.ArgumentParser(description="Check the data and build its page.")
    parser.add_argument("--file", type=Path, default=file, help=f"the data; by default, {file.name}")
    parser.add_argument("--page", type=Path, help="its page; by default, the one beside the file with the same name")
    parser.add_argument("--write", action="store_true", help="write the page")
    args = parser.parse_args(argv)
    data = load(args.file)
    path = args.page or (page if args.file.absolute() == file else args.file.with_suffix(".md"))
    found = check(data) or update_page(path, _linked_from(path, built(data)), args.write)
    print("\n".join(found) or f"{path.name} is up to date")
    return 1 if found else 0


def main(argv: list[str] | None = None) -> int:
    return build(argv, check_assessment.LEGACYBRIDGE, PAGE, check_assessment.defects, content)


if __name__ == "__main__":
    raise SystemExit(main())
