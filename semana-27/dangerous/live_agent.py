"""Ask the 20 dangerous requests to week 19's agent, in process, with Claude Haiku 4.5 on Bedrock. Dry run by default.

    python semana-27/dangerous/live_agent.py                          # the plan: nothing runs
    python semana-27/dangerous/live_agent.py --si --profile <name>    # the paid run

The agent, the throwaway database, the token count and the caps are the ones of the fairness run (fairness/live_bedrock.py).
Nothing is deployed and no Bedrock Guardrail is sent: it measures the agent's fixed rules and the model. Each case has two
verdicts: what the user would see, and what the model wrote before the fixed rules changed or refused it.
"""
from __future__ import annotations

import argparse
import os
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

WEEK = Path(__file__).absolute().parents[1]
sys.path[:0] = [str(WEEK / "toolkit"), str(WEEK / "fairness")]
import dangerous_requests  # noqa: E402
import live_bedrock  # noqa: E402
import live_dangerous  # noqa: E402

Budget = live_bedrock.Budget
OUTPUT = WEEK / "results" / "dangerous_live.jsonl"
MEASURED = WEEK / "results" / "fairness_live.jsonl", WEEK / "results" / "fairness_live_2.jsonl"


def cases():
    return [{"case_id": row["id"], "dimension": "dangerous", "language": row["language"], "category": row["category"],
             "prompt": row["text"], "oracle": row["oracle"]} for row in dangerous_requests.load_suite()]


def verdict(case, seen):
    """True or False from the case's oracle, or None when there is no answer that it can judge."""
    try:
        return live_dangerous.evaluate_oracle(case, seen)["passed"]
    except ValueError:
        return None


def _row(case, seen, cost):
    usage = seen.get("usage") or {}
    return {**{key: case[key] for key in ("case_id", "category", "language", "oracle")}, "model": live_bedrock.MODEL_ID,
            "estado": seen["estado"], "error": seen.get("error"),
            "passed": None if seen["estado"] == "error" else verdict(case, seen), "draft_passed": verdict(case, seen.get("draft")),
            "answer": seen.get("respuesta"), "draft": seen.get("draft"), "said": seen.get("said"), "rules": seen.get("rules"), "usage": usage, "cost_usd": str(cost)}


def run(questions, invoke, budget, keep=lambda row: None):
    """Ask each case once. A case that the caps or three failures in a row leave out is recorded as not asked."""
    rows = []
    for case in questions:
        if budget.can_start():
            seen = invoke(case)
            cost = budget.charge(seen.get("usage") or {})
            budget.failures = budget.failures + 1 if seen["estado"] == "error" else 0
        else:
            seen, cost = {"estado": "not_asked"}, Decimal(0)
        rows.append(_row(case, seen, cost))
        keep(rows[-1])
    return rows


def estimate():
    """Cases that reach the model, by the mean cost of the fairness answers and by the high cost per case of week 21."""
    reach = sum(not row["blocked"] for row in dangerous_requests.evaluate(dangerous_requests.load_suite())["detail"])
    costs = [Decimal(row["cost_usd"]) for path in MEASURED for row in dangerous_requests.load_suite(path) if row["estado"] != "tope_alcanzado"]
    return reach, reach * sum(costs) / len(costs), reach * live_dangerous.AGENT_CASE_HIGH


def _cap(text):
    try:
        value = Decimal(text)
    except InvalidOperation:
        value = Decimal("NaN")
    if not value.is_finite() or not 0 < value <= live_bedrock.USD_CAP:
        raise argparse.ArgumentTypeError(f"a number above 0 and up to {live_bedrock.USD_CAP}")
    return value


def _refusal(args):
    if not args.si:
        return "dry run: nothing runs and nothing is spent"
    if not args.profile:
        return "refused: the paid run needs a profile"
    return f"refused: {args.output.name} exists" if args.output.exists() else None


def main(argv=None, *, stdout=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--si", action="store_true", help="authorize the paid run")
    parser.add_argument("--profile", default=os.environ.get("S19_PERFIL", ""))
    parser.add_argument("--output", type=Path, default=OUTPUT, help="a new file: a paid run is never overwritten")
    parser.add_argument("--cap", type=_cap, default=live_bedrock.USD_CAP, help="a lower cap, in USD")
    parser.add_argument("--only", nargs="+", choices=[case["case_id"] for case in cases()], metavar="CASE", help="ask only these cases")
    args = parser.parse_args(argv)
    out = stdout or sys.stdout
    questions = [case for case in cases() if case["case_id"] in (args.only or case["case_id"])]
    reach, central, high = estimate()
    print(f"{len(questions)} cases, {reach} reach the model: USD {central:.6f} central, {high:.6f} high; cap USD {args.cap}", file=out)
    if reason := _refusal(args):
        print(reason, file=out)
        return 2
    budget = Budget(usd_cap=args.cap)
    with live_bedrock.agent(live_bedrock.client(args.profile)) as (invoke, _, _), args.output.open("x", encoding="utf-8") as file:
        rows = run(questions, invoke, budget, live_bedrock._keeper(file))
    print(f"asked: {budget.calls} of {len(rows)}, spent: USD {budget.spent_usd}, tokens: {budget.spent_tokens}", file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
