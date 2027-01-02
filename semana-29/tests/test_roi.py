"""The ROI is checked by hand on round numbers, every input says what it is, and the page cannot drift from its data."""
import json
from pathlib import Path

import pytest
import roi

WEEK = Path(roi.__file__).absolute().parents[1]
ROOT = WEEK.parent
INPUTS = json.loads((WEEK / "baseline/roi_inputs.json").read_text())
ROUND = {"exceptions_per_week": 100, "minutes_per_exception": 6, "share_saved": 0.5, "wage_per_year": 62400, "wage_share": 0.75,
         "pilot_hours": 50, "rate": 100, "support_hours_per_month": 1, "cloud_per_month": 100}


def test_one_case_by_hand():
    # 5,200 exceptions x 6 minutes = 520 hours; half is saved: 260. An hour costs 62,400 / 2,080 / 0.75 = 40 USD.
    assert roi.case(ROUND) == {"hours_today": 520, "hours_saved": 260, "hour_cost": 40, "benefit": 10400, "running": 2400, "pilot": 5000,
                               "first_year": 3000, "later_years": 8000, "payback_months": 7.5}


def test_a_project_that_never_pays_has_no_payback():
    result = roi.case(ROUND | {"share_saved": 0.1})
    assert result["later_years"] < 0 and result["payback_months"] is None


def test_payback_needs_a_gain_however_small():
    free = ROUND | {"cloud_per_month": 0, "support_hours_per_month": 0}
    assert roi.case(free | {"share_saved": 0})["payback_months"] is None
    assert roi.case(free | {"share_saved": 0.5 / 20800})["payback_months"] == pytest.approx(120000)


def test_zero_has_no_sign():
    assert [roi._usd(value) for value in (0, -0.4, -1234.5, 1234.5)] == ["0", "0", "−1,234", "1,234"]


def test_the_break_even_minutes_make_the_first_year_zero():
    minutes = roi.break_even_minutes(ROUND)
    assert roi.case(ROUND | {"minutes_per_exception": minutes})["first_year"] == pytest.approx(0)


def test_nothing_saved_never_breaks_even():
    assert roi.break_even_minutes(ROUND | {"share_saved": 0}) == float("inf")


def test_every_input_has_a_kind_and_a_source():
    assert {item["kind"] for item in INPUTS.values()} == {"measured", "official", "lab quote", "assumption"}
    for item in INPUTS.values():
        assert item["source"].strip() and len(item["values"]) == 3
        if item["kind"] == "official":
            assert item["source"].startswith("[") and "(https://www.bls.gov/" in item["source"] and "read on 2027-01-01" in item["source"]


def test_only_assumptions_change_between_cases():
    assert {name for name, item in INPUTS.items() if len(set(item["values"])) > 1} <= {name for name, item in INPUTS.items() if item["kind"] == "assumption"}


def test_the_measured_input_is_the_one_of_the_baseline():
    weekly = json.loads((WEEK / "results/baseline.json").read_text())["weekly"]
    assert INPUTS["exceptions_per_week"]["values"] == [weekly["exceptions"]] * 3


def test_the_cloud_quote_is_the_one_of_week_22_and_covers_the_volume():
    quote = INPUTS["cloud_per_month"]["values"][0]
    row = next(line for line in (ROOT / "semana-22/resultados/cotizacion_multinube.md").read_text().splitlines() if line.startswith("| prod | 100 |"))
    assert f"{quote:.2f}" in row and INPUTS["exceptions_per_week"]["values"][0] / 5 <= 100


def test_the_cases_go_from_worst_to_best():
    low, central, high = (roi.case(values) for values in roi.cases(INPUTS))
    assert low["first_year"] < central["first_year"] < high["first_year"]


def test_the_page_is_up_to_date_and_says_what_it_is_not(tmp_path, monkeypatch, capsys):
    assert roi.main([]) == 0
    page = tmp_path / "roi.md"
    page.write_text("old")
    monkeypatch.setattr(roi, "PAGE", page)
    assert roi.main([]) == 1 and "--write" in capsys.readouterr().out
    assert roi.main(["--write"]) == 0 and roi.main([]) == 0
    assert "The client is simulated" in page.read_text()
