"""The baseline is counted by hand on a small invented file, and a file that is not the published one is refused."""
import csv
import hashlib
import io
import json
import zipfile
from datetime import date, timedelta
from pathlib import Path

import orders
import pytest

PART = "iowa_liquor_sales_2025_1262_rows_part_0001.csv"
RESULT = Path(orders.__file__).absolute().parents[1] / "results/baseline.json"


def line(week, units, item="A", **other):
    day = date(2025, 1, 1) + timedelta(weeks=week)
    row = dict.fromkeys(orders.COLUMNS, "")
    row.update(invoice_id=f"INV-{week}", ordered_on=day.isoformat(), store_no="1", store_name="SECRET STORE", county_name="LINN", vendor_number="9",
               item_no=item, pack="6", state_bottle_cost="2", sales_bottles=str(units), sales_dollars=str(units * 3))
    return row | other


def package(path, rows, columns=orders.COLUMNS, name=PART):
    text = io.StringIO()
    writer = csv.DictWriter(text, columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    with zipfile.ZipFile(path, "w") as file:
        file.writestr(name, text.getvalue())
    return path


def measured(tmp_path, rows):
    return orders.measure(*orders.read(package(tmp_path / "orders.zip", rows), "LINN"))


STEADY = [line(week, 10) for week in range(8)]


def test_the_totals(tmp_path):
    result = measured(tmp_path, [line(0, 10), line(0, 5, item="B", vendor_number="8", state_bottle_cost=""), line(1, 4, county_name="POLK")])
    assert result["file"]["rows"] == 3
    assert {key: result["sample"][key] for key in ("order_lines", "stores", "items", "vendors", "sales_usd", "lines_without_cost")} == {
        "order_lines": 2, "stores": 1, "items": 2, "vendors": 2, "sales_usd": 45, "lines_without_cost": 1}


@pytest.mark.parametrize("units, rises", [(30, 1), (29, 0)])
def test_a_rise_is_three_times_the_average_of_the_eight_weeks_before(tmp_path, units, rises):
    assert measured(tmp_path, [*STEADY, line(8, units)])["weekly"]["rises_total"] == rises


def test_a_rise_smaller_than_one_case_is_not_counted(tmp_path):
    slow = [line(week, 1) for week in range(8)]
    assert measured(tmp_path, [*slow, line(8, 6)])["weekly"]["rises_total"] == 0
    assert measured(tmp_path, [*slow, line(8, 7)])["weekly"]["rises_total"] == 1


def test_a_stop_is_counted_in_its_first_week_only(tmp_path):
    # In weeks 8 to 11 the average before is still over one case. Only week 8 is new for a buyer.
    assert measured(tmp_path, STEADY)["weekly"]["stops_total"] == 1


def test_an_item_that_sells_less_than_a_case_a_week_does_not_stop(tmp_path):
    assert measured(tmp_path, [line(week, 5) for week in range(8)])["weekly"]["stops_total"] == 0


def test_the_whole_result_by_hand(tmp_path):
    # Ten equal items: 10 bottles in each of 8 weeks, 30 in the next, and none after. Each one has 1 rise and 1 stop.
    rows = [line(week, units, item=f"I{number}", state_bottle_cost="2" if week else "")
            for number in range(10) for week, units in enumerate([10] * 8 + [30])]
    result = measured(tmp_path, rows)
    assert result["weekly"] == {"weeks_compared": 44, "items_ordered": 1.7, "rises_total": 10, "stops_total": 10, "rises": 0.2, "stops": 0.2, "exceptions": 0.5}
    assert result["sample"] == {"county": "LINN", "order_lines": 90, "stores": 1, "items": 10, "vendors": 1, "sales_usd": 3300,
                                "items_for_80_percent_of_sales": 8, "lines_without_cost": 10}


def test_one_bottle_makes_an_item_ordered(tmp_path):
    assert measured(tmp_path, [line(0, 1, item=f"I{number}") for number in range(26)])["weekly"]["items_ordered"] == 0.5


def test_an_item_with_no_history_is_not_a_rise(tmp_path):
    assert measured(tmp_path, [line(8, 90)])["weekly"]["rises_total"] == 0


def test_one_bottle_is_not_a_stop_and_the_week_after_it_is(tmp_path):
    assert measured(tmp_path, [*STEADY, line(8, 1)])["weekly"]["stops_total"] == 1
    assert measured(tmp_path, [*STEADY, line(8, 1), line(9, 10)])["weekly"]["stops_total"] == 1


def test_exactly_one_case_a_week_is_enough_to_stop(tmp_path):
    assert measured(tmp_path, [line(week, 6) for week in range(8)])["weekly"]["stops_total"] == 1


def test_the_fingerprint_of_one_row_is_its_hash(tmp_path):
    row = line(0, 1)
    expected = hashlib.sha256("\x1f".join(row[name] for name in orders.COLUMNS).encode()).hexdigest()
    assert measured(tmp_path, [row])["file"] == {"rows": 1, "fingerprint": expected}


def test_a_case_of_one_bottle_and_a_file_at_the_limit_are_accepted(tmp_path, monkeypatch):
    path = package(tmp_path / "orders.zip", [line(0, 1, pack="1")])
    with zipfile.ZipFile(path) as file:
        monkeypatch.setattr(orders, "MAX_BYTES", file.infolist()[0].file_size)
    assert orders.read(path, "LINN")[1][0].pack == 1


def test_a_week_with_only_returns_is_a_stop(tmp_path):
    assert measured(tmp_path, [*STEADY, line(8, -2), line(9, 9)])["weekly"]["stops_total"] == 2


def test_the_last_day_of_the_year_is_outside_the_52_weeks(tmp_path):
    result = measured(tmp_path, [line(0, 10), line(52, 90)])
    assert result["sample"]["order_lines"] == 2 and result["weekly"]["items_ordered"] == round(1 / 52, 1)


def test_the_share_of_items_that_make_80_percent_of_sales(tmp_path):
    result = measured(tmp_path, [line(0, 80), line(0, 15, item="B"), line(0, 5, item="C")])
    assert result["sample"]["items_for_80_percent_of_sales"] == 1


def test_the_fingerprint_ignores_the_order_of_the_rows_and_sees_a_change(tmp_path):
    def fingerprint(rows):
        return measured(tmp_path, rows)["file"]["fingerprint"]
    assert fingerprint(STEADY) == fingerprint(STEADY[::-1]) != fingerprint([*STEADY[1:], line(0, 11)])


def test_the_fingerprint_counts_repeated_rows(tmp_path):
    assert measured(tmp_path, STEADY)["file"]["fingerprint"] != measured(tmp_path, [*STEADY, *STEADY])["file"]["fingerprint"]


@pytest.mark.parametrize("change", [
    {"columns": orders.COLUMNS[:-1]}, {"columns": orders.COLUMNS[::-1]}, {"name": "../../outside.csv"}, {"name": "other.csv"}])
def test_another_file_is_refused(tmp_path, change):
    with pytest.raises(ValueError, match="not the published file"):
        orders.read(package(tmp_path / "orders.zip", STEADY, **change), "LINN")


def test_an_empty_package_is_refused(tmp_path):
    with zipfile.ZipFile(tmp_path / "empty.zip", "w"):
        pass
    with pytest.raises(ValueError, match="not the published file"):
        orders.read(tmp_path / "empty.zip", "LINN")


def test_a_file_that_opens_too_large_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(orders, "MAX_BYTES", 100)
    with pytest.raises(ValueError, match="too large"):
        orders.read(package(tmp_path / "orders.zip", STEADY), "LINN")


@pytest.mark.parametrize("bad", [{"ordered_on": "2024-12-31"}, {"ordered_on": "2026-01-01"},{"ordered_on": "soon"}, {"sales_bottles": "many"}, {"sales_dollars": "nan"}, {"pack": "0"}])
def test_a_bad_row_stops_the_count(tmp_path, bad):
    with pytest.raises(ValueError, match="row 2"):
        orders.read(package(tmp_path / "orders.zip", [line(0, 1), line(0, 1, **bad)]), "LINN")


@pytest.mark.parametrize("cells", [5, 21, 24])
def test_a_row_with_missing_or_extra_cells_stops_the_count(tmp_path, cells):
    values = [*line(0, 1).values(), "extra"][:cells]
    with zipfile.ZipFile(tmp_path / "orders.zip", "w") as file:
        file.writestr(PART, "\n".join([",".join(orders.COLUMNS), ",".join(values)]))
    with pytest.raises(ValueError, match="row 1"):
        orders.read(tmp_path / "orders.zip", "LINN")


def test_an_unknown_county_is_refused(tmp_path):
    with pytest.raises(ValueError, match="no orders"):
        orders.read(package(tmp_path / "orders.zip", STEADY), "NOWHERE")


def test_the_program_writes_totals_and_no_store(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(orders, "RESULT", tmp_path / "baseline.json")
    path = str(package(tmp_path / "orders.zip", STEADY))
    assert orders.main([path]) == 0 and not orders.RESULT.exists()
    assert json.loads(capsys.readouterr().out)["sample"]["order_lines"] == 8
    assert orders.main([path, "--write"]) == 0
    assert "SECRET" not in orders.RESULT.read_text() and json.loads(orders.RESULT.read_text())["sample"]["county"] == "LINN"


def test_a_file_that_gives_other_totals_is_reported_and_the_saved_result_stays(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(orders, "RESULT", tmp_path / "baseline.json")
    path = tmp_path / "orders.zip"
    orders.main([str(package(path, STEADY)), "--write"])
    saved = orders.RESULT.read_text()
    assert orders.main([str(path)]) == 0
    capsys.readouterr()
    assert orders.main([str(package(path, STEADY[1:]))]) == 1
    assert "different" in capsys.readouterr().err and orders.RESULT.read_text() == saved


def test_the_published_result_has_the_shape_of_the_program(tmp_path):
    def shape(value):
        return {key: shape(inner) for key, inner in value.items()} if isinstance(value, dict) else None
    assert shape(json.loads(RESULT.read_text())) == shape(measured(tmp_path, STEADY))
