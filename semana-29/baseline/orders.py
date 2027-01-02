"""The baseline of the simulated client: totals of one county in the public orders of 2025. Offline, $0.

    python semana-29/baseline/orders.py orders.zip            # print the totals, and fail if they are not the saved ones
    python semana-29/baseline/orders.py orders.zip --write    # and save them in results/baseline.json

The README says how to download the file. It stays outside git, nothing is extracted from it, and only totals come out: no store and no item.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Iterator, NamedTuple

RESULT = Path(__file__).absolute().parents[1] / "results" / "baseline.json"
COUNTY = "LINN"
COLUMNS = ("invoice_id,ordered_on,store_no,store_name,store_address,store_city,store_zip_code,county_fips_code,county_name,category_code,category_name,"
           "vendor_number,vendor_name,item_no,im_desc,pack,bottle_volume_ml,state_bottle_cost,state_bottle_retail,sales_bottles,sales_dollars,sales_liters,"
           "sales_gallons").split(",")
PART = re.compile(r"iowa_liquor_sales_2025_1262_rows_part_\d{4}\.csv")
MAX_BYTES = 2_000_000_000
START = date(2025, 1, 1)
WEEKS, BEFORE, RISE = 52, 8, 3


class Order(NamedTuple):
    day: int
    store: str
    vendor: str
    item: str
    pack: int
    units: int
    dollars: float
    has_cost: bool


def _rows(path: Path) -> Iterator[list[str]]:
    """Every row of the package, read in place. Any other file is refused before its content is used."""
    with zipfile.ZipFile(path) as package:
        parts = package.infolist()
        if not parts or not all(PART.fullmatch(part.filename) for part in parts):
            raise ValueError("this is not the published file: other names inside")
        if sum(part.file_size for part in parts) > MAX_BYTES:
            raise ValueError("the file is too large")
        for part in parts:
            with package.open(part) as raw:
                rows = csv.reader(io.TextIOWrapper(raw, "utf-8", newline=""))
                if next(rows, None) != COLUMNS:
                    raise ValueError("this is not the published file: other columns")
                yield from rows


def _order(row: dict[str, str]) -> Order:
    day = (date.fromisoformat(row["ordered_on"]) - START).days
    pack, dollars = int(row["pack"]), float(row["sales_dollars"])
    if not (0 <= day < 365 and pack > 0 and math.isfinite(dollars)):
        raise ValueError("a value is out of range")
    return Order(day, row["store_no"], row["vendor_number"], row["item_no"], pack, int(row["sales_bottles"]), dollars, bool(row["state_bottle_cost"]))


def read(path: Path | str, county: str) -> tuple[dict[str, Any], list[Order]]:
    """What identifies the whole file, and the orders of one county.

    The site builds the package again for each download, so its checksum changes. The fingerprint is a sum over the rows, and their order does not matter."""
    total, orders = 0, []
    for count, values in enumerate(_rows(Path(path)), 1):
        total += int.from_bytes(hashlib.sha256("\x1f".join(values).encode()).digest())
        try:
            row = dict(zip(COLUMNS, values, strict=True))
            if row["county_name"] == county:
                orders.append(_order(row))
        except ValueError as error:
            raise ValueError(f"row {count}: {error}") from error
    if not orders:
        raise ValueError(f"no orders for the county {county}")
    return {"rows": count, "fingerprint": f"{total % 2**256:064x}", "county": county}, orders


def _items_for(share: float, sales: Counter[str]) -> int:
    """How many items, from the largest, add up to this share of the sales."""
    goal, added = share * sum(sales.values()), 0.0
    for number, (_, dollars) in enumerate(sales.most_common(), 1):
        added += dollars
        if added >= goal:
            return number
    return len(sales)


def _changes(units: list[int], pack: int) -> tuple[int, int]:
    """Weeks in which the demand of an item rises sharply, and weeks in which it stops. A stop counts once, in its first week."""
    rises = stops = 0
    for week in range(BEFORE, WEEKS):
        average = sum(units[week - BEFORE:week]) / BEFORE
        rises += average > 0 and units[week] >= RISE * average and units[week] - average >= pack
        stops += average >= pack and units[week] <= 0 < units[week - 1]
    return rises, stops


def measure(file: dict[str, Any], orders: list[Order]) -> dict[str, Any]:
    weeks: dict[str, list[int]] = defaultdict(lambda: [0] * WEEKS)
    packs: Counter[str] = Counter()
    sales: Counter[str] = Counter()
    for order in orders:
        sales[order.item] += order.dollars
        packs[order.item] = max(packs[order.item], order.pack)
        if order.day < WEEKS * 7:
            weeks[order.item][order.day // 7] += order.units
    changes = [_changes(units, packs[item]) for item, units in weeks.items()]
    rises, stops = sum(rise for rise, _ in changes), sum(stop for _, stop in changes)
    compared = WEEKS - BEFORE
    return {
        "file": {"rows": file["rows"], "fingerprint": file["fingerprint"]},
        "sample": {"county": file["county"], "order_lines": len(orders), "stores": len({order.store for order in orders}), "items": len(sales),
                   "vendors": len({order.vendor for order in orders}), "sales_usd": round(sum(sales.values())),
                   "items_for_80_percent_of_sales": _items_for(0.8, sales), "lines_without_cost": sum(not order.has_cost for order in orders)},
        "weekly": {"weeks_compared": compared, "items_ordered": round(sum(unit > 0 for units in weeks.values() for unit in units) / WEEKS, 1),
                   "rises_total": rises, "stops_total": stops, "rises": round(rises / compared, 1), "stops": round(stops / compared, 1),
                   "exceptions": round((rises + stops) / compared, 1)},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Totals of one county in the public orders of 2025.")
    parser.add_argument("file", type=Path, help="the package downloaded from the Iowa Data Hub")
    parser.add_argument("--write", action="store_true", help="save the totals in results/baseline.json")
    args = parser.parse_args(argv)
    text = json.dumps(measure(*read(args.file, COUNTY)), indent=2) + "\n"
    print(text, end="")
    if args.write:
        RESULT.parent.mkdir(exist_ok=True)
        RESULT.write_text(text, encoding="utf-8")
    elif RESULT.exists() and RESULT.read_text(encoding="utf-8") != text:
        print(f"These totals are different from the saved ones in {RESULT.name}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
