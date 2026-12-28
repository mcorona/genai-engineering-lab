"""The question bank is well formed, and the drill scores as the exam does: all or nothing, by domain."""
import copy
import json
import random

import build_map
import drill
import pytest


def question(name="d1-01", kind="choice", skill="1.4.1"):
    right = 1 if kind == "choice" else 2
    size = 4 if kind == "choice" else 5
    return {"id": name, "skill": skill, "type": kind, "stem": "A company needs a vector store. Which one fits?",
            "options": [{"text": f"Option {n}", "correct": n < right, "why": f"Reason {n}."} for n in range(size)],
            "source": {"url": "https://docs.aws.amazon.com/bedrock/latest/userguide/kb.html", "read": "2026-12-28"}}


SKILLS = {"1.4.1", "2.1.1"}


def test_good_questions_have_no_defects():
    assert drill.defects([question(), question("d2-01", "response", "2.1.1")], SKILLS) == []


@pytest.mark.parametrize("change, reason", [
    ({"id": "d2-01"}, "id"),
    ({"id": "x"}, "id"),
    ({"skill": "1.9.9"}, "id"),
    ({"type": "essay"}, "type"),
    ({"stem": " "}, "text"),
    ({"stem": "\x1b[2J"}, "text"),
    ({"source": {"url": "https://example.com/dump", "read": "2026-12-28"}}, "source"),
    ({"source": {"url": "https://docs.aws.amazon.com.evil.example/x", "read": "2026-12-28"}}, "source"),
    ({"source": {"url": "http://docs.aws.amazon.com/x", "read": "2026-12-28"}}, "source"),
    ({"source": {"url": "https://docs.aws.amazon.com/x", "read": "today"}}, "source"),
])
def test_a_bad_question_is_named(change, reason):
    found = drill.defects([question() | change], SKILLS)
    assert len(found) == 1 and reason in found[0]


@pytest.mark.parametrize("kind, corrects, good", [
    ("choice", [1, 0, 0, 0], True), ("choice", [1, 1, 0, 0], False), ("choice", [0, 0, 0, 0], False),
    ("choice", [1, 0, 0], False), ("choice", [1, 0, 0, 0, 0], False),
    ("response", [1, 1, 0, 0, 0], True), ("response", [1, 1, 1, 0, 0, 0], True), ("response", [1, 0, 0, 0, 0], False),
    ("response", [1, 1, 0, 0], False), ("response", [1, 1, 1, 1, 1], False),
])
def test_the_options_follow_the_exam_formats(kind, corrects, good):
    item = question(kind=kind)
    item["options"] = [{"text": f"O{n}", "correct": bool(c), "why": "Because."} for n, c in enumerate(corrects)]
    assert drill.defects([item], SKILLS) == ([] if good else ["d1-01: the options do not follow the format"])


def test_every_option_needs_its_explanation_and_no_repeats():
    item = question()
    item["options"][2]["why"] = ""
    assert drill.defects([item], SKILLS) == ["d1-01: empty or unclean text"]
    twin = question()
    twin["options"][2]["text"] = "Option 1"
    assert drill.defects([twin], SKILLS) == ["d1-01: two options are the same"]
    assert drill.defects([question(), question()], SKILLS) == ["two questions share an ID"]


# ---------- scoring ----------

def test_a_multiple_response_needs_all_the_correct_ones_and_no_other():
    item = question(kind="response")
    assert drill.is_right(item, {0, 1})
    assert not any(drill.is_right(item, answer) for answer in (set(), {0}, {0, 1, 2}, {2, 3}))


@pytest.mark.parametrize("typed, expected", [("a", {0}), (" B, d ", {1, 3}), ("bd", {1, 3}), ("", set()), ("A A", {0}),
                                             ("z", None), ("e", None), ("1", None)])
def test_reading_an_answer(typed, expected):
    assert drill.parse(typed, 4) == expected


def test_the_report_counts_by_domain_and_lists_the_tasks_to_review():
    results = [("1.4.1", True), ("1.4.2", False), ("1.5.1", True), ("2.1.1", False)]
    report = drill.summary(results)
    assert "Total: 2 of 4 (50%)" in report
    assert "D1: 2 of 3 (67%)" in report and "D2: 0 of 1 (0%)" in report
    assert "Review: 1.4, 2.1" in report


def test_the_pick_is_repeatable_shuffles_and_leaves_the_bank_alone():
    bank = [question(f"d1-{n:02}") for n in range(1, 21)]
    before = copy.deepcopy(bank)
    one, two = (drill.pick(bank, 10, random.Random(7)) for _ in range(2))
    assert one == two and bank == before and len(one) == 10
    assert any(not q["options"][0]["correct"] for q in one)
    assert len(drill.pick(bank, 99, random.Random(7))) == 20


# ---------- the session ----------

def test_a_session_asks_again_when_it_cannot_read_and_explains_every_option(monkeypatch, capsys):
    typed = iter(["zz", "1", "a"])
    monkeypatch.setattr("builtins.input", lambda _: next(typed))
    assert drill.ask(question(), 1, 1) is True
    shown = capsys.readouterr().out
    assert "Type letters" in shown and "Reason 0." in shown and "Reason 3." in shown
    assert "https://docs.aws.amazon.com/" in shown


def test_leaving_early_scores_what_was_answered(monkeypatch, capsys, tmp_path):
    def answers():
        yield "a"
        raise EOFError
    typed = answers()
    monkeypatch.setattr("builtins.input", lambda _: next(typed))
    monkeypatch.setattr(drill, "LOG", tmp_path / "private" / "drills.jsonl")
    assert drill.main(["--questions", "3", "--seed", "1"]) == 0
    assert "of 1 (" in capsys.readouterr().out
    saved = json.loads(drill.LOG.read_text())
    assert len(saved["results"]) == 1 and drill.LOG.stat().st_mode & 0o077 == 0


def test_nothing_is_saved_when_nothing_was_answered(monkeypatch, tmp_path):
    def leave(_):
        raise KeyboardInterrupt
    monkeypatch.setattr("builtins.input", leave)
    monkeypatch.setattr(drill, "LOG", tmp_path / "drills.jsonl")
    assert drill.main([]) == 0 and not drill.LOG.exists()


def test_the_domain_filter(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(drill, "ask", lambda item, *_: seen.append(item["skill"][0]) or True)
    monkeypatch.setattr(drill, "LOG", tmp_path / "drills.jsonl")
    assert drill.main(["--domain", "2", "--questions", "99"]) == 0
    assert seen and set(seen) == {"2"}


def test_the_drill_and_the_map_name_the_same_skills():
    assert drill.exam_skills() == set(build_map.exam_skills(build_map.load()[1]))


def test_the_hint_names_the_last_letter_and_every_letter_can_be_chosen(monkeypatch, capsys):
    typed = iter(["e", "abcd"])
    monkeypatch.setattr("builtins.input", lambda _: next(typed))
    assert drill.ask(question(), 1, 1) is False
    assert "from A to D," in capsys.readouterr().out


def test_two_sessions_are_numbered_from_one_and_kept_one_per_line(monkeypatch, tmp_path):
    numbers = []
    monkeypatch.setattr(drill, "ask", lambda _, number, total: numbers.append((number, total)) or True)
    monkeypatch.setattr(drill, "LOG", tmp_path / "new" / "folder" / "drills.jsonl")
    assert drill.main(["--questions", "2"]) == drill.main(["--questions", "0"]) == 0
    assert numbers == [(1, 2), (2, 2), (1, 1)]
    assert len(drill.LOG.read_text().splitlines()) == 2


def test_results_are_kept_outside_the_repository():
    assert drill.WEEK not in drill.LOG.parents and drill.WEEK.parent not in drill.LOG.parents


# ---------- the bank itself ----------

def test_the_bank_is_sound_and_covers_both_domains():
    bank = drill.load()
    assert drill.defects(bank, drill.exam_skills()) == []
    for domain, tasks in {"1": 6, "2": 5}.items():
        mine = [q for q in bank if q["skill"].startswith(domain)]
        assert len(mine) >= 20 and len({q["skill"][:3] for q in mine}) == tasks
        assert sum(q["type"] == "response" for q in mine) >= 4
