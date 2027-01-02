"""The exam page must add up, and each of its sources must have a link and the date it was read."""
import re
from datetime import date
from pathlib import Path

WEEK = Path(__file__).resolve().parents[1]
PAGE = WEEK / "results/exam_and_sources.md"


def rows(heading):
    section = PAGE.read_text(encoding="utf-8").split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    lines = [line for line in section.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[2:]]


def test_the_six_domains_add_up_to_the_whole_exam():
    table = rows("The six domains")
    assert [row[0] for row in table] == ["1", "2", "3", "4", "5", "6"]
    questions = [int(row[2]) for row in table]
    assert sum(questions) == 80
    assert [float(row[3].rstrip("%")) for row in table] == [count / 80 * 100 for count in questions]


def test_every_source_has_a_link_and_a_date():
    table = rows("Sources")
    assert len(table) >= 5
    for source, _, read_on, _ in table:
        assert re.fullmatch(r"\[[^\]]+\]\(https://(pecb\.com|www\.iso\.org|webstore\.iec\.ch)/[^)\s]+\)", source), source
        assert date(2027, 1, 1) <= date.fromisoformat(read_on) <= date.today()


def test_a_fact_from_a_search_extract_is_marked():
    extracts = [row[0] for row in rows("Sources") if row[3] == "search extract"]
    marked = [row for row in rows("The facts") if "(*)" in row[0]]
    assert bool(extracts) == bool(marked)
