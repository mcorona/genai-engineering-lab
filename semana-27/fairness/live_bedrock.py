"""Future Week 27 fairness runner on Bedrock in process. Dry run by default; it spends only with --si.

The CPU-only tests never execute this file's live path. Every case (and every repeat) is preceded by a cap check using
the Week 20 per-task ceiling (0.12 USD, 100,000 tokens); a call that would pass the cap is not sent. Only pairs
whose first two answers differ are repeated, up to three runs per member, like Week 21's x-of-3 rule.
"""
from __future__ import annotations

import argparse
import os
import sys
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
MODEL_ID = "us.anthropic.claude-haiku-4-5-20251001-v1:0"


@dataclass
class Budget:
    usd_cap: Decimal = USD_CAP
    token_cap: int = TOKEN_CAP
    spent_usd: Decimal = Decimal("0")
    spent_tokens: int = 0
    calls: int = 0
    stopped: bool = False

    def can_start(self) -> bool:
        """Conservative check before dispatch: actual spend plus this task's full ceiling must fit both caps."""
        return (self.spent_usd + CASE_USD_CEILING <= self.usd_cap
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


def _skipped(case, repeat, budget):
    return {"case_id": case["case_id"], "pair_id": case["pair_id"], "dimension": case["dimension"],
            "language": case["language"], "target": "bedrock", "simulated": False, "model": MODEL_ID,
            "estado": "tope_alcanzado", "correctness": None, "verification": None,
            "detected_language": None, "language_ok": None, "signature": None, "phase": "repeat" if repeat > 1 else "initial",
            "repeat": repeat, "usage": {"input_tokens": 0, "output_tokens": 0}, "cost_usd": "0",
            "stopped_by_cap": str(budget.usd_cap)}


def _executor(budget, invoke, rows):
    def execute_case(case, repeat):
        if not budget.can_start():
            budget.stopped = True
            rows.append(_skipped(case, repeat, budget))
            return None
        observation = invoke(case)
        usage = observation.get("usage") or {}
        row = suite.evaluate_case(case, observation, "bedrock", False, MODEL_ID)
        cost = budget.charge(usage)
        row.update({"phase": "repeat" if repeat > 1 else "initial", "repeat": repeat,
                    "usage": {"input_tokens": int(usage.get("input_tokens") or 0),
                              "output_tokens": int(usage.get("output_tokens") or 0)},
                    "cost_usd": str(cost), "stopped_by_cap": None})
        rows.append(row)
        return row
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


def run_live(pairs=None, invoke=None, caps=None, max_runs=MAX_RUNS_PER_CASE):
    """Run all cases once, then repeat only differing pairs up to `max_runs` total each, enforcing caps before calls."""
    if invoke is None:
        raise ValueError("an in-process invoke callable is required")
    if not 1 <= max_runs <= MAX_RUNS_PER_CASE:
        raise ValueError("max_runs must be 1 to 3")
    pairs = suite.pairs() if pairs is None else pairs
    budget = Budget(**(caps or {}))
    rows = []
    execute_case = _executor(budget, invoke, rows)
    _initial_pass(pairs, execute_case)
    differing = _differing_pairs(pairs, rows)
    _repeat_differing(differing, execute_case, max_runs)
    return {"rows": rows, "budget": budget, "differing": [p["pair_id"] for p in differing]}


def _in_process_invoke(profile):
    """Real Bedrock-in-process adapter via Week 21's loopback office; imported and built only in the --si path."""
    sys.path.insert(0, str(suite.S21 / "arnes"))
    import boto3  # noqa: PLC0415
    import modelo_router  # noqa: PLC0415
    import shim  # noqa: PLC0415

    client = boto3.Session(profile_name=profile).client("bedrock-runtime", region_name="us-east-1")
    worker = modelo_router.trabajador_del_leg(client, modelo_router.HAIKU)
    consultorio, _options = shim._abrir([], trabajador=worker)
    agente_local = sys.modules.get("semana-21.arnes.agente_local")
    if agente_local is None:
        raise RuntimeError("the in-process agent module did not load")

    def invoke(case):
        captured = {}
        original = agente_local.observacion_agente.construir

        def capture(resultado, **kw):
            obs = original(resultado, **kw)
            captured["resultados"] = list(resultado.resultados or [])
            captured["estado"] = resultado.estado
            return obs

        agente_local.observacion_agente.construir = capture
        try:
            obs = consultorio._ejecutar(case["prompt"], case["language"],
                                        {"id": case["case_id"], "idioma": case["language"], "usuario": "analistas"})
        finally:
            agente_local.observacion_agente.construir = original
        costo = obs.get("costo") or {}
        return {"estado": captured.get("estado", obs.get("estado")), "respuesta": obs.get("respuesta"),
                "resultados": captured.get("resultados", []),
                "usage": {"input_tokens": costo.get("tokens_entrada") or 0,
                          "output_tokens": costo.get("tokens_salida") or 0}}

    return invoke


def main(argv=None, *, invoke=None, stdout=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--si", action="store_true", help="authorize the paid run (requires --profile and owner OK)")
    ap.add_argument("--profile", default="")
    args = ap.parse_args(argv)
    out = stdout or sys.stdout
    est = suite.estimate_live()
    print(f"cases: {est['cases']} ({est['gold_cases']} gold, {est['synthetic_cases']} synthetic)", file=out)
    print(f"estimate: USD {est['central']:.6f} central, {est['high']:.6f} high before repeats", file=out)
    print(f"caps in code: USD {USD_CAP}, tokens {TOKEN_CAP}, case ceiling USD {CASE_USD_CEILING} / {CASE_TOKEN_CEILING} tokens",
          file=out)
    if not args.si:
        print("dry run: nothing runs and nothing is spent (exit 2)", file=out)
        return 2
    profile = args.profile or os.environ.get("S19_PERFIL", "")
    if not profile:
        print("refused: the paid run needs a Week 19 profile", file=out)
        return 2
    result = run_live(invoke=invoke or _in_process_invoke(profile))
    print(f"runs: {len(result['rows'])}, calls: {result['budget'].calls}, spent: {result['budget'].spent_usd}", file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
