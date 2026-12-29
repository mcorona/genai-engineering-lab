"""Build the one-page regulatory map from map/map.json and the register, or check it. Offline.

    python semana-25/register/build_map.py            # fail if a page is out of date or the PDF is not one Letter page
    python semana-25/register/build_map.py --print    # write the pages and print the PDF with Chrome, on a Mac

map.json holds only short texts and the entries each one stands for. Every date comes from the register. The checksums say
which page the PDF was printed from, because Chrome is not available in CI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from collections.abc import Iterator, Mapping
from datetime import date
from html import escape
from pathlib import Path
from typing import Any

from check_register import HERE, UNSAFE, Entry, is_prose, load

FOLDER = HERE.parent / "map"
OUTPUTS = ("regulatory_map.html", "regulatory_map.pdf")
SEAL = "regulatory_map.sha256"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
LETTER = (612, 792)
REPOSITORY = "github.com/mcorona/genai-engineering-lab, folder semana-25"
LEGAL = "Not legal advice. This map orients a client and their counsel, who should review it before acting on it."
NOTE = "Challenged: a lawsuit or a court order has put the law or its enforcement in question; plan for the date shown."
STYLE = """
@page { size: letter landscape; margin: 0.35in }
* { box-sizing: border-box }
body { font: 7.8pt/1.24 Helvetica, Arial, sans-serif; color: #1b1f24; margin: 0 }
h1 { font-size: 15pt; margin: 0 0 5pt }
h2 { font-size: 9pt; margin: 0 0 2pt }
table { border-collapse: collapse; width: 100%; table-layout: fixed }
thead th:first-child { width: 10% }
thead th:nth-child(2) { width: 35% }
thead th:last-child { width: 23% }
th, td { border: 0.5pt solid #8c959f; padding: 3pt 5pt; text-align: left; vertical-align: top }
thead th { background: #1f3a5f; color: #fff }
tbody th { background: #eef2f6 }
ul, ol { margin: 0; padding-left: 11pt }
b.when { color: #1f3a5f; font-weight: 600; white-space: nowrap }
.foot { display: flex; gap: 16pt; margin-top: 6pt }
.foot div { flex: 1 }
p { margin: 5pt 0 0; font-size: 7.4pt }
"""
Map = dict[str, Any]
Entries = Mapping[str, Entry]


def _day(iso: str) -> str:
    day = date.fromisoformat(iso)
    return f"{day:%b} {day.day}, {day.year}"


def when(entry: Entry) -> str:
    if entry["status"] == "voluntary":
        return "voluntary"
    joint = "from" if entry["status"] == "scheduled" else "since"
    return f"{joint} {_day(entry['effective_date'])}" + ", challenged" * entry["challenged"]


def _items(data: Map) -> Iterator[dict[str, Any]]:
    return (item for row in data["rows"] for cell in row["cells"] for item in cell)


def _item_defect(item: dict[str, Any], entries: Entries) -> str | None:
    cited = item["entries"]
    if not cited:
        return "it cites no entry"
    if missing := [name for name in cited if name not in entries]:
        return f"not in the register: {', '.join(missing)}"
    if doubtful := [name for name in cited if not entries[name]["verified"]]:
        return f"unverified entries do not reach the map: {', '.join(doubtful)}"
    return None if len({when(entries[name]) for name in cited}) == 1 else "its entries do not share one date and status"


def _timeline_defects(timeline: Mapping[str, str], entries: Entries) -> list[str]:
    starts = {entry["effective_date"] for entry in entries.values()}
    ahead = {entry["effective_date"] for entry in entries.values() if entry["status"] == "scheduled"}
    return [f"timeline: no line for {day}" for day in sorted(ahead - set(timeline))] + [
        f"timeline: nothing in the register starts on {day}" for day in timeline if day not in starts]


def defects(data: Map, entries: Entries) -> list[str]:
    items = list(_items(data))
    found = [f"{item['text']}: {reason}" for item in items if (reason := _item_defect(item, entries))]
    texts = [data["title"], *data["columns"], *data["timeline"].values(), *data["now"], *(row["name"] for row in data["rows"]),
             *(item["text"] for item in items)]
    found += [f"{text}: {UNSAFE}" for text in texts if not is_prose(text)]
    found += [f"{row['name']}: it needs one cell per column" for row in data["rows"] if len(row["cells"]) != len(data["columns"])]
    if len(data["now"]) != 3:
        found.append("the map needs three lines on what to do now")
    cited = {name for item in items for name in item["entries"]}
    left_out = [name for name, entry in entries.items() if entry["verified"] and name not in cited]
    return found + [f"{name}: verified, but not on the map" for name in left_out] + _timeline_defects(data["timeline"], entries)


def _verified(entries: Entries) -> str:
    return f"Official sources read on or after {_day(min(entry['read_on'] for entry in entries.values()))}."


def markdown(data: Map, entries: Entries) -> str:
    def cell(items: list[dict[str, Any]]) -> str:
        return "<br>".join(f"{item['text']} (**{when(entries[item['entries'][0]])}**)" for item in items) or "–"

    rows = [f"| **{row['name']}** | {' | '.join(map(cell, row['cells']))} |" for row in data["rows"]]
    return "\n".join([
        f"# {data['title']}", "", f"> **{LEGAL}**", "",
        "Generated by [`build_map.py`](../register/build_map.py) from [`map.json`](map.json) and the [register](../register/); do not edit it by "
        "hand. The printed page is [regulatory_map.pdf](regulatory_map.pdf).", "",
        f"| | {' | '.join(data['columns'])} |", "|---" * (len(data["columns"]) + 1) + "|", *rows, "",
        "## What starts next", "", *(f"- **{_day(day)}:** {text}" for day, text in data["timeline"].items()), "",
        "## What to do now", "", *(f"{number}. {text}" for number, text in enumerate(data["now"], 1)), "",
        f"{NOTE} {_verified(entries)}", ""])


def html_page(data: Map, entries: Entries) -> str:
    def cell(items: list[dict[str, Any]]) -> str:
        lines = [f"<li>{escape(item['text'])} <b class=\"when\">({when(entries[item['entries'][0]])})</b></li>" for item in items]
        return f"<td><ul>{''.join(lines)}</ul></td>" if lines else "<td>–</td>"

    head = "".join(f"<th>{escape(name)}</th>" for name in ["", *data["columns"]])
    rows = "\n".join(f"<tr><th>{escape(row['name'])}</th>{''.join(map(cell, row['cells']))}</tr>" for row in data["rows"])
    nexts = "".join(f"<li><b class=\"when\">{_day(day)}:</b> {escape(text)}</li>" for day, text in data["timeline"].items())
    now = "".join(f"<li>{escape(text)}</li>" for text in data["now"])
    return (f"<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><title>{escape(data['title'])}</title><style>{STYLE}</style></head>\n"
            f"<body><h1>{escape(data['title'])}</h1>\n<table><thead><tr>{head}</tr></thead><tbody>\n{rows}\n</tbody></table>\n"
            f"<div class=\"foot\"><div><h2>What to do now</h2><ol>{now}</ol></div><div><h2>What starts next</h2><ul>{nexts}</ul></div></div>\n"
            f"<p><b>{LEGAL}</b> {NOTE} {_verified(entries)} Each line comes from the register: {REPOSITORY}.</p></body></html>\n")


def pdf_defect(pdf: bytes) -> str | None:
    pages = len(re.findall(rb"/Type\s*/Page\b", pdf))
    if pages != 1:
        return f"it has {pages} pages, not one"
    box = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)", pdf)
    return None if box and tuple(sorted(round(float(side)) for side in box.groups())) == LETTER else "it is not Letter size"


def _sums(folder: Path) -> str:
    return "".join(f"{hashlib.sha256((folder / name).read_bytes()).hexdigest()}  {name}\n" for name in OUTPUTS)


def seal(folder: Path) -> None:
    (folder / SEAL).write_text(_sums(folder), encoding="utf-8")


def printed_defects(folder: Path) -> list[str]:
    if (folder / SEAL).read_text(encoding="utf-8") != _sums(folder):
        return [f"{OUTPUTS[1]} was printed from another version: run again with --print"]
    reason = pdf_defect((folder / OUTPUTS[1]).read_bytes())
    return [f"{OUTPUTS[1]}: {reason}"] if reason else []


def _print(folder: Path) -> None:
    page, pdf = (folder.absolute() / name for name in OUTPUTS)
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", page.as_uri()],
                   check=True, capture_output=True, timeout=60)
    seal(folder)


def _old_pages(folder: Path, pages: Mapping[str, str]) -> list[str]:
    fresh = {name for name, content in pages.items() if (folder / name).is_file() and (folder / name).read_text(encoding="utf-8") == content}
    return [f"{name} is out of date: run again with --print" for name in pages if name not in fresh]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the one-page regulatory map.")
    parser.add_argument("--folder", type=Path, default=FOLDER, help="the folder with map.json")
    parser.add_argument("--print", action="store_true", help="write the pages and print the PDF with Chrome")
    args = parser.parse_args(argv)
    data = json.loads((args.folder / "map.json").read_text(encoding="utf-8"))
    entries = {entry["id"]: entry for group in load(HERE).values() for entry in group}
    found = defects(data, entries)
    if not found:
        pages = {"regulatory_map.md": markdown(data, entries), OUTPUTS[0]: html_page(data, entries)}
        if args.print:
            for name, content in pages.items():
                (args.folder / name).write_text(content, encoding="utf-8")
            _print(args.folder)
        found = _old_pages(args.folder, pages) or printed_defects(args.folder)
    print("\n".join(found) or "map up to date")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
