"""The model card's figures are the ones in the result files of each run."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).absolute().parents[2]
CARD = (ROOT / "semana-26" / "results" / "model_card.md").read_text(encoding="utf-8")
RUNS = {
    "AWS, week 20": ("Claude Haiku 4.5", "semana-20/resultados/optimizado_detalle.jsonl"),
    "AWS, week 21": ("Claude Haiku 4.5", "semana-21/resultados/dorado_ronda2_detalle.jsonl"),
    "Google Cloud, week 22": ("Gemini 3.5 Flash", "semana-22/resultados/corrida_gcp_detalle.jsonl"),
    "AWS, week 26 live": ("Claude Haiku 4.5", "semana-26/results/live_aws/detail.jsonl"),

}


def tasks(path, language=None):
    rows = [json.loads(line) for line in (ROOT / path).read_text(encoding="utf-8").splitlines()]
    return [row for row in rows if row["fase"] == "principal" and language in (None, row["idioma"])]


def passed(path, language=None):
    rows = tasks(path, language)
    return f"{sum(row['exito'] for row in rows)} of {len(rows)}"


def in_spanish(text):
    words = re.findall(r"\w+", text.lower())
    return sum(word in {"de", "que", "los", "con", "para", "según"} for word in words) > sum(word in {"the", "of", "and", "is", "with", "to"} for word in words)


@pytest.mark.parametrize("run", RUNS)
def test_each_run_shows_its_tasks_passed_in_total_and_by_language(run):
    model, path = RUNS[run]
    assert f"| {run} | {model} | {passed(path)} | {passed(path, 'es')} | {passed(path, 'en')} |" in CARD


@pytest.mark.parametrize("raw,count", [("semana-20/resultados/optimizado/crudo_eval.json", 3), ("semana-21/resultados/dorado_ronda2/crudo_eval.json", 4)])
def test_the_english_questions_answered_in_spanish_are_counted(raw, count):
    rows = json.loads((ROOT / raw).read_text(encoding="utf-8"))["filas"]
    asked = {language: [in_spanish(row["respuesta"]) for row in rows if row["idioma"] == language] for language in ("en", "es")}
    assert (len(asked["en"]), sum(asked["en"])) == (10, count)
    assert len(asked["es"]) == 10 and all(asked["es"])
    assert "3 of 10 English tasks in week 20 and 4 of 10 in week 21" in CARD


@pytest.mark.parametrize("run,count", [("AWS, week 20", 3), ("AWS, week 21", 4)])
def test_the_questions_given_up_are_counted(run, count):
    given_up = [row for row in tasks(RUNS[run][1]) if not row["exito"] and row["estado"] in ("abstenida", "requiere_aclaracion")]
    assert len(given_up) == count
    assert "3 of 20 tasks in week 20 and 4 of 20 in week 21" in CARD
