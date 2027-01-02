"""The ROI of the pilot in three cases, before it is built, and the page that explains it. Offline, $0.

    python semana-29/baseline/roi.py            # fails if results/roi.md is not up to date
    python semana-29/baseline/roi.py --write
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

WEEK = Path(__file__).absolute().parents[1]
INPUTS = WEEK / "baseline" / "roi_inputs.json"
BASELINE = WEEK / "results" / "baseline.json"
PAGE = WEEK / "results" / "roi.md"
WORK_HOURS, WEEKS = 2080, 52
Values = dict[str, float]


def cases(inputs: dict[str, Any]) -> list[Values]:
    """The values of the low, central and high cases."""
    return [{name: item["values"][number] for name, item in inputs.items()} for number in range(3)]


def case(values: Values) -> dict[str, float | None]:
    hours = values["exceptions_per_week"] * WEEKS * values["minutes_per_exception"] / 60
    saved = hours * values["share_saved"]
    hour_cost = values["wage_per_year"] / WORK_HOURS / values["wage_share"]
    benefit = saved * hour_cost
    running = 12 * (values["cloud_per_month"] + values["support_hours_per_month"] * values["rate"])
    pilot = values["pilot_hours"] * values["rate"]
    later = benefit - running
    return {"hours_today": hours, "hours_saved": saved, "hour_cost": hour_cost, "benefit": benefit, "running": running, "pilot": pilot,
            "first_year": later - pilot, "later_years": later, "payback_months": pilot / later * 12 if later > 0 else None}


def break_even_minutes(values: Values) -> float:
    """The minutes that one exception has to take today for the first year to end at zero."""
    result = case(values)
    if not result["benefit"]:
        return math.inf
    return values["minutes_per_exception"] * (result["running"] + result["pilot"]) / result["benefit"]


def _usd(value: float) -> str:
    return f"{'−' if round(value) < 0 else ''}{abs(round(value)):,}"


def _table(header: str, rows: list[list[str]]) -> str:
    columns = header.count("|") + 1
    return "\n".join([f"| {header} |", "|" + "---|" * columns, *(f"| {' | '.join(row)} |" for row in rows)])


def _inputs(inputs: dict[str, Any]) -> str:
    rows = []
    for item in inputs.values():
        values = item["values"] if len(set(item["values"])) > 1 else item["values"][:1]
        rows.append([item["label"], " / ".join(f"{value:,}" for value in values), f"**{item['kind']}**", item["source"]])
    return _table("Input | Value (low / central / high) | Kind | Source", rows)


def _results(results: list[dict[str, Any]]) -> str:
    lines = {"hours_today": "Hours a year on these items today", "hours_saved": "Hours saved a year", "benefit": "Value of those hours, USD",
             "running": "Cloud and support a year, USD", "pilot": "Pilot, once, USD", "first_year": "**First year, USD**", "later_years": "Each later year, USD"}
    rows = [[label, *(_usd(result[name]) for result in results)] for name, label in lines.items()]
    months = [result["payback_months"] for result in results]
    rows.append(["Months to recover the pilot", *("never" if value is None else f"{value:.0f}" for value in months)])
    return _table("Result | Low | Central | High", rows)


def _baseline(baseline: dict[str, Any]) -> str:
    sample, weekly = baseline["sample"], baseline["weekly"]
    rows = [["Order lines in the year", f"{sample['order_lines']:,}"], ["Customers (stores)", f"{sample['stores']:,}"],
            ["Items", f"{sample['items']:,}"], ["Items that make 80% of the sales", f"{sample['items_for_80_percent_of_sales']:,}"],
            ["Suppliers", f"{sample['vendors']:,}"], ["Sales, USD", f"{sample['sales_usd']:,}"],
            ["Items ordered in an average week", f"{weekly['items_ordered']:,}"],
            ["Sharp rises a week", f"{weekly['rises']:,}"], ["Stops a week", f"{weekly['stops']:,}"],
            ["**Exceptions a week**", f"**{weekly['exceptions']:,}**"]]
    return _table("Measure | Value", rows)


def render(inputs: dict[str, Any], baseline: dict[str, Any]) -> str:
    values = cases(inputs)
    return f"""# Baseline and ROI, before the pilot

> Written by `baseline/roi.py`; do not edit it by hand. **The client is simulated,** and the orders are public data of another organization.
> The baseline is measured. **The ROI is a calculation with assumptions, not a result,** and it is not financial advice.

## The size of the problem

One year of orders, 2025, from the stores of one county ([the data](../discovery/data.md)):

{_baseline(baseline)}

- **A sharp rise:** an item sells in one week at least three times the average of its eight weeks before, and at least one case more.
- **A stop:** an item that sold at least one case a week, on average, sells nothing. It counts once, in its first week, however long it lasts.
- An exception is an item that deserves a look. It is not an error, and the data does not say whether a buyer saw it.
- The first eight weeks are only used for the average, so {baseline['weekly']['weeks_compared']} weeks are compared. Three times and eight weeks are choices of this lab.

## What goes into the ROI

{_inputs(inputs)}

## Three cases

The low case takes the worst value of every assumption, and the high case takes the best. The cloud cost is the
same in the three. The first year counts twelve months of use, and leaves out the months of building and learning. None of them is a forecast.

{_results([case(value) for value in values])}

**In the central case, one exception has to take at least {break_even_minutes(values[1]):.1f} minutes today for the first year to end at zero.** It is the first number to measure.

## What this does not count

- **What a report without AI would save.** These cases compare the pilot with the work by hand. A report could give part of the same saving for less, so the part that belongs to AI is
  smaller than the table says. Criterion 6 of the [scope](../pilot/scope.md) measures both.
- **Lost sales and excess stock.** They could be worth more than the hours, and the data has no stock on hand, so they have no figure here. They are not zero.
- **The client's own time:** the sponsor, the database administrator, the training and the review of answers.
- **Errors of the system.** A wrong answer that a buyer believes has a cost.
- **Saved hours are not saved money** unless the buyer uses them for something that the company needs.

## The formula

```
hours today = exceptions a week x 52 x minutes / 60
value       = hours today x share saved x (yearly wage / 2,080 / wage share)
first year  = value - 12 x (cloud + support hours x rate) - pilot hours x rate
```
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check or write the page with the baseline and the ROI.")
    parser.add_argument("--write", action="store_true", help="write the page")
    args = parser.parse_args(argv)
    text = render(*(json.loads(path.read_text(encoding="utf-8")) for path in (INPUTS, BASELINE)))
    if args.write:
        PAGE.write_text(text, encoding="utf-8")
    elif not PAGE.exists() or PAGE.read_text(encoding="utf-8") != text:
        print(f"{PAGE.name} is not up to date: run this program with --write")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
