"""Slice 19: shortages on released jobs. Expected values come from the worked examples in
docs/slices/slice-19_spec.md. All data is synthetic."""

from decimal import Decimal

import pytest

from shop import coverage
from tests.coverage_data import AS_OF, day, job, part, po_line

pytestmark = pytest.mark.django_db


def released(number, component, needs, issued=0):
    record = job(number, 1, day(29), [(component, needs)], status="released")
    record.bomline_set.update(quantity_issued=Decimal(issued))


def example_a():
    widget = part("P-1", stock=0)
    released("J-1", widget, needs=4, issued=2)
    job("J-9", 1, day(29), [(widget, 5)])


def test_example_a_one_entry_for_released_and_open_jobs():
    example_a()
    (found,) = coverage.shortages(AS_OF)
    assert found.total_short == Decimal(7)
    assert found.jobs == [("J-1", Decimal(2), "released"), ("J-9", Decimal(5), "open")]
    assert found.counted == []


def test_example_a_leaves_coverage_to_open_jobs():
    example_a()
    (open_job,) = coverage.evaluate(AS_OF)
    assert open_job.job_number == "J-9"
    assert open_job.lines[0].short_quantity == Decimal(5)


def test_example_b_supply_claimed_by_a_released_job_is_counted():
    widget = part("P-1", stock=0)
    po_line("PO-1", widget, 3, day(8))
    released("J-1", widget, needs=4)
    job("J-9", 1, day(29), [(widget, 2)])
    (found,) = coverage.shortages(AS_OF)
    assert found.total_short == Decimal(3)
    assert [(j.job_number, j.short_quantity) for j in found.jobs] == [("J-1", 1), ("J-9", 2)]
    (counted,) = found.counted
    assert (counted.kind, counted.reference, counted.quantity, counted.date) == (
        "purchase_order", "PO-1 line 1", Decimal(3), day(8)
    )


def test_one_line_shared_by_two_jobs_is_counted_once():
    """Example B with the claim split: 1 for the released job and 2 for the open one."""
    widget = part("P-1", stock=0)
    po_line("PO-1", widget, 3, day(8))
    released("J-1", widget, needs=1)
    job("J-9", 1, day(29), [(widget, 4)])
    (found,) = coverage.shortages(AS_OF)
    assert [(c.reference, c.quantity) for c in found.counted] == [("PO-1 line 1", Decimal(3))]


def test_example_c_everything_issued_is_not_short():
    released("J-1", part("P-1", stock=0), needs=4, issued=4)
    assert coverage.shortages(AS_OF) == []


def test_example_d_parts_short_on_the_floor_come_first():
    waiting, floor = part("P-2", stock=0), part("P-1", stock=0)
    job("J-8", 1, day(29), [(waiting, 4)])
    job("J-9", 1, day(29), [(waiting, 5)])
    record = job("J-1", 3, day(29), [(floor, 1)], status="released")
    assert record.priority > 1  # so priority alone would put P-2 first
    assert [s.part for s in coverage.shortages(AS_OF)] == ["P-1", "P-2"]
