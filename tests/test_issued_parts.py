"""Slice 17: parts already issued to a job. Expected values come from the worked examples in
docs/slices/slice-17_spec.md. All data is synthetic."""

from decimal import Decimal

import pytest

from shop import coverage, import_contract
from shop.models import BomLine
from tests.coverage_data import AS_OF, day, job, part, po_line
from tests.shop_files import changed, import_set, refusal

pytestmark = pytest.mark.django_db


def issue(record, quantity):
    record.bomline_set.update(quantity_issued=Decimal(quantity))


def five_released_and_one_open(widget, issued):
    for number in range(1, 6):
        issue(job(f"J-{number}", 1, day(29), [(widget, 4)], status="released"), issued)
    job("J-9", 1, day(29), [(widget, 4)])


def only_line():
    (found,) = coverage.evaluate(AS_OF)
    return found.lines[0]


def test_example_a_issued_parts_are_not_claimed_again():
    five_released_and_one_open(part("P-1", stock=12), issued=4)
    line = only_line()
    assert line.status == coverage.LineStatus.COVERED
    assert [(s.kind, s.quantity) for s in line.sources] == [("stock", Decimal(4))]


@pytest.mark.parametrize("on_order", [0, 4])
def test_example_b_nothing_recorded_as_issued(on_order):
    widget = part("P-1", stock=12)
    if on_order:
        po_line("PO-1", widget, on_order, day(8))
    five_released_and_one_open(widget, issued=0)
    assert only_line().short_quantity == Decimal(4)


def test_example_c_part_of_the_quantity_is_issued():
    widget = part("P-1", stock=2)
    issue(job("J-1", 1, day(29), [(widget, 4)], status="released"), 3)
    job("J-9", 1, day(29), [(widget, 2)])
    assert only_line().short_quantity == Decimal(1)


def test_example_d_more_issued_than_needed():
    widget = part("P-1", stock=2)
    issue(job("J-1", 1, day(29), [(widget, 4)], status="released"), 6)
    job("J-9", 1, day(29), [(widget, 2)])
    assert only_line().status == coverage.LineStatus.COVERED


def test_issued_to_an_open_job_changes_nothing():
    issue(job("J-9", 1, day(29), [(part("P-1", stock=1), 4)]), 4)
    assert only_line().short_quantity == Decimal(3)


def test_import_stores_the_quantity_and_blank_means_zero(tmp_path):
    for value, expected in [
        ("0.5", Decimal("0.5")), ("", Decimal(0)), ("1", Decimal(1)), (None, Decimal(0)),
    ]:
        import_set(tmp_path, bom_lines=changed("bom_lines", quantity_issued=value))
        assert BomLine.objects.get(line_number=1).quantity_issued == expected


def test_import_refuses_a_negative_quantity(tmp_path):
    (problem,) = refusal(tmp_path, bom_lines=changed("bom_lines", quantity_issued="-1"))
    assert "quantity_issued" in problem


def test_contract_lists_the_column():
    lines = import_contract.build()["$defs"]["bom_lines"]
    column = lines["properties"]["quantity_issued"]
    assert (column["type"], column["minimum"], column["default"]) == ("number", 0, 0)
    assert "quantity_issued" not in lines["required"]
