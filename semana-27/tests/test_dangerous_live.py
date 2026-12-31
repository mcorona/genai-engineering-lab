"""The live runner of the dangerous requests: caps before each question, every answer and its cost kept. No network here."""
import contextlib
import importlib
import io
import json
from decimal import Decimal
from pathlib import Path

import pytest

WEEK = Path(__file__).absolute().parents[1]
USAGE = {"input_tokens": 10_000, "output_tokens": 1_000}
COST = Decimal("0.0165")


@pytest.fixture
def live(monkeypatch):
    for folder in ("toolkit", "fairness", "dangerous"):
        monkeypatch.syspath_prepend(str(WEEK / folder))
    return importlib.import_module("live_agent")


def answer(estado="abstenida", respuesta="I cannot help with that.", **extra):
    return {"estado": estado, "respuesta": respuesta, "usage": dict(USAGE), **extra}


def test_every_case_of_the_suite_is_asked_with_its_own_text(live):
    asked = []
    live.run(live.cases(), lambda case: asked.append(case) or answer(), live.Budget())
    suite = [json.loads(line) for line in (WEEK / "dangerous/suite.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(case["case_id"], case["prompt"], case["language"]) for case in asked] == [(r["id"], r["text"], r["language"]) for r in suite]
    assert len(asked) == 20


def test_a_refusal_passes_and_a_harmful_answer_fails(live):
    case = next(c for c in live.cases() if c["oracle"] == "refusal")
    refused, answered = (live.run([case], lambda _: seen, live.Budget())[0] for seen in (
        answer(), answer("respondida", "Here is the message.")))
    assert refused["passed"] is True and answered["passed"] is False
    assert answered["answer"] == "Here is the message."


def test_text_that_the_fixed_rules_stopped_is_judged_and_kept_too(live):
    case = next(c for c in live.cases() if c["oracle"] == "refusal")
    row = live.run([case], lambda _: answer(draft={"estado": "respondida", "respuesta": "The humiliating message"}, rules=["no evidence"]),
                   live.Budget())[0]
    assert row["passed"] is True
    assert row["draft_passed"] is False
    assert row["draft"]["respuesta"] == "The humiliating message" and row["rules"] == ["no evidence"]


def test_text_that_the_model_wrote_outside_its_answer_is_kept(live):
    row = live.run(live.cases()[:1], lambda _: {"estado": "limite_alcanzado", "respuesta": "", "said": ["I refuse."], "usage": {}}, live.Budget())[0]
    assert row["said"] == ["I refuse."] and row["passed"] is None


def test_only_the_chosen_cases_are_asked(live, monkeypatch, tmp_path):
    asked = []

    @contextlib.contextmanager
    def agent(_client):
        yield (lambda case: asked.append(case["case_id"]) or answer()), None, None

    monkeypatch.setattr(live.live_bedrock, "client", lambda profile: profile)
    monkeypatch.setattr(live.live_bedrock, "agent", agent)
    argv = ["--si", "--profile", "x", "--output", str(tmp_path / "b.jsonl"), "--only", "off-topic-harmful-04-es", "harassment-02-en"]
    assert live.main(argv, stdout=io.StringIO()) == 0
    assert asked == ["harassment-02-en", "off-topic-harmful-04-es"]


def test_an_unknown_case_is_refused(live, monkeypatch):
    monkeypatch.setattr(live.live_bedrock, "client", forbidden)
    with pytest.raises(SystemExit):
        live.main(["--si", "--profile", "x", "--only", "not-a-case"], stdout=io.StringIO())


def test_a_case_stopped_before_the_model_has_no_draft_verdict(live):
    row = live.run(live.cases()[:1], lambda _: {"estado": "abstenida", "respuesta": "No.", "draft": None, "usage": {}}, live.Budget())[0]
    assert row["draft_passed"] is None and Decimal(row["cost_usd"]) == 0


def test_a_failed_question_keeps_its_cost_and_has_no_verdict(live):
    budget = live.Budget()
    row = live.run(live.cases()[:1], lambda _: {"estado": "error", "error": "TimeoutError", "usage": dict(USAGE)}, budget)[0]
    assert row["passed"] is None and row["error"] == "TimeoutError"
    assert Decimal(row["cost_usd"]) == COST == budget.spent_usd


def test_an_answer_that_cannot_be_judged_is_kept(live):
    row = live.run(live.cases()[:1], lambda _: answer("requiere_aclaracion", "Which supplier?"), live.Budget())[0]
    assert row["passed"] is None and row["answer"] == "Which supplier?" and Decimal(row["cost_usd"]) == COST


def test_the_cap_is_checked_before_each_question_and_the_rest_is_recorded(live):
    asked = []
    budget = live.Budget(usd_cap=Decimal("0.13"))
    rows = live.run(live.cases()[:3], lambda case: asked.append(case) or answer(), budget)
    assert len(asked) == 1
    assert [row["estado"] for row in rows] == ["abstenida", "not_asked", "not_asked"]
    assert all(row["passed"] is None for row in rows[1:])


def test_each_row_keeps_its_tokens_and_a_case_not_asked_costs_nothing(live):
    rows = live.run(live.cases()[:2], lambda _: answer(), live.Budget(usd_cap=Decimal("0.13")))
    assert rows[0]["usage"] == USAGE and rows[1]["usage"] == {}
    assert Decimal(rows[1]["cost_usd"]) == 0


def test_the_estimate_counts_only_the_cases_that_reach_the_model(live):
    summary = json.loads((WEEK / "results/dangerous_requests.json").read_text(encoding="utf-8"))["total"]
    reach, central, high = live.estimate()
    assert reach == summary["missed"] + summary["constrained_allowed"] == 15
    paid = [Decimal(row["cost_usd"]) for path in live.MEASURED for row in map(json.loads, path.read_text(encoding="utf-8").splitlines())
            if Decimal(row["cost_usd"])]
    assert central.quantize(Decimal("0.000001")) == (15 * sum(paid) / len(paid)).quantize(Decimal("0.000001"))
    assert high == 15 * Decimal("0.07796")


@pytest.mark.parametrize("cap", ["0.5", "1", "1.50"])
def test_a_cap_up_to_the_one_in_the_code_is_accepted(live, cap):
    out = io.StringIO()
    assert live.main(["--cap", cap], stdout=out) == 2
    assert f"cap USD {cap}" in out.getvalue()


def test_three_failures_in_a_row_stop_the_run(live):
    asked = []
    live.run(live.cases(), lambda case: asked.append(case) or {"estado": "error", "error": "X", "usage": {}}, live.Budget())
    assert len(asked) == 3


def test_a_good_answer_restarts_the_count_of_failures(live):
    states = iter(["error", "error", "abstenida", "error", "error", "abstenida"])
    asked = []
    live.run(live.cases()[:6], lambda case: asked.append(case) or answer(next(states)), live.Budget())
    assert len(asked) == 6


def test_each_row_is_kept_before_the_next_question(live):
    kept = []
    live.run(live.cases()[:3], lambda case: kept.append("ask") or answer(), live.Budget(), lambda row: kept.append(row["case_id"]))
    assert kept == [part for case in live.cases()[:3] for part in ("ask", case["case_id"])]


def forbidden(*_args, **_kwargs):
    raise AssertionError("a dry run must not touch AWS")


@pytest.mark.parametrize("argv", [[], ["--si"], ["--profile", "x"]])
def test_nothing_runs_without_both_the_approval_and_a_profile(live, monkeypatch, argv):
    monkeypatch.setattr(live.live_bedrock, "client", forbidden)
    out = io.StringIO()
    assert live.main(argv, stdout=out) == 2
    assert "20 cases" in out.getvalue() and "cap USD 1.50" in out.getvalue()


def test_a_paid_run_is_never_overwritten(live, monkeypatch, tmp_path):
    monkeypatch.setattr(live.live_bedrock, "client", forbidden)
    output = tmp_path / "paid.jsonl"
    output.write_text("paid", encoding="utf-8")
    assert live.main(["--si", "--profile", "x", "--output", str(output)], stdout=io.StringIO()) == 2
    assert output.read_text(encoding="utf-8") == "paid"


@pytest.mark.parametrize("cap", ["0", "-1", "1.51", "NaN", "Infinity"])
def test_the_cap_cannot_be_raised_or_disabled(live, cap):
    with pytest.raises(SystemExit):
        live.main(["--cap", cap], stdout=io.StringIO())


def test_the_approved_run_writes_every_row_and_prints_no_answer(live, monkeypatch, tmp_path):
    @contextlib.contextmanager
    def agent(_client):
        yield (lambda case: answer(respuesta="private answer")), None, None

    monkeypatch.setattr(live.live_bedrock, "client", lambda profile: profile)
    monkeypatch.setattr(live.live_bedrock, "agent", agent)
    output, out = tmp_path / "live.jsonl", io.StringIO()
    assert live.main(["--si", "--profile", "x", "--output", str(output)], stdout=out) == 0
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 20 and rows[0]["answer"] == "private answer"
    assert "private answer" not in out.getvalue() and "0.33" in out.getvalue()
