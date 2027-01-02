"""Slice 27: a delivery's parts can be used from the next working day. Expected values come from
the worked examples in docs/slices/slice-27_spec.md. All data is synthetic."""

import pytest

from shop import whatif
from shop.coverage import job_coverage
from tests.coverage_data import AS_OF, capacity, day, job, part, po_line
from tests.shop_files import ROWS, changed, import_set

pytestmark = pytest.mark.django_db


def waiting(promised, ship_by, hours=(8,)):
    """J-1 waits for one part, promised on this date."""
    component = part("P-1", stock=0)
    line = po_line("PO-1", component, 1, promised)
    job("J-1", 1, ship_by, [(component, 1)], hours=hours)
    return line


@pytest.mark.parametrize(
    ("promised", "usable", "ships"),
    [
        (day(6), day(7), day(8)),
        (day(8), day(11), day(12)),
        (day(9), day(11), day(12)),
        (day(10), day(11), day(12)),
        (AS_OF, day(5), day(6)),
    ],
    ids=["Wednesday", "Friday", "Saturday", "Sunday", "today"],
)
def test_example_1_parts_can_be_used_the_next_working_day(promised, usable, ships):
    waiting(promised, day(29))
    result = job_coverage("J-1", AS_OF)
    line = result.lines[0]
    assert line.sources[0].date == promised  # the supplier's date itself does not move
    assert (line.covered_date, result.parts_date) == (usable, usable)
    assert (result.start_date, result.ship_date) == (usable, ships)


def test_example_2_a_job_shaped_like_j_218():
    for name in ("Bus assembly", "Wiring", "Test"):
        capacity(name, 1)
    waiting(day(15), ship_by=day(28), hours=[("Bus assembly", 12), ("Wiring", 16), ("Test", 8)])
    result = job_coverage("J-1", AS_OF)
    assert (result.start_date, result.ship_date) == (day(18), day(25))
    assert result.status == "on_time"


def test_parts_in_stock_can_be_used_today():
    component = part("P-1", stock=1)
    job("J-1", 1, day(29), [(component, 1)])
    assert job_coverage("J-1", AS_OF).start_date == AS_OF


def test_example_3_a_delivery_verified_the_day_it_arrives_starts_work_that_day(tmp_path):
    friday = day(15)
    usual = {"hours_worked": []}

    import_set(tmp_path, receipts=[], **usual)
    before = job_coverage("J-1", friday)
    assert (before.start_date, before.ship_date) == (day(18), day(19))

    arrived = changed("po_lines", quantity_open="0")
    receipt = {"quantity_received": "2", "received_date": "2027-01-15"}
    import_set(tmp_path, po_lines=arrived, receipts=changed("receipts", **receipt), **usual)
    unverified = job_coverage("J-1", friday)
    assert (unverified.status, unverified.start_date) == ("needs_review", None)

    import_set(
        tmp_path, po_lines=arrived,
        stock=[*ROWS["stock"], {"part": "P-200", "quantity_on_hand": "2"}],
        receipts=changed("receipts", verification="verified", **receipt), **usual,
    )
    verified = job_coverage("J-1", friday)
    assert (verified.start_date, verified.ship_date) == (friday, day(18))


def test_example_4_a_late_delivery_hurts_a_working_day_sooner():
    waiting(day(11), ship_by=day(14))
    found = [(r.reference, r.job_number, r.first_late_date) for r in whatif.risks(AS_OF)]
    assert found == [("PO-1 line 1", "J-1", day(13))]


def test_a_what_if_allows_the_day_too():
    waiting(day(11), day(29))
    _, changes = whatif.compare([("PO-1 line 1", day(13))], AS_OF)
    assert [(c.before_ship_date, c.after_ship_date) for c in changes] == [(day(13), day(15))]
