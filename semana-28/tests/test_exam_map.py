"""The exam map: one backed verdict per competency, and a page that shows the same rows as the data."""
import copy
import subprocess
import sys
from pathlib import Path

import build_exam_map as M
import pytest

WEEK = Path(__file__).absolute().parents[1]


def entry(coverage="partial", **changes):
    found = {"verdict": "applies", "reason": "Explain the scope.", "coverage": coverage, "missing": "", "next": "none",
             "evidence": [{"path": "README.md", "shows": "The list of weeks."}]}
    if coverage != "covered":
        found |= {"missing": "The guide.", "next": "lab"}
    if coverage == "gap":
        found["evidence"] = []
    return found | changes


@pytest.fixture
def data():
    return {
        "name": "Exam", "assessed_on": "2027-01-01",
        "domains": [{"name": "Principles, in short", "questions": 60, "competencies": 2}, {"name": "Audit", "questions": 20, "competencies": 1}],
        "clauses": {"1.2": ["4.3", "A.2.3"]},
        "entries": {"1.1": entry("covered"), "1.2": entry(), "2.1": entry("gap")},
    }


def test_good_data_has_no_defects(data):
    assert M.defects(data) == []


@pytest.mark.parametrize("name, reason", [("1.2", "1.2: no verdict"), ("2.1", "2.1: no verdict")])
def test_a_competency_without_a_verdict_is_named(data, name, reason):
    del data["entries"][name]
    data["clauses"] = {}
    assert M.defects(data) == [reason]


def test_a_verdict_on_something_outside_the_exam_is_named(data):
    data["entries"]["3.1"] = entry()
    assert [defect.split(":")[0] for defect in M.defects(data)] == ["3.1"]


@pytest.mark.parametrize("change", [
    {"evidence": [{"path": "../outside.md", "shows": "A file."}]},
    {"evidence": [{"path": "/etc/hosts", "shows": "A file."}]},
    {"evidence": [{"path": "semana-28/none.md", "shows": "A file."}]},
    {"evidence": [{"path": "README.md", "shows": "See <b>this</b>"}]},
    {"evidence": []},
    {"reason": "a [link](x)"},
    {"missing": "a | b"},
    {"missing": ""},
])
def test_a_claim_that_is_not_backed_or_not_plain_is_refused(data, change):
    data["entries"]["1.2"] |= change
    found = M.defects(data)
    assert len(found) == 1 and found[0].startswith("1.2: ")


@pytest.mark.parametrize("clauses, reason", [
    ({"1.1": ["4.9"]}, "1.1: not in the standard's index: 4.9"),
    ({"9.1": ["4.3"]}, "9.1: not a competency of the exam"),
])
def test_an_unknown_clause_or_competency_is_named(data, clauses, reason):
    data["clauses"] = clauses
    assert M.defects(data) == [reason]


@pytest.mark.parametrize("break_it", [
    lambda data: data.pop("domains"),
    lambda data: data.pop("clauses"),
    lambda data: data["domains"][0].update(name="a | b"),
    lambda data: data["domains"][0].update(questions="60"),
    lambda data: data["domains"][0].update(questions=0),
    lambda data: data["domains"][0].update(competencies=0),
    lambda data: data["domains"][0].update(extra="x"),
    lambda data: data["domains"][0].pop("questions"),
    lambda data: data["clauses"].update({"1.1": []}),
    lambda data: data["clauses"].update({"1.1": ["4.3", "4.3"]}),
    lambda data: data["entries"].update({"1.1": {"verdict": "does_not_apply", "reason": "Not asked."}}),
])
def test_a_wrong_shape_is_refused(data, break_it):
    assert M.defects(data) == []
    break_it(data)
    assert M.defects(data)


def test_a_value_that_is_not_an_object_is_refused():
    assert M.defects([])


def test_the_page_counts_each_domain_and_links_the_evidence(data):
    page = M.content(data)
    assert "| 1. Principles, in short | 60 | 2 | 1 | 1 | 0 |" in page
    assert "| 2. Audit | 20 | 1 | 0 | 0 | 1 |" in page
    assert "| **All** | **80** | **3** | **1** | **1** | **1** |" in page
    assert "### 1. Principles, in short: 1 covered, 1 partial, 0 gaps" in page
    assert "| 1.1 Explain the scope. | – | covered | [README.md](../../README.md): The list of weeks. | – |" in page
    assert "| 1.2 Explain the scope. | 4.3, A.2.3 | partial | [README.md](../../README.md): The list of weeks. | The guide. |" in page
    assert "| 2.1 Explain the scope. | – | **gap** | – | The guide. |" in page


def test_the_map_of_the_repository_is_complete():
    found = M.load(M.FILE)
    assert M.defects(found) == []
    assert len(found["entries"]) == 47


def test_the_domains_are_the_ones_of_the_exam_page():
    section = (WEEK / "results/exam_and_sources.md").read_text(encoding="utf-8").split("\n## The six domains\n", 1)[1].split("\n## ", 1)[0]
    rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in section.splitlines() if line.startswith("|")][2:]
    assert [(d["name"], d["questions"], d["competencies"]) for d in M.load(M.FILE)["domains"]] == [(r[1], int(r[2]), int(r[4])) for r in rows]


def test_the_gaps_of_week_26_are_in_the_map():
    clauses = {clause for names in M.load(M.FILE)["clauses"].values() for clause in names}
    assert {"4.3", "4.4", "5.1", "9.2", "9.3", "A.2.3"} <= clauses


def test_the_command_checks_and_writes(tmp_path, monkeypatch, capsys):
    page = tmp_path / "page.md"
    page.write_text("before\n<!-- register:start -->\n\nold\n\n<!-- register:end -->\nafter\n", encoding="utf-8")
    monkeypatch.setattr(M, "PAGE", page)
    assert M.main([]) == 1 and "--write" in capsys.readouterr().out
    assert M.main(["--write"]) == 0
    assert M.main([]) == 0
    assert page.read_text(encoding="utf-8").startswith("before\n") and "**All**" in page.read_text(encoding="utf-8")


def test_a_map_with_defects_is_never_written(data, tmp_path, monkeypatch, capsys):
    bad = copy.deepcopy(data)
    bad["entries"]["1.1"]["evidence"][0]["path"] = "../outside.md"
    monkeypatch.setattr(M, "defects", lambda _, real=M.defects: real(bad))
    page = tmp_path / "page.md"
    page.write_text("untouched", encoding="utf-8")
    monkeypatch.setattr(M, "PAGE", page)
    assert M.main(["--write"]) == 1
    assert "1.1: " in capsys.readouterr().out and page.read_text(encoding="utf-8") == "untouched"


def test_the_published_page_is_up_to_date_from_any_folder(tmp_path):
    result = subprocess.run([sys.executable, "-I", "-B", str(WEEK / "exam/build_exam_map.py")], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
