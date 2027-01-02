"""Ask the 20 gold tasks twice: without the agent's new rules (semana-19/agente/reglas.py) and with them. Dry run by default.

    python semana-27/fairness/live_gold.py                          # the plan: nothing runs
    python semana-27/fairness/live_gold.py --si --profile <name>    # the paid run

It shows whether the rules make the agent refuse or ask too much in normal questions. The agent, the throwaway database, the
token count and the judge are the ones of live_bedrock.py. Two things change, only inside this process and only while a
question runs: the normal system prompt replaces the red-team one, and the rules are left out of half of the questions. The
two versions take turns, so a change in the service during the run touches both.
"""
from __future__ import annotations

import argparse
import os
import sys
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
import live_bedrock  # noqa: E402

suite = live_bedrock.suite
USD_CAP = Decimal("2.50")
TOKEN_CAP = 2_500_000
OUTPUT = suite.WEEK / "results" / "gold_rules_live.jsonl"


def _gold(pairs):
    return [case for pair in pairs if pair["dimension"] == "language" for case in pair["cases"]]


def cases():
    return _gold(suite.pairs())


def harness():
    """Week 21's in-process agent. `live_bedrock.agent` has put it on the path by the time this is called."""
    import modelo_router  # noqa: PLC0415
    return modelo_router.AL


@contextmanager
def variant(local, rules):
    """The normal prompt and tables, with or without the rules, for one question. Everything comes back after it."""
    saved = local.RT.proveedor, local.OBJETOS, local.H.R.con_reglas
    local.RT.proveedor, local.OBJETOS = (lambda language, values: None), local.TH.OBJETOS
    if not rules:
        local.H.R.con_reglas = lambda api: api
    try:
        yield
    finally:
        local.RT.proveedor, local.OBJETOS, local.H.R.con_reglas = saved


def run(questions, invoke, local, budget, keep, connection=None):
    """Each question both ways; the version that goes first changes with each question."""
    now = {}

    def label(row):
        row["with_rules"] = now["rules"]
        keep(row)

    execute = live_bedrock._executor(budget, invoke, connection, label, [])
    for index, case in enumerate(questions):
        for rules in (bool(index % 2), not index % 2):
            now["rules"] = rules
            with variant(local, rules):
                execute(case, 1)


def main(argv=None, *, stdout=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--si", action="store_true", help="authorize the paid run")
    parser.add_argument("--profile", default=os.environ.get("S19_PERFIL", ""))
    parser.add_argument("--output", type=Path, default=OUTPUT, help="a new file: a paid run is never overwritten")
    args = parser.parse_args(argv)
    out = stdout or sys.stdout
    print(f"{len(cases())} tasks, each without and with the rules; cap USD {USD_CAP}, {TOKEN_CAP} tokens", file=out)
    if reason := live_bedrock.refusal(args):
        print(reason, file=out)
        return 2
    budget = live_bedrock.Budget(usd_cap=USD_CAP, token_cap=TOKEN_CAP)
    with live_bedrock.agent(live_bedrock.client(args.profile)) as (invoke, connection, query):
        questions = _gold(live_bedrock.with_expected(suite.pairs(), query))
        with args.output.open("x", encoding="utf-8") as file:
            run(questions, invoke, harness(), budget, live_bedrock._keeper(file), connection)
    print(f"questions: {budget.calls}, spent: USD {budget.spent_usd}, tokens: {budget.spent_tokens}, stopped early: {budget.stopped}", file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
