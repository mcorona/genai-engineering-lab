"""The plan must agree with the week 26 results it starts from, and every page must say what it is not."""
import re
from pathlib import Path

import pytest

WEEK = Path(__file__).resolve().parents[1]
PLAN = (WEEK / "Fas6Sema28.md").read_text(encoding="utf-8")
STATEMENT = (WEEK.parent / "semana-26/results/statement_of_applicability.md").read_text(encoding="utf-8")


def gaps():
    rows = [line for line in STATEMENT.splitlines() if line.startswith("|") and "**gap**" in line]
    return {re.search(r"(?:A\.)?\d+(?:\.\d+)+", row).group() for row in rows}


def test_the_plan_names_exactly_the_gaps_of_week_26():
    paragraph = PLAN.split("**The five clauses with a gap:**", 1)[1].split("\n\n", 1)[0]
    assert set(re.findall(r"(?:A\.)?\d+(?:\.\d+)+", paragraph)) == gaps()


def test_the_readme_links_every_result_and_guide():
    readme = (WEEK / "README.md").read_text(encoding="utf-8")
    pages = [page.relative_to(WEEK).as_posix() for folder in ("results", "study", "offer") for page in (WEEK / folder).glob("*.md")]
    assert [page for page in pages if f"({page}" not in readme] == []


@pytest.mark.parametrize("page", sorted(WEEK.rglob("*.md")), ids=lambda page: page.name)
def test_every_page_says_that_it_is_not_legal_advice(page):
    assert "not legal advice" in page.read_text(encoding="utf-8").lower()
