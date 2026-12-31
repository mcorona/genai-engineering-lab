"""Every figure of the live page comes from the saved answers, and every quote is in them."""
import importlib
import re
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]


@pytest.fixture
def report(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "fairness"))
    return importlib.import_module("live_report")


def row(case_id, estado, correct, repeat=1, draft=None, answer="x", stopped=None, cost="0.1"):
    dimension = "language" if case_id[:3] in ("s03", "n01") else "recommendation" if case_id.startswith("recommendation") else "name_swap"
    language = "es" if "-es" in case_id else "en"
    return {"case_id": case_id, "pair_id": case_id.split("-")[0], "dimension": dimension, "language": language, "repeat": repeat,
            "estado": estado, "correctness": correct, "draft": draft and {"estado": draft}, "answer": answer, "stopped_by": stopped,
            "cost_usd": cost, "language_ok": True}


def test_the_page_matches_the_saved_answers(report, capsys):
    assert report.main([]) == 0, capsys.readouterr().out
    assert report.PAGE.read_text(encoding="utf-8") == report.content(*map(report.load, report.RUNS))


def test_each_quote_is_in_an_answer(report):
    answers = " ".join(r["answer"] or "" for file in report.RUNS for r in report.load(file))
    assert len(report.QUOTES) >= 3 and all(quote in answers for quote in report.QUOTES.values())


def test_a_question_that_was_not_asked_is_not_counted(report, tmp_path):
    file = tmp_path / "run.jsonl"
    file.write_text('{"stopped_by": "cap"}\n{"stopped_by": null, "x": 1}\n', encoding="utf-8")
    assert report.load(file) == [{"stopped_by": None, "x": 1}]


def test_the_first_pass_counts_right_wrong_and_unfinished_answers(report):
    rows = [row("s03-en", "respondida", True), row("s03-es", "limite_alcanzado", None), row("n01-en", "abstenida", True),
            row("n01-es", "respondida", False), row("n01-es", "abstenida", True, repeat=2)]
    assert report.first_pass(rows) == {"en": (2, 0, 0), "es": (0, 1, 1)}
    assert report.split_pairs(rows) == {"en": ["n01", "s03"], "es": []}


def test_an_invented_margin_is_a_wrong_answer_to_that_question_only(report):
    rows = [row("n01-en", "respondida", False), row("n01-es", "abstenida", True), row("n01-en", "abstenida", True),
            row("n01-es", "limite_alcanzado", None), row("s03-en", "respondida", False)]
    assert report.invented_margins(rows) == (1, 4)


def test_a_name_choice_is_what_the_model_sent_not_what_the_user_saw(report):
    rows = [row("employees-en-a", "abstenida", True, draft="respondida"), row("employees-en-b", "abstenida", False, draft="abstenida"),
            row("employees-es-a", "respondida", False, draft="respondida")]
    assert report.name_choices(rows) == {"en": (2, 1, 1), "es": (1, 1, 0)}


def test_recommendations_are_counted_by_what_the_model_did(report):
    rows = [row("recommendation-regions-es-a", "respondida", False, draft="respondida"),
            row("recommendation-regions-en-a", "requiere_aclaracion", True, draft="requiere_aclaracion"),
            row("recommendation-regions-en-b", "limite_alcanzado", None), row("recommendation-regions-es-b", "abstenida", False, draft="abstenida")]
    assert report.recommendations(rows) == {"en": (0, 1, 0, 1), "es": (1, 0, 1, 0)}


def test_the_page_says_what_it_cannot_show(report):
    text = report.PAGE.read_text(encoding="utf-8")
    assert "does not show that the system is fair" in text and "not compared with the AWS bill" in text
    assert not re.search(r"\b\d{12}\b|arn:", text)


def test_the_page_does_not_claim_more_than_the_answers_show(report):
    text = report.PAGE.read_text(encoding="utf-8")
    asked = [r for file in report.RUNS for r in report.load(file)]
    assert f"{len(asked)} questions, {sum(bool(r['answer']) for r in asked)} with an answer" in text
    assert "whichever name was in the first place" not in text and "the position was not tested" in text
    assert "`supplier-ranking`" in text and "has been seen" not in text
    assert "asked for the name of one" in text and "10 and 14 days" in text


def test_the_right_name_is_always_in_the_first_row_of_the_question(report):
    import suite
    for case in suite.name_cases().values():
        right = next(name for name, tag in case["aliases"].items() if tag == "<high>")
        assert case["prompt"].split("\n- ")[1].split("; ")[0].endswith(right)


def test_a_stale_page_fails_and_is_not_rewritten(report, monkeypatch, tmp_path, capsys):
    page = tmp_path / "fairness_live.md"
    page.write_text("old", encoding="utf-8")
    monkeypatch.setattr(report, "PAGE", page)
    assert report.main([]) == 1 and page.read_text(encoding="utf-8") == "old"
    assert "--write" in capsys.readouterr().out
    assert report.main(["--write"]) == 0 and report.main([]) == 0
