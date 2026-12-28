"""Fill the table of obligations of each results page from the register, or check that it is up to date. Offline.

    python semana-25/register/build_pages.py            # fail if a page is out of date
    python semana-25/register/build_pages.py --write    # write the tables

Only the text between the two markers changes; the rest of each page is written by hand.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from check_register import HERE, ROOT, Entry, defects, load

PAGES = {"eu": "eu_ai_act.md", "nist": "nist.md", "us": "us_laws.md"}
START, END = "<!-- register:start -->", "<!-- register:end -->"
HEAD = "| Rule | Who | When it applies | What it asks | Status |\n|---|---|---|---|---|"
STATUS = {"in_force": ("In force", " since "), "scheduled": ("Scheduled", ": "), "proposed": ("Proposed", ": "), "voluntary": ("Voluntary", "")}


def _status(entry: Entry) -> str:
    name, joint = STATUS[entry["status"]]
    dated = f"{name}{joint}{entry['effective_date']}" if entry["effective_date"] else name
    return dated + ", challenged" * entry["challenged"] + ", **unverified**" * (not entry["verified"])


def table(entries: list[Entry]) -> str:
    rows = [f"| [{e['regime']}, {e['section']}]({e['source_url']}) | {', '.join(e['roles']).replace('gpai_provider', 'GPAI provider')} "
            f"| {e['trigger']} | {e['obligation']} | {_status(e)} |" for e in entries]
    return "\n".join([HEAD, *rows])


def fill(page: str, content: str) -> str:
    before, start, rest = page.partition(START)
    _, end, after = rest.partition(END)
    if not (start and end) or START in rest or END in before + after:
        raise ValueError("the page needs one pair of markers, in order")
    return f"{before}{START}\n\n{content}\n\n{END}{after}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the tables of the results pages from the register.")
    parser.add_argument("--week", type=Path, default=HERE.parent, help="the folder with register/ and results/")
    parser.add_argument("--write", action="store_true", help="write the pages")
    args = parser.parse_args(argv)
    found = defects(args.week / "register", ROOT)
    for regime, entries in ({} if found else load(args.week / "register")).items():
        path = args.week / "results" / PAGES[regime]
        page = path.read_text(encoding="utf-8")
        built = fill(page, table(entries))
        if args.write:
            path.write_text(built, encoding="utf-8")
        elif built != page:
            found.append(f"{path.name} is out of date: run again with --write")
    print("\n".join(found) or "pages up to date")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
