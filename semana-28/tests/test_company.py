"""The example documents must not pass for a real company's, must cover the gaps of week 26, and must add up."""
import re
from pathlib import Path

import pytest

COMPANY = Path(__file__).resolve().parents[1] / "company"
PAGES = sorted(COMPANY.glob("*.md"))


def rows(page, heading):
    section = (COMPANY / page).read_text(encoding="utf-8").split(f"\n## {heading}", 1)[1].split("\n## ", 1)[0]
    return [[cell.strip(" *") for cell in line.strip("|").split("|")] for line in section.splitlines() if line.startswith("|")][2:]


def number(text):
    return int(text.replace(",", ""))


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_every_page_says_first_that_the_company_is_invented(page):
    notice = page.read_text(encoding="utf-8").split("\n\n")[1]
    assert notice.startswith("> ") and "is an invented company" in notice and "Nothing here shows conformity" in notice


def test_the_index_lists_every_document_and_the_six_gaps():
    table = rows("README.md", "The documents")
    linked = {re.search(r"\]\(([^)]+)\)", row[0]).group(1) for row in table}
    assert linked == {page.name for page in PAGES} - {"README.md"}
    clauses = {clause for row in table for clause in row[2].split(", ")}
    assert {"4.3", "4.4", "5.1", "9.2", "9.3", "A.2.3"} <= clauses


def test_the_people_add_up():
    table = [row for row in rows("context_and_scope.md", "Scope (4.3)") if len(row) == 3 and row[1].isdigit()]
    *units, total = [int(row[1]) for row in table]
    assert len(units) == 9 and sum(units) == total == 120


def test_the_hours_and_the_money_add_up():
    table = rows("risks_and_goals.md", "Resources (7.1)")
    hours, money = ([number(row[place]) for row in table if row[place]] for place in (1, 4))
    assert sum(hours[:-1]) == hours[-1] and sum(money[:-1]) == money[-1]


def test_no_person_is_named_and_no_email_is_given():
    text = "\n".join(page.read_text(encoding="utf-8") for page in PAGES)
    assert "@" not in text and not re.search(r"\b(Mr|Ms|Mrs|Dr)\. ", text)
