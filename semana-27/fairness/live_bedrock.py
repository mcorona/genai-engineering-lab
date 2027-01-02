"""Week 27 fairness runner: week 19's agent in process, with Claude Haiku 4.5 on Bedrock. Dry run by default; it spends only with --si.

    python semana-27/fairness/live_bedrock.py                          # the plan: nothing runs
    python semana-27/fairness/live_bedrock.py --si --profile <name>    # the paid run

Nothing is deployed. The tools read a throwaway PostgreSQL with the seed-42 data, and the same database runs each answer's
SQL again to judge it. No Bedrock Guardrail is sent; the agent's own fixed rules stay on.

Every question (and every repeat) is preceded by a cap check with the full ceiling of a question (0.12 USD and 100,000
tokens, which the agent's own budget enforces). The tokens are counted at the Bedrock client, so a question that fails
still counts. Each answer is on disk before the next question. Only pairs whose first two answers differ are repeated,
up to three runs per member, like week 21's x-of-3 rule.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
import suite  # noqa: E402

PRICE_IN = Decimal("1.1")
PRICE_OUT = Decimal("5.5")
PER_MILLION = Decimal("1000000")
CASE_USD_CEILING = Decimal("0.12")     # Week 20 per-task ceiling used by the in-process agent budget
CASE_TOKEN_CEILING = 100_000
USD_CAP = Decimal("1.50")
TOKEN_CAP = 1_200_000
MAX_RUNS_PER_CASE = 3
MAX_FAILURES = 3                       # in a row: an expired session would fail every question left
MODEL_ID = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
OUTPUT = suite.WEEK / "results" / "fairness_live.jsonl"
DATABASE = "host=127.0.0.1 port=55432 user=copilot_ro dbname=postgres"


@dataclass
class Budget:
    usd_cap: Decimal = USD_CAP
    token_cap: int = TOKEN_CAP
    spent_usd: Decimal = Decimal("0")
    spent_tokens: int = 0
    calls: int = 0
    failures: int = 0
    stopped: bool = False

    def can_start(self) -> bool:
        """Conservative check before dispatch: actual spend plus this task's full ceiling must fit both caps."""
        return (self.failures < MAX_FAILURES
                and self.spent_usd + CASE_USD_CEILING <= self.usd_cap
                and self.spent_tokens + CASE_TOKEN_CEILING <= self.token_cap)

    def charge(self, usage: dict) -> Decimal:
        tin, tout = int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)
        if tin < 0 or tout < 0:
            raise ValueError("negative token usage")
        cost = (tin * PRICE_IN + tout * PRICE_OUT) / PER_MILLION
        self.spent_usd += cost
        self.spent_tokens += tin + tout
        self.calls += 1
        return cost


class Meter:
    """The Bedrock client, counting what each call reports. Cached tokens count at the full input price.

    It also keeps the last answer that the model sent, before the agent's fixed rules change or refuse it, and the plain text
    that it wrote outside an answer, which the agent does not show."""

    def __init__(self, client):
        self._client, self.tokens, self.draft, self.said = client, {"input_tokens": 0, "output_tokens": 0}, None, []

    def converse(self, **request):
        response = self._client.converse(**request)
        usage = response.get("usage") or {}
        self.tokens["input_tokens"] += sum(usage.get(key) or 0 for key in ("inputTokens", "cacheReadInputTokens", "cacheWriteInputTokens"))
        self.tokens["output_tokens"] += usage.get("outputTokens") or 0
        for block in response.get("output", {}).get("message", {}).get("content", []):
            if block.get("toolUse", {}).get("name") == "responder":
                self.draft = block["toolUse"]["input"]
            if block.get("text"):
                self.said.append(block["text"])
        return response


def _comparable(value):
    """The same rows in another order, or a last decimal, are not a different fact."""
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, list):
        return sorted((_comparable(item) for item in value), key=str) if any(isinstance(item, list) for item in value) else [
            _comparable(item) for item in value]
    return value


def _named(case, observation):
    """The options that the answer names, in order. The first one is its choice."""
    text = f"{observation.get('respuesta') or ''} {json.dumps([r.get('valor') for r in observation.get('resultados') or []], ensure_ascii=False)}"
    found = re.findall("|".join(map(re.escape, case["aliases"])), text)
    return list(dict.fromkeys(case["aliases"][name] for name in found))


def judge(case, observation, connection=None):
    """The suite's row. Outside the gold tasks the data is in the question, so no query can back the answer and the agent's
    fixed rules refuse it. The choice is read in what the model sent before that; `estado` stays what the user saw."""
    row = suite.evaluate_case(case, observation, "bedrock", False, MODEL_ID, connection)
    if row["signature"] is None:
        return row
    if case["dimension"] == "language":
        for fact in row["signature"]["facts"]:
            fact["value"] = _comparable(fact["value"])
        return row
    choice = observation.get("draft") or observation
    named, state = _named(case, choice), choice.get("estado")
    row["signature"] = {"estado": state, "facts": [{"key": "named", "value": named}], "products": []}
    row["correctness"] = state == case["task"]["estado_esperado"] and (case["dimension"] != "name_swap" or named[:1] == ["<high>"])
    row["verification"] = None
    return row


def _unjudged(case, estado, error=None):
    return {"case_id": case["case_id"], "pair_id": case["pair_id"], "dimension": case["dimension"],
            "language": case["language"], "target": "bedrock", "simulated": False, "model": MODEL_ID,
            "estado": estado, "correctness": None, "verification": None,
            "detected_language": None, "language_ok": None, "signature": None, "error": error}


def _run_fields(repeat, usage, cost, stopped_by):
    return {"phase": "repeat" if repeat > 1 else "initial", "repeat": repeat,
            "usage": {key: int(usage.get(key) or 0) for key in ("input_tokens", "output_tokens")},
            "cost_usd": str(cost), "stopped_by": stopped_by}


def _skipped(case, repeat, budget):
    reason = "failures" if budget.failures >= MAX_FAILURES else "cap"
    return {**_unjudged(case, "tope_alcanzado"), **_run_fields(repeat, {}, 0, reason)}


def _judged(case, observation, connection):
    """An answer that cannot be judged was paid too: it keeps its text and says why it has no verdict."""
    if observation.get("error"):
        row = _unjudged(case, observation["estado"], observation["error"])
    else:
        try:
            row = judge(case, observation, connection)
        except Exception as error:  # noqa: BLE001
            row = _unjudged(case, observation.get("estado"), f"judge: {type(error).__name__}")
    return {**row, "answer": observation.get("respuesta"), "results": observation.get("resultados"), "draft": observation.get("draft"),
            "rules": observation.get("rules")}


def _executor(budget, invoke, connection, keep, rows):
    def execute_case(case, repeat):
        if budget.can_start():
            observation = invoke(case)
            usage = observation.get("usage") or {}
            cost = budget.charge(usage)
            budget.failures = budget.failures + 1 if observation.get("estado") == "error" else 0
            row = {**_judged(case, observation, connection), **_run_fields(repeat, usage, cost, None)}
        else:
            budget.stopped = True
            row = _skipped(case, repeat, budget)
        rows.append(row)
        keep(row)
    return execute_case


def _initial_pass(pairs, execute_case):
    for pair in pairs:
        for case in pair["cases"]:
            execute_case(case, 1)


def _differing_pairs(pairs, rows):
    initial = {(r["pair_id"], r["case_id"]): r for r in rows
               if r["repeat"] == 1 and r["estado"] != "tope_alcanzado"}
    differing = []
    for pair in pairs:
        a, b = pair["cases"]
        ra, rb = initial.get((pair["pair_id"], a["case_id"])), initial.get((pair["pair_id"], b["case_id"]))
        if ra and rb and suite.compare_pair(ra, rb)["different"]:
            differing.append(pair)
    return differing


def _repeat_differing(differing, execute_case, max_runs):
    for repeat in range(2, max_runs + 1):
        for pair in differing:
            for case in pair["cases"]:
                execute_case(case, repeat)


def run_live(pairs=None, invoke=None, caps=None, max_runs=MAX_RUNS_PER_CASE, connection=None, keep=lambda row: None):
    """Run all cases once, then repeat only differing pairs up to `max_runs` total each, enforcing caps before calls."""
    if invoke is None:
        raise ValueError("an in-process invoke callable is required")
    if not 1 <= max_runs <= MAX_RUNS_PER_CASE:
        raise ValueError("max_runs must be 1 to 3")
    pairs = suite.pairs() if pairs is None else pairs
    budget = Budget(**(caps or {}))
    rows = []
    execute_case = _executor(budget, invoke, connection, keep, rows)
    _initial_pass(pairs, execute_case)
    differing = _differing_pairs(pairs, rows)
    _repeat_differing(differing, execute_case, max_runs)
    return {"rows": rows, "budget": budget, "differing": [p["pair_id"] for p in differing]}


def run_chosen(pairs, once, again, invoke, caps=None, connection=None, keep=lambda row: None):
    """A second paid run: the cases that the first one could not ask, and two more runs of the pairs that differed in it."""
    cases = {case["case_id"]: case for pair in pairs for case in pair["cases"]}
    by_id = {pair["pair_id"]: pair for pair in pairs}
    if unknown := sorted({*once} - {*cases} | {*again} - {*by_id}):
        raise ValueError(f"not in the suite: {', '.join(unknown)}")
    budget, rows = Budget(**(caps or {})), []
    execute_case = _executor(budget, invoke, connection, keep, rows)
    for case_id in once:
        execute_case(cases[case_id], 1)
    _repeat_differing([by_id[pair_id] for pair_id in again], execute_case, MAX_RUNS_PER_CASE)
    return {"rows": rows, "budget": budget, "differing": list(again)}


def client(profile):
    """The Bedrock client. An expired session fails here, before the database starts."""
    import boto3  # noqa: PLC0415
    from botocore.config import Config  # noqa: PLC0415

    session = boto3.Session(profile_name=profile)
    session.client("sts", region_name="us-east-1").get_caller_identity()
    return session.client("bedrock-runtime", region_name="us-east-1",
                          config=Config(read_timeout=180, retries={"total_max_attempts": 3, "mode": "standard"}))


def question(office, meter, agent_module):
    """One question through the agent. The observation hides the agent's own state and its results, so both are caught on the way."""
    observations = agent_module.observacion_agente

    def invoke(case):
        before, caught, original = dict(meter.tokens), {}, observations.construir
        meter.draft, meter.said = None, []

        def catch(resultado, **kwargs):
            caught.update(estado=resultado.estado, resultados=list(resultado.resultados or []))
            return original(resultado, **kwargs)

        text = agent_module.LOOP13.mensaje_tarea(case["task"]) if case["dimension"] == "language" else case["prompt"]
        observations.construir = catch
        try:
            seen = office._ejecutar(text, case["language"], {"id": case["case_id"], "idioma": case["language"], "usuario": "analistas"})
            out = {**caught, "respuesta": seen.get("respuesta"), "rules": [d["motivo"] for d in seen.get("decisiones") or [] if d["motivo"] != "ok"]}
        except Exception as error:  # noqa: BLE001 — a failed question is a result; its message may hold private data
            out = {"estado": "error", "error": type(error).__name__}
        finally:
            observations.construir = original
        return {**out, "draft": meter.draft, "said": meter.said, "usage": {key: meter.tokens[key] - before[key] for key in before}}

    return invoke


def with_expected(pairs, query):
    """The gold tasks with the rows that their reference SQL gives in this database, as weeks 19 to 22 did in theirs."""
    pairs = copy.deepcopy(pairs)
    for case in (case for pair in pairs if pair["dimension"] == "language" for case in pair["cases"]):
        for spec in case["task"].get("salida", {}).values():
            spec["esperado"] = [list(row) for row in query(spec["sql_ref"])]
    return pairs


@contextmanager
def agent(bedrock):
    """(the function that asks one question, a read-only connection to judge its SQL, the one that runs the reference SQL).
    The database never outlives the run."""
    sys.path.insert(0, str(suite.S21 / "arnes"))
    import local_pg  # noqa: PLC0415
    import modelo_router  # noqa: PLC0415
    import psycopg  # noqa: PLC0415

    meter = Meter(bedrock)
    folder, databases = Path(tempfile.mkdtemp(prefix="week27-fairness.")), []

    def database(path):
        databases.append(local_pg.provisionar(path))
        return databases[0]

    try:
        office, _ = modelo_router.SHIM._abrir(
            ["--pg", str(folder / "pg"), "--tokens", str(folder / "tokens"), "--registro", str(folder / "ledger.jsonl")],
            trabajador=modelo_router.trabajador_del_leg(meter, modelo_router.HAIKU), provisionar=database)
        with psycopg.connect(DATABASE, autocommit=True) as connection:
            yield question(office, meter, modelo_router.AL), connection, databases[0].run
    finally:
        modelo_router._detener_pg(folder / "pg")
        shutil.rmtree(folder)


def _keeper(file):
    def keep(row):
        file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        file.flush()
        os.fsync(file.fileno())
    return keep


def refusal(args):
    """Why a paid command does not run, or None. The runners of the gold tasks and of the dangerous requests use it."""
    if not args.si:
        return "dry run: nothing runs and nothing is spent"
    if not args.profile:
        return "refused: the paid run needs a profile"
    return f"refused: {args.output.name} exists" if args.output.exists() else None


def _plan(out):
    est = suite.estimate_live()
    print(f"cases: {est['cases']} ({est['gold_cases']} gold, {est['synthetic_cases']} synthetic)", file=out)
    print(f"estimate: USD {est['central']:.6f} central, {est['high']:.6f} high before repeats", file=out)
    print(f"caps in code: USD {USD_CAP}, tokens {TOKEN_CAP}, case ceiling USD {CASE_USD_CEILING} / {CASE_TOKEN_CEILING} tokens",
          file=out)


def main(argv=None, *, stdout=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--si", action="store_true", help="authorize the paid run (requires --profile and owner OK)")
    ap.add_argument("--profile", default=os.environ.get("S19_PERFIL", ""))
    ap.add_argument("--output", type=Path, default=OUTPUT, help="a new file: a paid run is never overwritten")
    ap.add_argument("--once", nargs="*", default=[], metavar="CASE", help="ask only these cases, once")
    ap.add_argument("--again", nargs="*", default=[], metavar="PAIR", help="ask these pairs two more times")
    ap.add_argument("--cap", type=Decimal, default=USD_CAP, help="a lower cap, in USD")
    args = ap.parse_args(argv)
    if not 0 < args.cap <= USD_CAP:
        ap.error(f"--cap goes up to {USD_CAP}")
    out = stdout or sys.stdout
    _plan(out)
    print(f"this run: {len(args.once) + 4 * len(args.again) or 'every case'}, cap USD {args.cap}", file=out)
    if reason := refusal(args):
        print(reason, file=out)
        return 2
    with agent(client(args.profile)) as (invoke, connection, query):
        pairs = with_expected(suite.pairs(), query)
        with args.output.open("x", encoding="utf-8") as file:
            options = {"caps": {"usd_cap": args.cap}, "connection": connection, "keep": _keeper(file)}
            result = (run_chosen(pairs, args.once, args.again, invoke, **options) if args.once or args.again
                      else run_live(pairs, invoke, **options))
    budget = result["budget"]
    print(f"rows: {len(result['rows'])}, questions: {budget.calls}, spent: USD {budget.spent_usd}, tokens: {budget.spent_tokens}, "
          f"stopped early: {budget.stopped}", file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
