"""Slice 17: parts already issued to a job. Expected values come from the worked examples in
docs/slices/slice-17_spec.md. All data is synthetic."""

from decimal import Decimal

import pytest

from shop import coverage, import_contract
from shop.importers import import_file
from shop.models import BomLine
from tests.coverage_data import AS_OF, day, job, part, po_line
from tests.shop_files import ROWS, load_prerequisites, write_csv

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


def _import(tmp_path, **columns):
    row = {**ROWS["bom_lines"][0], **columns}
    return import_file("bom_lines", write_csv(tmp_path / "bom.csv", [row]))


def test_import_stores_the_quantity_and_blank_means_zero(tmp_path):
    load_prerequisites(tmp_path, import_file, upto="bom_lines")
    for columns, expected in [
        ({"quantity_issued": "0.5"}, Decimal("0.5")),
        ({"quantity_issued": ""}, Decimal(0)),
        ({"quantity_issued": "1"}, Decimal(1)),
        ({}, Decimal(0)),
    ]:
        assert _import(tmp_path, **columns).rejected == []
        assert BomLine.objects.get().quantity_issued == expected


def test_import_rejects_a_negative_quantity(tmp_path):
    load_prerequisites(tmp_path, import_file, upto="bom_lines")
    (rejected,) = _import(tmp_path, quantity_issued="-1").rejected
    assert "quantity_issued" in rejected.reason


def test_contract_lists_the_column():
    lines = import_contract.build()["$defs"]["bom_lines"]
    column = lines["properties"]["quantity_issued"]
    assert (column["type"], column["minimum"], column["default"]) == ("number", 0, 0)
    assert "quantity_issued" not in lines["required"]
