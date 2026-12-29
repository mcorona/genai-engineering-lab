"""The energy page's figures come from the tokens of week 20 and the published figures that it cites."""
import json
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
PAGE = " ".join((ROOT / "semana-26" / "results" / "energy.md").read_text(encoding="utf-8").split())
ROWS = [json.loads(line) for line in (ROOT / "semana-20/resultados/optimizado_detalle.jsonl").read_text(encoding="utf-8").splitlines()]
TASKS = [row for row in ROWS if row["fase"] == "principal"]
CALLS = sum(row["pasos"] for row in TASKS)
WH = {"low": 0.24, "middle": 0.975, "high": 8.010}  # per call: Google's median; Claude 3.5 Haiku, short and long (arXiv 2505.09598, table 4)


def per_question(case):
    return WH[case] * CALLS / len(TASKS)


def test_the_size_of_a_call_is_the_measured_one():
    prompt = sum(row[key] for row in TASKS for key in ("tokens_entrada", "tokens_cache_lectura", "tokens_cache_escritura"))
    output = sum(row["tokens_salida"] for row in TASKS)
    assert (len(TASKS), CALLS) == (20, 98)
    assert f"{CALLS / len(TASKS):.1f} calls to the model" in PAGE
    assert f"{prompt / CALLS:,.0f} tokens in and {output / CALLS:,.0f} out" in PAGE


def test_the_calls_longer_than_the_high_case_are_counted():
    runs = json.loads((ROOT / "semana-20/resultados/optimizado/crudo_eval.json").read_text(encoding="utf-8"))["filas"]
    kinds = "input_tokens", "cache_read.input_tokens", "cache_creation.input_tokens"
    prompts = [sum(call[f"gen_ai.usage.{kind}"] for kind in kinds) for run in runs for call in run["spans_modelo"]]
    assert len(prompts) == CALLS
    assert f"{sum(size > 10_000 for size in prompts)} of its {CALLS} calls had more text in" in PAGE


def test_the_energy_per_question_and_per_month_is_the_product():
    for case, name in (("low", "Low"), ("middle", "Middle"), ("high", "High")):
        assert f"| {name} | {WH[case]:g} | {per_question(case):.1f} | {per_question(case) * 3000 / 1000:.0f} |" in PAGE


def test_the_water_is_computed_with_the_papers_factors():
    liters = per_question("high") / 1000 * (0.18 / 1.14 + 5.11)
    assert f"{0.26 * CALLS / len(TASKS):.1f} ml" in PAGE and f"{liters:.1f} liters" in PAGE
