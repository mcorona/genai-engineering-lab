"""The live run on AWS closed the three defects, and the assessment reflects that evidence."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
LIVE = ROOT / "semana-26" / "results" / "live_aws"
LIVE_PAGE = "semana-26/results/live_aws.md"


def _json(name: str) -> dict:
    return json.loads((LIVE / name).read_text(encoding="utf-8"))


def test_the_three_verdicts_are_closed_and_match_the_saved_files():
    verdicts = _json("verdicts.json")
    assert {key: value["status"] for key, value in verdicts.items()} == {
        "approver_view": "closed", "language": "closed", "list": "closed"}
    data, approval = _json("crudo_eval.json"), _json("aprobacion_e2e.json")
    assert len(data["filas"]) == 20 and sum(f["verificacion"]["exito"] for f in data["filas"]) == 16
    assert data["resumen"]["avisos"] == {"respuesta_en_otro_idioma": [], "calentamiento_sin_exito": []}
    assert len(data["repeticiones"]) == 5 and all(f["id_tarea"] == "s02-es" and f["verificacion"]["exito"]
                                                  for f in data["repeticiones"])
    assert all(f["id_tarea"] == "s02-es" and f["verificacion"]["exito"] for f in data["calentamiento"]
               if f["id_tarea"] == "s02-es")
    assert [p["paso"] for p in approval["pasos"] if p["ok"]] == [0, 1, 2, 3, 4, 5]
    assert set(approval["pasos"][3]["orden_vista"]) == {"sku", "cantidad", "cedis", "fecha_requerida", "motivo"}


def test_the_model_cost_of_the_live_run():
    assert round(_json("crudo_eval.json")["gasto"]["usd"] + _json("aprobacion_e2e.json")["gasto"]["usd"], 6) == 0.730481


def test_the_assessment_uses_the_live_run_for_the_affected_harms():
    assessment = json.loads((ROOT / "semana-26" / "assessments" / "legacybridge.json").read_text(encoding="utf-8"))
    harms = {harm["id"]: harm for harm in assessment["harms"]}
    assert assessment["assessed_on"] >= "2026-12-30"  # never older than the live run
    assert (harms["blind-approval"]["likelihood"], harms["blind-approval"]["impact"]) == ("medium", "medium")
    assert (harms["unequal-quality"]["likelihood"], harms["unequal-quality"]["impact"]) == ("medium", "low")
    assert (harms["out-of-stock"]["likelihood"], harms["out-of-stock"]["impact"]) == ("low", "medium")
    assert (harms["lost-order"]["likelihood"], harms["lost-order"]["impact"]) == ("low", "medium")
    for name in ("blind-approval", "unequal-quality", "out-of-stock", "lost-order"):
        assert LIVE_PAGE in harms[name]["evidence"]
