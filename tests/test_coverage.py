"""Slice 2 coverage engine. Expected values come from the worked examples in
docs/slices/slice-2_spec.md, where the arithmetic is shown. All data is synthetic."""

from decimal import Decimal

import pytest

from shop.coverage import evaluate, job_coverage, shortages
from tests.coverage_data import AS_OF, day, example_c, job, part, po_line, receipt

pytestmark = pytest.mark.django_db


def sources(line):
    return [(s.kind, s.reference, s.quantity, s.date) for s in line.sources]


def test_example_a_in_stock_ships_on_promised_day():
    p100 = part("P-100", stock=5)
    job("J-10", 1, day(7), [(p100, 1)], hours=(20,))

    result = job_coverage("J-10", AS_OF)

    assert result.start_date == day(4)
    assert result.production_days == 3
    assert result.ship_date == day(7)
    assert result.status == "on_time"
    assert sources(result.lines[0]) == [("stock", None, Decimal(1), day(4))]


def test_example_b_purchase_orders_earliest_first_at_risk():
    p200 = part("P-200", stock=1)
    po_line("PO-20", p200, 10, day(8))
    po_line("PO-21", p200, 2, day(6))
    job("J-20", 1, day(12), [(p200, 4)], hours=(12, 8))

    result = job_coverage("J-20", AS_OF)

    line = result.lines[0]
    assert sources(line) == [
        ("stock", None, Decimal(1), day(4)),
        ("purchase_order", "PO-21 line 1", Decimal(2), day(6)),
        ("purchase_order", "PO-20 line 1", Decimal(1), day(8)),
    ]
    assert line.covered_date == day(8)
    assert line.status == "covered"
    assert result.start_date == day(8)
    assert result.production_days == 3
    assert result.ship_date == day(13)
    assert result.status == "at_risk"


def test_example_c_higher_priority_claims_first():
    example_c()

    results = {r.job_number: r for r in evaluate(AS_OF)}

    j31, j32 = results["J-31"], results["J-32"]
    assert sources(j31.lines[0]) == [("stock", None, Decimal(2), day(4))]
    assert (j31.ship_date, j31.status) == (day(5), "on_time")
    assert sources(j32.lines[0]) == [
        ("stock", None, Decimal(1), day(4)),
        ("purchase_order", "PO-30 line 1", Decimal(1), day(15)),
    ]
    assert j32.lines[0].covered_date == day(15)
    assert (j32.ship_date, j32.status) == (day(18), "at_risk")


def test_example_d_equal_priority_earlier_ship_date_first():
    example_c(j32_priority=1)

    results = evaluate(AS_OF)

    assert [r.job_number for r in results] == ["J-32", "J-31"]
    j32, j31 = results
    assert (j32.ship_date, j32.status) == (day(5), "on_time")
    assert j31.lines[0].covered_date == day(15)
    assert (j31.ship_date, j31.status) == (day(18), "on_time")


def test_equal_priority_and_date_falls_back_to_job_number():
    p = part("P-800", stock=1)
    job("J-82", 1, day(20), [(p, 1)])
    job("J-81", 1, day(20), [(p, 1)])

    results = evaluate(AS_OF)

    assert [r.job_number for r in results] == ["J-81", "J-82"]
    assert results[0].status == "on_time"
    assert results[1].status == "short"


def test_jobs_share_a_purchase_order_line():
    p = part("P-210", stock=0)
    po_line("PO-210", p, 3, day(6))
    job("J-21", 1, day(20), [(p, 2)])
    job("J-22", 2, day(20), [(p, 2)])

    results = {r.job_number: r for r in evaluate(AS_OF)}

    assert sources(results["J-21"].lines[0]) == [
        ("purchase_order", "PO-210 line 1", Decimal(2), day(6))
    ]
    assert sources(results["J-22"].lines[0]) == [
        ("purchase_order", "PO-210 line 1", Decimal(1), day(6))
    ]
    assert results["J-22"].lines[0].short_quantity == Decimal(1)


def example_e():
    p400 = part("P-400", stock=0, lead_time_days=10)
    p500 = part("P-500", stock=1, lead_time_days=30)
    po40 = po_line("PO-40", p400, 0, day(6))
    receipt("R-40", po40, 1, "pending")
    receipt("R-41", po40, 5, "failed")
    job("J-41", 1, day(15), [(p400, 1)])
    job("J-42", 2, day(15), [(p400, 2), (p500, 3)])
    job("J-43", 3, day(15), [(p500, 1)])


def test_example_e_pending_failed_and_short():
    example_e()

    results = {r.job_number: r for r in evaluate(AS_OF)}

    j41 = results["J-41"]
    assert sources(j41.lines[0]) == [("pending_receipt", "R-40", Decimal(1), None)]
    assert j41.lines[0].status == "needs_review"
    assert j41.status == "needs_review"
    assert j41.ship_date is None

    j42 = results["J-42"]
    assert [line.short_quantity for line in j42.lines] == [Decimal(2), Decimal(2)]
    assert sources(j42.lines[1]) == [("stock", None, Decimal(1), day(4))]
    assert [line.status for line in j42.lines] == ["short", "short"]
    assert (j42.status, j42.start_date, j42.ship_date) == ("short", None, None)

    j43 = results["J-43"]
    assert j43.lines[0].short_quantity == Decimal(1)
    assert j43.status == "short"


def test_example_e_shortage_list():
    example_e()

    result = shortages(AS_OF)

    assert [(s.part, s.total_short, s.most_urgent_priority, s.lead_time_days) for s in result] == [
        ("P-400", Decimal(2), 2, 10),
        ("P-500", Decimal(3), 2, 30),
    ]
    assert result[0].jobs == [("J-42", Decimal(2), "open")]
    assert result[1].jobs == [("J-42", Decimal(2), "open"), ("J-43", Decimal(1), "open")]


def test_shortage_list_ranks_most_urgent_priority_first():
    early = part("P-901", stock=0)
    late = part("P-900", stock=0)
    job("J-91", 1, day(15), [(early, 1)])
    job("J-92", 2, day(15), [(late, 5)])

    assert [s.part for s in shortages(AS_OF)] == ["P-901", "P-900"]


def test_example_f_overdue_purchase_order_needs_review():
    p600 = part("P-600", stock=0)
    po_line("PO-60", p600, 1, day(30, year=2026, month=12))
    job("J-60", 1, day(15), [(p600, 1)])

    result = job_coverage("J-60", AS_OF)

    assert sources(result.lines[0]) == [
        ("purchase_order", "PO-60 line 1", Decimal(1), day(30, year=2026, month=12))
    ]
    assert result.lines[0].status == "needs_review"
    assert result.status == "needs_review"


def test_example_g_weekend_coverage_starts_monday():
    p700 = part("P-700", stock=0)
    po_line("PO-70", p700, 1, day(9))
    job("J-70", 1, day(13), [(p700, 1)], hours=(8,))

    result = job_coverage("J-70", AS_OF)

    assert result.lines[0].covered_date == day(9)
    assert result.start_date == day(11)
    assert result.ship_date == day(12)
    assert result.status == "on_time"


def test_missing_bom_or_routing_needs_review():
    p = part("P-110", stock=5)
    job("J-11", 1, day(20), [], hours=(8,))
    job("J-12", 1, day(20), [(p, 1)], hours=())

    results = {r.job_number: r for r in evaluate(AS_OF)}

    assert results["J-11"].status == "needs_review"
    assert results["J-12"].status == "needs_review"
    assert results["J-12"].ship_date is None


def test_other_revisions_are_ignored():
    from shop.models import BomLine, RoutingStep

    p = part("P-120", stock=1)
    record = job("J-13", 1, day(20), [(p, 1)], hours=(8,), revision="B")
    BomLine.objects.create(
        job=record, revision="A", line_number=1, part=p, quantity_required=5, circuit_role="power"
    )
    RoutingStep.objects.create(
        job=record, revision="A", sequence=10, work_center="Old", hours=Decimal(80)
    )

    result = job_coverage("J-13", AS_OF)

    assert [line.quantity_required for line in result.lines] == [Decimal(1)]
    assert result.production_days == 1
    assert result.status == "on_time"


def test_status_precedence():
    short_part = part("P-130", stock=0)
    pending_part = part("P-131", stock=0)
    receipt("R-131", po_line("PO-131", pending_part, 0, day(6)), 1, "pending")
    late_part = part("P-132", stock=0)
    po_line("PO-132", late_part, 9, day(18))
    # Short and needs review together: short wins.
    job("J-14", 1, day(5), [(short_part, 1), (pending_part, 1)])
    # Needs review and at risk together: needs review wins.
    pending_part_2 = part("P-133", stock=0)
    receipt("R-133", po_line("PO-133", pending_part_2, 0, day(6)), 1, "pending")
    job("J-15", 2, day(5), [(late_part, 1), (pending_part_2, 1)])

    results = {r.job_number: r for r in evaluate(AS_OF)}

    assert results["J-14"].status == "short"
    assert results["J-15"].status == "needs_review"


def test_shop_hours_setting_changes_production_days(settings):
    p100 = part("P-100", stock=5)
    job("J-10", 1, day(7), [(p100, 1)], hours=(20,))

    settings.SHOP_HOURS_PER_DAY = 10

    result = job_coverage("J-10", AS_OF)

    assert result.production_days == 2
    assert result.ship_date == day(6)


def test_shop_hours_default_is_eight(settings):
    assert settings.SHOP_HOURS_PER_DAY == 8


# Slice 16, Examples B and C: the lead-time estimate (D-146, D-147).
def test_example_b_shortage_list_gives_lead_time_estimates():
    example_e()

    result = shortages(AS_OF)

    assert [(s.part, s.estimated_arrival) for s in result] == [
        ("P-400", day(14)),
        ("P-500", day(3, month=2)),
    ]


def test_example_c_estimates_give_jobs_no_dates():
    example_e()
    shortages(AS_OF)

    results = {r.job_number: r for r in evaluate(AS_OF)}

    for number in ("J-42", "J-43"):
        result = results[number]
        assert (result.status, result.start_date, result.ship_date) == ("short", None, None)
