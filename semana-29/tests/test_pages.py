"""Every page says that the client is simulated, and the README leads to all of them."""
import json
import re
from pathlib import Path

import pytest

WEEK = Path(__file__).resolve().parents[1]
PAGES = sorted(WEEK.rglob("*.md"))


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_every_page_says_that_the_client_is_simulated(page):
    text = re.sub(r"[*>\s]+", " ", page.read_text(encoding="utf-8")).lower()
    assert "simulated client" in text or "client is simulated" in text


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_every_link_to_a_file_exists(page):
    links = re.findall(r"\]\((?!https?://|#)([^)#]+)", page.read_text(encoding="utf-8"))
    assert [link for link in links if not (page.parent / link).exists()] == []


def test_the_readme_links_every_page():
    readme = (WEEK / "README.md").read_text(encoding="utf-8")
    assert [page.name for page in PAGES if page.name != "README.md" and f"({page.relative_to(WEEK).as_posix()}" not in readme] == []


@pytest.mark.parametrize("page", ["discovery/client.md", "README.md"])
def test_the_figures_of_the_baseline_are_the_measured_ones(page):
    weekly = json.loads((WEEK / "results/baseline.json").read_text(encoding="utf-8"))["weekly"]
    text = (WEEK / page).read_text(encoding="utf-8")
    assert all(str(weekly[name]) in text for name in ("exceptions", "rises", "stops"))
