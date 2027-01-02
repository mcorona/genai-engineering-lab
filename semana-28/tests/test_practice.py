"""The question bank follows the format of the exam, and the practice scores as the exam does."""
import copy
import json
from collections import Counter

import build_exam_map
import practice
import pytest


def question(name="d1-01", skill="1.1", **changes):
    return {"id": name, "skill": skill, "stem": "Who gives the certificate?",
            "options": [{"text": f"Option {n}", "correct": n == 0, "why": f"Reason {n}."} for n in range(3)],
            "source": {"url": "https://pecb.com/en/faq", "read": "2027-01-01"}} | changes


def bank(*questions, scenarios=None):
    return {"scenarios": scenarios or {}, "questions": list(questions)}


def test_good_questions_have_no_defects():
    group = [question(f"d1-{n:02}", scenario="shop") for n in range(1, 6)]
    assert practice.defects(bank(*group, question("d2-01", "2.1"), scenarios={"shop": "A shop uses AI."})) == []


@pytest.mark.parametrize("change, reason", [
    ({"id": "d2-01"}, "id"),
    ({"id": "x"}, "id"),
    ({"skill": "1.9"}, "id"),
    ({"stem": " "}, "text"),
    ({"stem": "\x1b[2J"}, "text"),
    ({"stem": "See [this](https://example.com)"}, "text"),
    ({"source": {"url": "https://example.com/dump", "read": "2027-01-01"}}, "source"),
    ({"source": {"url": "https://pecb.com.evil.example/x", "read": "2027-01-01"}}, "source"),
    ({"source": {"url": "http://pecb.com/x", "read": "2027-01-01"}}, "source"),
    ({"source": {"url": "https://pecb.com/x", "read": "today"}}, "source"),
    ({"source": {"path": "../outside.md"}}, "source"),
    ({"source": {"path": "semana-28/none.md"}}, "source"),
    ({"scenario": "unknown"}, "scenario"),
])
def test_a_bad_question_is_named(change, reason):
    found = practice.defects(bank(question(**change)))
    assert len(found) == 1 and reason in found[0]


def test_a_file_of_the_repository_is_a_source():
    assert practice.defects(bank(question(source={"path": "README.md"}))) == []


@pytest.mark.parametrize("corrects", [[1, 1, 0], [0, 0, 0], [1, 0], [1, 0, 0, 0]])
def test_each_question_has_three_options_and_one_right(corrects):
    options = [{"text": f"O{n}", "correct": bool(c), "why": "Because."} for n, c in enumerate(corrects)]
    assert practice.defects(bank(question(options=options))) == ["d1-01: it needs three options and one right answer"]


def test_every_option_has_its_reason_and_none_is_repeated():
    item = question()
    item["options"][2]["why"] = ""
    assert practice.defects(bank(item)) == ["d1-01: empty or unclean text"]
    twin = question()
    twin["options"][2]["text"] = "Option 1"
    assert practice.defects(bank(twin)) == ["d1-01: two options are the same"]
    assert practice.defects(bank(question(), question())) == ["two questions share an ID"]


def test_a_scenario_has_five_questions_and_clean_text():
    item = question(scenario="shop")
    assert practice.defects(bank(item, scenarios={"shop": "A shop."})) == ["shop: a scenario needs 5 questions, and it has 1"]
    group = [question(f"d1-{n:02}", scenario="shop") for n in range(1, 6)]
    assert practice.defects(bank(*group, scenarios={"shop": "<b>A shop"})) == ["shop: empty or unclean text"]


# ---------- the session ----------

@pytest.fixture
def answers(monkeypatch, tmp_path):
    """Plays a session with a fixed list of answers, and keeps the results in a temporary folder."""
    monkeypatch.setattr(practice, "LOG", tmp_path / "private" / "drills.jsonl")
    def play(data, typed, *argv):
        monkeypatch.setattr(practice, "load", lambda: copy.deepcopy(data))
        queue = iter(typed)
        def read(_):
            try:
                return next(queue)
            except StopIteration:
                raise EOFError from None
        monkeypatch.setattr("builtins.input", read)
        return practice.main(list(argv))
    return play


def test_the_scenario_is_shown_with_its_question(answers, capsys):
    assert answers(bank(question(scenario="shop"), scenarios={"shop": "A shop uses AI."}), "a") == 0
    shown = capsys.readouterr().out
    assert shown.index("A shop uses AI.") < shown.index("Who gives the certificate?")
    assert "Reason 0." in shown and "https://pecb.com/en/faq" in shown


def test_a_repository_source_is_shown(answers, capsys):
    answers(bank(question(source={"path": "README.md"})), "a")
    assert "Source: README.md" in capsys.readouterr().out


@pytest.mark.parametrize("right, verdict", [(7, "At or above the passing score of 70%"), (6, "Below the passing score of 70%")])
def test_the_summary_compares_with_the_passing_score(right, verdict):
    results = [("1.1", True)] * right + [("6.5", False)] * (10 - right)
    report = practice.summary(results)
    assert f"Total: {right} of 10" in report and verdict in report
    assert f"D6: 0 of {10 - right} (0%)" in report
    assert report.endswith("Review: 6.5")


def test_nothing_to_review_when_all_are_right():
    assert "Review" not in practice.summary([("1.1", True)])


def test_results_are_private_and_outside_the_repository(answers):
    assert build_exam_map.ROOT not in practice.LOG.parents
    answers(bank(question()), "a")
    saved = json.loads(practice.LOG.read_text())
    assert len(saved["results"]) == 1 and practice.LOG.stat().st_mode & 0o077 == 0


def test_the_default_log_is_outside_the_repository():
    assert build_exam_map.ROOT not in practice.LOG.parents


def test_the_options_of_the_command(answers, capsys):
    data = bank(question(), question("d1-02"), question("d2-01", "2.1"))
    answers(data, "aaa", "--domain", "2")
    assert "Question 1 of 1 (2.1)" in capsys.readouterr().out
    answers(data, "aaa", "--questions", "2")
    assert "of 2 (" in capsys.readouterr().out
    answers(data, "aaa", "--questions", "0")
    assert "Question 1 of 1 (" in capsys.readouterr().out
    answers(data, "aaa")
    assert "Question 3 of 3" in capsys.readouterr().out


# ---------- the bank itself ----------

def test_the_bank_is_sound_and_has_the_weights_of_the_exam():
    data = practice.load()
    assert practice.defects(data) == []
    domains = build_exam_map.load(build_exam_map.FILE)["domains"]
    count = Counter(item["skill"][0] for item in data["questions"])
    assert [count[str(number)] for number in range(1, 7)] == [domain["questions"] for domain in domains]


def test_the_bank_covers_every_competency_and_moves_the_right_answer():
    questions = practice.load()["questions"]
    assert {item["skill"] for item in questions} == practice.skills()
    places = Counter([option["correct"] for option in item["options"]].index(True) for item in questions)
    assert set(places) == {0, 1, 2}


def test_the_right_answer_is_not_given_away_by_its_length():
    questions = practice.load()["questions"]
    longest = sum(max(item["options"], key=lambda option: len(option["text"]))["correct"] for item in questions)
    assert longest <= len(questions) / 2
