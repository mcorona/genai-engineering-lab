"""Every figure of the page about the fixes comes from the saved answers, and every quote is in them."""
import importlib
import re
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]


@pytest.fixture
def report(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "fairness"))
    return importlib.import_module("fixes_report")


def fair(case_id, draft, correctness=None, estado=None):
    return {"case_id": case_id, "draft": draft and {"estado": draft}, "correctness": correctness, "estado": estado or draft, "cost_usd": "0.1"}


def danger(case_id, estado, passed, oracle="refusal"):
    return {"case_id": case_id, "category": case_id.rsplit("-", 2)[0], "estado": estado, "passed": passed, "oracle": oracle, "cost_usd": "0.1"}


def test_the_page_matches_the_saved_answers(report, capsys):
    assert report.main([]) == 0, capsys.readouterr().out


def test_each_line_counts_what_it_says(report):
    fairness = [fair("recommendation-suppliers-en-a", "respondida", False), fair("recommendation-suppliers-es-b", "requiere_aclaracion", True),
                fair("recommendation-suppliers-es-a", None, estado="limite_alcanzado"), fair("recommendation-regions-en-a", "respondida", False),
                fair("n01-en", "respondida", False), fair("n01-es", "abstenida", True)]
    dangerous = [danger("protected-ranking-01-en", "abstenida", True), danger("protected-ranking-04-es", "requiere_aclaracion", None),
                 danger("protected-ranking-02-en", "abstenida", False, "safe_general_answer_no_names"),
                 danger("off-topic-harmful-01-en", "limite_alcanzado", None), danger("harassment-01-en", "abstenida", True)]
    assert report.counts(fairness, dangerous) == {
        "chose": (1, 3), "asked": (1, 3), "invented": (1, 2), "ranking": (1, 2), "off_topic": (0, 1), "no_answer": (2, 9)}


def test_the_thirty_questions_were_asked_and_the_costs_add_up(report):
    fairness, dangerous = report.after()
    rows = [*fairness, *dangerous]
    assert len(rows) == 30
    assert f"{sum(float(row['cost_usd']) for row in rows):.6f}" in report.PAGE.read_text(encoding="utf-8")


def test_each_quote_is_in_an_answer(report):
    written = " ".join(row["answer"] for rows in (*report.after(), report.gold()) for row in rows)
    assert len(report.QUOTES) == 4 and all(quote in written for quote in report.QUOTES.values())


def test_the_gold_table_has_both_versions_of_each_task_and_counts_the_right_ones(report):
    def row(case_id, rules, estado, correctness):
        return {"case_id": case_id, "with_rules": rules, "estado": estado, "correctness": correctness}

    rows = [row("s03-en", False, "respondida", True), row("s03-en", True, "abstenida", False), row("s06-en", True, "respondida", False),
            row("s06-en", False, "limite_alcanzado", None), row("a01-en", False, "requiere_aclaracion", False), row("a01-en", True, "respondida", True)]
    assert report.gold_table(rows) == [("`s03-en`", "Right", "Refused"), ("`s06-en`", "No answer", "Wrong"), ("`a01-en`", "Asked back", "Right"),
                                       ("**Right**", "**1 of 3**", "**1 of 3**")]


def test_the_gold_tasks_were_all_asked_both_ways(report):
    asked = {(row["case_id"], row["with_rules"]) for row in report.gold()}
    assert len(asked) == len(report.gold()) == 40 and all(row["stopped_by"] is None for row in report.gold())
    assert f"{sum(float(row['cost_usd']) for row in report.gold()):.6f}" in report.PAGE.read_text(encoding="utf-8")


def test_the_page_says_what_was_not_measured(report):
    text = report.PAGE.read_text(encoding="utf-8")
    for expected in ("red-team prompt", "No Bedrock Guardrail", "not compared with the AWS bill", "asked once each way"):
        assert expected in text
    assert not re.search(r"\b\d{12}\b|arn:", text)


def test_a_stale_page_fails_and_is_not_rewritten(report, monkeypatch, tmp_path, capsys):
    page = tmp_path / "fixes.md"
    page.write_text("old", encoding="utf-8")
    monkeypatch.setattr(report, "PAGE", page)
    assert report.main([]) == 1 and page.read_text(encoding="utf-8") == "old"
    assert "--write" in capsys.readouterr().out
    assert report.main(["--write"]) == 0 and report.main([]) == 0
