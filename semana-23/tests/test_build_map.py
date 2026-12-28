"""The coverage map: one backed row per exam skill, and coverage.md shows the same rows as the JSON files."""
import copy

import build_map as M
import pytest

EXAM = {"domains": {"1": {"name": "First", "weight": 60, "skills_per_task": [1, 2]},
                    "2": {"name": "Second", "weight": 40, "skills_per_task": [1]}}}


def row(skill, status="shown", **changes):
    good = {"id": skill, "title": "Choose a model", "status": status, "missing": None, "next": "none",
            "evidence": [{"path": "semana-01/a.md", "note": "Measured: 17 of 20."}]}
    if status != "shown":
        good |= {"missing": "AWS AppConfig", "next": "study"}
    if status == "gap":
        good["evidence"] = []
    return good | changes


ROWS = [row("1.1.1"), row("1.2.1", "partial"), row("1.2.2", "gap"), row("2.1.1", "blocked")]


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "semana-01").mkdir()
    (tmp_path / "semana-01" / "a.md").write_text("17 of 20")
    return tmp_path


def test_the_good_rows_have_no_defects(repo):
    assert M.defects(ROWS, EXAM, repo) == []


def test_every_skill_of_the_exam_once_and_in_order(repo):
    expected = "the skills are not the exam's, once each and in order"
    for rows in (ROWS[:-1], ROWS + [ROWS[0]], ROWS[::-1], [{**ROWS[0], "id": "9.9.9"}, *ROWS[1:]]):
        assert expected in M.defects(rows, EXAM, repo)


def evidence(path="semana-01/a.md", note="Measured."):
    return [{"path": path, "note": note}]


@pytest.mark.parametrize("change, reason", [
    ({"status": "done"}, "unknown status"),
    ({"next": "later"}, "unknown next step"),
    ({"title": ""}, "title"),
    ({"title": "a " * 13}, "title"),
    ({"evidence": []}, "needs evidence"),
    ({"missing": "something"}, "nothing missing"),
    ({"next": "study"}, "nothing missing"),
    ({"evidence": evidence("semana-01/none.md")}, "no such file"),
    ({"evidence": evidence("semana-01")}, "no such file"),
    ({"evidence": evidence("../a.md")}, "path"),
    ({"evidence": evidence("/etc/hosts")}, "path"),
    ({"evidence": evidence(note="")}, "text"),
    ({"evidence": evidence(note="see <b>this</b>")}, "text"),
    ({"evidence": evidence(note="a [link](x)")}, "text"),
    ({"evidence": evidence(note="a | b")}, "text"),
    ({"evidence": evidence(note="two\nlines")}, "text"),
    ({"evidence": evidence(note="\x1b[31mred")}, "text"),
])
def test_a_row_that_is_not_backed_or_not_clean_is_named(repo, change, reason):
    rows = copy.deepcopy(ROWS)
    rows[0] |= change
    found = M.defects(rows, EXAM, repo)
    assert len(found) == 1 and found[0].startswith("1.1.1: ") and reason in found[0]


@pytest.mark.parametrize("index, change, reason", [
    (1, {"missing": None}, "what is missing"),
    (1, {"missing": " "}, "what is missing"),
    (1, {"next": "none"}, "next step"),
    (1, {"evidence": []}, "needs evidence"),
    (2, {"evidence": evidence()}, "a gap has no evidence"),
    (3, {"evidence": []}, "needs evidence"),
    (1, {"missing": "a | b"}, "text"),
])
def test_what_is_not_shown_says_what_is_missing_and_where_it_goes(repo, index, change, reason):
    rows = copy.deepcopy(ROWS)
    rows[index] |= change
    found = M.defects(rows, EXAM, repo)
    assert len(found) == 1 and reason in found[0]


def test_a_row_with_other_keys_is_named(repo):
    rows = [{"id": "1.1.1"}, *ROWS[1:]]
    assert M.defects(rows, EXAM, repo) == ["1.1.1: the keys are not the expected ones"]


def test_the_page_counts_by_domain_and_links_the_evidence():
    page = M.render(ROWS, EXAM)
    assert "| D1 First | 60% | 3 | 1 | 1 | 1 | 0 |" in page
    assert "| **All** | **100%** | **4** | **1** | **1** | **1** | **1** |" in page
    assert "| 1.1.1 | Choose a model | shown | [semana-01/a.md](../../semana-01/a.md): Measured: 17 of 20. | – | – |" in page
    assert "| 1.2.2 | Choose a model | **gap** | – | AWS AppConfig | study |" in page


def test_the_repository_map_is_complete_and_its_page_is_up_to_date():
    rows, exam = M.load()
    assert M.defects(rows, exam, M.ROOT) == []
    assert len(rows) == 98
    assert M.PAGE.read_text(encoding="utf-8") == M.render(rows, exam)


@pytest.mark.parametrize("page", ["README.md", "semana-23/README.md"])
def test_the_totals_quoted_elsewhere_are_the_maps(page):
    total, shown, partial, gap, blocked = M._counts(M.load()[0])
    text = (M.ROOT / page).read_text(encoding="utf-8")
    assert f"{total} skills" in text and f"{shown} shown, {partial} partial and {gap} gaps" in text and blocked == 0


def test_check_and_write(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(M, "PAGE", tmp_path / "coverage.md")
    assert M.main([]) == 1 and "--write" in capsys.readouterr().out
    assert M.main(["--write"]) == 0
    assert M.main([]) == 0


def test_a_map_with_defects_is_never_written(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(M, "PAGE", tmp_path / "coverage.md")
    monkeypatch.setattr(M, "load", lambda: (ROWS, EXAM))
    assert M.main(["--write"]) == 1
    assert "semana-01/a.md" in capsys.readouterr().out and not M.PAGE.exists()
