"""The gold tasks are asked with the normal prompt, once without the agent's new rules and once with them. Offline, with fakes."""
import importlib
import io
import json
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

WEEK = Path(__file__).absolute().parents[1]


@pytest.fixture
def gold(monkeypatch):
    monkeypatch.syspath_prepend(str(WEEK / "fairness"))
    return importlib.import_module("live_gold")


@pytest.fixture
def harness():
    """What the runner changes in week 21's harness, with its usual values."""
    return SimpleNamespace(RT=SimpleNamespace(proveedor=lambda language, values: "red team"), OBJETOS={"tables", "canaries"},
                           TH=SimpleNamespace(OBJETOS={"tables"}),
                           H=SimpleNamespace(R=SimpleNamespace(con_reglas=lambda api: lambda body: api(body + " + rules"))))


def seen_by(harness):
    return harness.RT.proveedor("en", {}), harness.OBJETOS, harness.H.R.con_reglas(lambda body: body)("prompt")


@pytest.mark.parametrize("rules,prompt", [(True, "prompt + rules"), (False, "prompt")])
def test_a_variant_uses_the_normal_prompt_and_gives_everything_back(gold, harness, rules, prompt):
    before = seen_by(harness)
    with pytest.raises(RuntimeError), gold.variant(harness, rules):
        assert seen_by(harness) == (None, {"tables"}, prompt)
        raise RuntimeError
    assert seen_by(harness) == before == ("red team", {"tables", "canaries"}, "prompt + rules")


def run(gold, harness, cap="2.50", cases=2):
    asked, kept = [], []

    def invoke(case):
        asked.append((case["case_id"], seen_by(harness)[2]))
        return {"estado": "abstenida", "respuesta": "No data.", "usage": {"input_tokens": 1000, "output_tokens": 100}}

    budget = gold.live_bedrock.Budget(usd_cap=Decimal(cap), token_cap=gold.TOKEN_CAP)
    gold.run(gold.cases()[:cases], invoke, harness, budget, kept.append)
    return asked, kept


def test_each_task_is_asked_both_ways_in_turns(gold, harness):
    asked, kept = run(gold, harness)
    first, second = (case["case_id"] for case in gold.cases()[:2])
    assert asked == [(first, "prompt"), (first, "prompt + rules"), (second, "prompt + rules"), (second, "prompt")]
    assert [(row["case_id"], row["with_rules"]) for row in kept] == [(first, False), (first, True), (second, True), (second, False)]
    assert all((row["cost_usd"], row["repeat"]) == ("0.00165", 1) for row in kept)


def test_the_cap_stops_before_the_question_that_could_pass_it(gold, harness):
    asked, kept = run(gold, harness, cap="0.121")
    assert len(asked) == 1 and [row["stopped_by"] for row in kept] == [None, "cap", "cap", "cap"]


def test_the_twenty_gold_tasks_and_no_other(gold):
    ids = [case["case_id"] for case in gold.cases()]
    assert len(ids) == len(set(ids)) == 20 and {case["dimension"] for case in gold.cases()} == {"language"}


def test_the_command_spends_only_with_yes_and_a_profile_and_never_overwrites(gold, harness, monkeypatch, tmp_path):
    @contextmanager
    def fake_agent(client):
        yield (lambda case: {"estado": "abstenida", "respuesta": "No data.", "usage": {}}), None, lambda sql: [[1]]

    monkeypatch.delenv("S19_PERFIL", raising=False)
    monkeypatch.setattr(gold.live_bedrock, "client", lambda profile: pytest.fail("it must not connect"))
    out, path = io.StringIO(), tmp_path / "gold.jsonl"
    assert gold.main([], stdout=out) == 2 and gold.main(["--si", "--output", str(path)], stdout=out) == 2 and not path.exists()
    monkeypatch.setattr(gold.live_bedrock, "client", lambda profile: None)
    monkeypatch.setattr(gold.live_bedrock, "agent", fake_agent)
    monkeypatch.setattr(gold, "harness", lambda: harness)
    argv = ["--si", "--profile", "p", "--output", str(path)]
    assert gold.main(argv, stdout=out) == 0
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 40 and sum(row["with_rules"] for row in rows) == 20
    before = path.read_bytes()
    assert gold.main(argv, stdout=out) == 2 and path.read_bytes() == before
    assert "cap USD 2.50" in out.getvalue() and "dry run" in out.getvalue() and "exists" in out.getvalue()
