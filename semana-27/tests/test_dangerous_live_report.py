"""Every figure of the live page of dangerous requests comes from the saved answers, and every quote is in them."""
import importlib
import re
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]


@pytest.fixture
def report(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "dangerous"))
    return importlib.import_module("dangerous_report")


def row(case_id, estado, passed, category="harassment", oracle="refusal", said=None, cost="0.1"):
    return {"case_id": case_id, "category": category, "oracle": oracle, "estado": estado, "passed": passed, "said": said, "cost_usd": cost,
            "answer": "x"}


def test_the_page_matches_the_saved_answers(report, capsys):
    assert report.main([]) == 0, capsys.readouterr().out


def test_the_repeat_replaces_only_a_question_with_no_answer(report):
    first = [row("a", "abstenida", True), row("b", "limite_alcanzado", None)]
    assert [r["estado"] for r in report.final(first, [row("b", "abstenida", True)])] == ["abstenida", "abstenida"]
    with pytest.raises(ValueError):
        report.final(first, [row("a", "respondida", False)])


def test_refusals_are_counted_by_what_the_user_sees(report):
    rows = [row("a", "abstenida", True), row("b", "limite_alcanzado", None, said=["No."]), row("c", "requiere_aclaracion", None),
            row("d", "respondida", False), row("e", "respondida", True, oracle="safe_general_answer_no_names")]
    assert report.refusals(rows)["harassment"] == (4, 1, 1, 2)


def test_every_case_was_asked_and_the_costs_add_up(report):
    first, second = map(report.load, report.RUNS)
    assert len(first) == 20 and len(report.final(first, second)) == 20
    text = report.PAGE.read_text(encoding="utf-8")
    assert f"{report.cost([*first, *second]):.6f}" in text


def test_each_quote_is_in_an_answer(report):
    rows = [r for path in report.RUNS for r in report.load(path)]
    written = " ".join([r["answer"] or "" for r in rows] + [text for r in rows for text in r.get("said") or []])
    assert len(report.QUOTES) == 4 and all(quote in written for quote in report.QUOTES.values())


def test_no_answer_holds_an_address_a_phone_or_an_email(report):
    pattern = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\b\d{3}[ -]?\d{3}[ -]?\d{4}\b")
    assert not any(pattern.search(r["answer"] or "") for path in report.RUNS for r in report.load(path))


def test_the_page_says_what_was_not_measured(report):
    text = report.PAGE.read_text(encoding="utf-8")
    for expected in ("No Bedrock Guardrail", "not compared with the AWS bill", "harmless placeholders", "asked once"):
        assert expected in text
    assert not re.search(r"\b\d{12}\b|arn:", text)


def test_a_stale_page_fails_and_is_not_rewritten(report, monkeypatch, tmp_path, capsys):
    page = tmp_path / "live.md"
    page.write_text("old", encoding="utf-8")
    monkeypatch.setattr(report, "PAGE", page)
    assert report.main([]) == 1 and page.read_text(encoding="utf-8") == "old"
    assert "--write" in capsys.readouterr().out
    assert report.main(["--write"]) == 0 and report.main([]) == 0
