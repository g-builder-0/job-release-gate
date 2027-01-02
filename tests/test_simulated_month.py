"""Slice 26, cases 5 and 6: the whole seed shop until every job that started out ready has shipped,
with nothing going wrong. One long run, so it is one test. All data is synthetic."""

from collections import defaultdict
from decimal import Decimal

import pytest

from shop import coverage
from simulated_erp.shop_days import run
from tests.simulation_data import BEFORE, seed_erp


def parts(erp):
    """{part: in stock, waiting for verification, or issued}"""
    total = defaultdict(Decimal)
    for row in erp.rows("stock"):
        total[row["part"]] += Decimal(row["quantity_on_hand"])
    for row in erp.rows("bom_lines"):
        total[row["part"]] += Decimal(row["quantity_issued"] or 0)
    part_on = {(r["po_number"], r["line_number"]): r["part"] for r in erp.rows("po_lines")}
    for row in erp.rows("receipts"):
        if row["verification"] == "pending":
            total[part_on[row["po_number"], row["po_line_number"]]] += Decimal(
                row["quantity_received"])
    return total


def on_order(erp):
    total = defaultdict(Decimal)
    for row in erp.rows("po_lines"):
        total[row["part"]] += Decimal(row["quantity_open"])
    return total


@pytest.mark.django_db
def test_a_month_with_nothing_going_wrong(tmp_path):
    erp = seed_erp()
    parts_before, on_order_before = parts(erp), on_order(erp)
    forecast, shipped = None, {}
    for found in run(erp, tmp_path, 21):  # an import that is refused would stop it
        if forecast is None:
            forecast = {
                name: v for name, v in found.verdicts.items() if v.verdict == "ready"
            }
        for name in found.completed:
            shipped[name] = coverage._next_weekday(found.day)

    assert len(forecast) == 29
    assert {name: shipped.get(name) for name in forecast} == {
        name: v.ship_date for name, v in forecast.items()
    }
    assert all(shipped[name] <= v.promised_ship_date for name, v in forecast.items())

    after, ordered = parts(erp), on_order(erp)
    assert sum(on_order_before.values()) > sum(ordered.values())  # some deliveries arrived
    for part in {*parts_before, *after}:
        arrived = on_order_before[part] - ordered[part]
        assert parts_before[part] + arrived == after[part], part
    assert all(Decimal(row["quantity_on_hand"]) >= 0 for row in erp.rows("stock"))

    center = {
        (row["job"], row["revision"], row["sequence"]): row["work_center"]
        for row in erp.rows("routing_steps")
    }
    hours = defaultdict(Decimal)
    for row in erp.rows("hours_worked"):
        if row["work_date"] > BEFORE.isoformat():
            key = center[row["job"], row["revision"], row["sequence"]], row["work_date"]
            hours[key] += Decimal(row["hours_worked"])
    people = {"Bus assembly": 2, "Panel layout": 2, "Test": 2, "Wiring": 4}  # of 8 hours each
    away = {f"2027-01-{day}" for day in range(18, 23)}  # one person from Wiring
    for (name, date), worked in hours.items():
        assert worked <= 8 * (people[name] - (name == "Wiring" and date in away)), (name, date)
