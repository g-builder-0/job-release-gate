"""Slice 10 cases 1 to 6 and 8: deliveries on another day, and tipping points. Expected values come
from docs/slices/slice-10_spec.md, with the working day for verifying a delivery from
slice-27_spec.md. All data is synthetic."""

import pytest

from accounts.models import User
from shop.models import AuditEvent, PurchaseOrderLine
from tests import compliance_data
from tests.coverage_data import capacity, day, job, part, po_line
from tests.workflow_data import AS_OF_QUERY, post, signed_in

pytestmark = pytest.mark.django_db


def example_v():
    p400 = part("P-400")
    po_line("PO-41", p400, 2, day(11))
    po_line("PO-42", p400, 2, day(18))
    job("J-41", 1, day(15), [(p400, 2)])
    job("J-42", 2, day(21), [(p400, 2)])


def ask(*moves, client=None):
    deliveries = [{"reference": reference, "date": date} for reference, date in moves]
    client = client or signed_in(f"reader-{User.objects.count()}")
    return post(client, f"/api/what-if/{AS_OF_QUERY}", {"deliveries": deliveries})


def answer(*moves):
    response = ask(*moves)
    assert response.status_code == 200, response.json()
    return response.json()


def dates(body):
    return {j["job_number"]: (j["start_date"], j["ship_date"], j["status"]) for j in body["jobs"]}


def ship_changes(body):
    return {c["job_number"]: (c["before_ship_date"], c["after_ship_date"]) for c in body["changes"]}


def test_nothing_moved_is_the_same_as_coverage():
    example_v()
    body = answer()
    current = signed_in("other").get(f"/api/coverage/{AS_OF_QUERY}").json()
    assert body["as_of"] == "2027-01-04"
    assert body["jobs"] == current["jobs"]
    assert dates(body) == {
        "J-41": ("2027-01-12", "2027-01-13", "on_time"),
        "J-42": ("2027-01-19", "2027-01-20", "on_time"),
    }
    assert body["changes"] == []


def test_a_small_delay_moves_one_job():
    example_v()
    body = answer(("PO-41 line 1", "2027-01-13"))
    assert dates(body)["J-41"] == ("2027-01-14", "2027-01-15", "on_time")
    assert ship_changes(body) == {"J-41": ("2027-01-13", "2027-01-15")}


def test_a_long_delay_passes_the_parts_on_and_hits_two_jobs():
    example_v()
    body = answer(("PO-41 line 1", "2027-01-25"))
    assert dates(body) == {
        "J-41": ("2027-01-19", "2027-01-20", "at_risk"),
        "J-42": ("2027-01-26", "2027-01-27", "at_risk"),
    }
    assert ship_changes(body) == {
        "J-41": ("2027-01-13", "2027-01-20"),
        "J-42": ("2027-01-20", "2027-01-27"),
    }
    sources = {j["job_number"]: j["lines"][0]["sources"] for j in body["jobs"]}
    assert [(s["reference"], s["date"]) for s in sources["J-42"]] == [
        ("PO-41 line 1", "2027-01-25")
    ]


def test_two_deliveries_can_move_at_once():
    example_v()
    body = answer(("PO-41 line 1", "2027-01-25"), ("PO-42 line 1", "2027-01-12"))
    assert dates(body) == {
        "J-41": ("2027-01-13", "2027-01-14", "on_time"),
        "J-42": ("2027-01-26", "2027-01-27", "at_risk"),
    }


def test_the_verdict_follows():
    cb, mc = compliance_data.tennant_parts("OL-5")[:2]
    ol = compliance_data.part("OL-10", sccr_a=10_000, stock=None)
    po_line("PO-50", ol, 1, day(11))
    compliance_data.job("J-90", [cb, mc, ol], promised=day(13))
    assert answer(("PO-50 line 1", "2027-01-14"))["changes"] == [{
        "job_number": "J-90",
        "promised_ship_date": "2027-01-13",
        "before_ship_date": "2027-01-13",
        "after_ship_date": "2027-01-18",
        "before_verdict": "ready",
        "after_verdict": "at_risk",
    }]


def test_a_new_date_resolves_an_overdue_delivery():
    p410 = part("P-410")
    po_line("PO-43", p410, 1, day(18, year=2026, month=12))
    job("J-43", 1, day(29), [(p410, 1)])
    assert dates(answer())["J-43"] == (None, None, "needs_review")
    body = answer(("PO-43 line 1", "2027-01-11"))
    assert dates(body)["J-43"] == ("2027-01-12", "2027-01-13", "on_time")
    assert ship_changes(body) == {"J-43": (None, "2027-01-13")}


@pytest.mark.parametrize("date", ["2027-01-04", "2028-01-05"])  # as of, and 366 days later
def test_the_first_and_last_allowed_dates(date):
    example_v()
    assert ask(("PO-41 line 1", date)).status_code == 200


@pytest.mark.parametrize(("moves", "message"), [
    ([("PO-99 line 1", "2027-01-11")], "No open purchase-order line matches PO-99 line 1."),
    ([("PO-41 line 2", "2027-01-11")], "No open purchase-order line matches PO-41 line 2."),
    ([("PO-40 line 1", "2027-01-11")], "No open purchase-order line matches PO-40 line 1."),
    ([("PO-41 line 1", "2027-01-11"), ("PO-41 line 1", "2027-01-12")],
     "PO-41 line 1 is listed twice. Give it one date."),
    ([("PO-41 line 1", "2027-01-03")],
     "PO-41 line 1: choose a date from 2027-01-04 to 2028-01-05."),
    ([("PO-41 line 1", "2028-01-06")],
     "PO-41 line 1: choose a date from 2027-01-04 to 2028-01-05."),
])
def test_a_move_that_makes_no_sense_is_refused(moves, message):
    example_v()
    po_line("PO-40", part("P-401"), 0, day(11))  # fully received
    response = ask(*moves)
    assert response.status_code == 400
    assert response.json() == {"deliveries": [message]}


def test_a_malformed_date_is_refused():
    example_v()
    response = ask(("PO-41 line 1", "01/11/2027"))
    assert response.status_code == 400
    assert "Give the date as YYYY-MM-DD, for example 2027-01-04." in str(response.json())


def test_nothing_is_saved():
    example_v()
    before = list(PurchaseOrderLine.objects.order_by("pk").values())
    answer(("PO-41 line 1", "2027-01-25"))
    assert list(PurchaseOrderLine.objects.order_by("pk").values()) == before
    assert not AuditEvent.objects.exists()


def test_signed_out_is_refused(client):
    assert ask(client=client).status_code in (401, 403)


def risks(client=None):
    response = (client or signed_in("reader")).get(f"/api/delivery-risks/{AS_OF_QUERY}")
    assert response.status_code == 200, response.json()
    return response.json()


def tips(body):
    return [(r["reference"], r["job_number"], r["first_late_date"]) for r in body["risks"]]


def test_tipping_points_fewest_days_to_spare_first():
    example_v()
    body = risks()
    assert body["as_of"] == "2027-01-04"
    assert tips(body) == [
        ("PO-42 line 1", "J-42", "2027-01-20"),
        ("PO-41 line 1", "J-41", "2027-01-14"),
        ("PO-41 line 1", "J-42", "2027-01-20"),
    ]
    assert body["risks"][1] == {
        "reference": "PO-41 line 1",
        "promised_date": "2027-01-11",
        "first_late_date": "2027-01-14",
        "job_number": "J-41",
        "promised_ship_date": "2027-01-15",
    }


def test_a_friday_or_weekend_arrival_is_used_on_monday():
    p420 = part("P-420")
    po_line("PO-44", p420, 1, day(11))
    job("J-44", 1, day(19), [(p420, 1)])
    assert tips(risks()) == [("PO-44 line 1", "J-44", "2027-01-18")]


def test_a_job_that_is_late_anyway_has_no_tipping_point():
    p420 = part("P-420")
    po_line("PO-44", p420, 1, day(11))
    job("J-44", 1, day(11), [(p420, 1)])
    assert tips(risks()) == []


def test_an_overdue_delivery_is_counted_from_the_as_of_date():
    p410 = part("P-410")
    po_line("PO-43", p410, 1, day(18, year=2026, month=12))
    job("J-43", 1, day(29), [(p410, 1)])
    assert tips(risks()) == [("PO-43 line 1", "J-43", "2027-01-28")]


def test_an_overdue_delivery_that_is_already_too_late_has_no_tipping_point():
    """Arriving on the as-of date, 2027-01-04, it would still ship on 01-06."""
    p410 = part("P-410")
    po_line("PO-43", p410, 1, day(18, year=2026, month=12))
    job("J-43", 1, day(4), [(p410, 1)])
    assert tips(risks()) == []


def test_signed_out_gets_no_tipping_points(client):
    assert client.get(f"/api/delivery-risks/{AS_OF_QUERY}").status_code in (401, 403)


def test_a_late_arrival_counts_the_wait_for_a_work_center():
    """Slice 22 case 23. One person in Wiring, who works on J-1 from 2027-01-13 to 2027-01-15.
    J-2 needs one day. If its part arrives by 2027-01-11 it goes before J-1; if on the 12th, it
    must wait until the 18th and ships on the 19th."""
    capacity("Wiring", 1)
    first, second = part("P-430"), part("P-431")
    po_line("PO-45", first, 1, day(12))
    po_line("PO-46", second, 1, day(6))
    job("J-1", 1, day(18), [(first, 1)], hours=[("Wiring", 24)])
    job("J-2", 2, day(15), [(second, 1)], hours=[("Wiring", 8)])
    assert ("PO-46 line 1", "J-2", "2027-01-12") in tips(risks())


def test_a_move_can_make_another_job_wait():
    """Slice 22 case 23: J-1's parts arrive a day later, so J-2, which needs three days and does
    not fit before it, also moves a day."""
    capacity("Wiring", 1)
    first = part("P-430")
    po_line("PO-45", first, 1, day(4))
    job("J-1", 1, day(29), [(first, 1)], hours=[("Wiring", 16)])
    job("J-2", 2, day(12), [(part("P-431", stock=1), 1)], hours=[("Wiring", 24)])
    assert answer()["changes"] == []
    assert ship_changes(answer(("PO-45 line 1", "2027-01-05"))) == {
        "J-1": ("2027-01-07", "2027-01-08"),
        "J-2": ("2027-01-12", "2027-01-13"),
    }
    assert tips(risks()) == [("PO-45 line 1", "J-1", "2027-01-27")]  # J-2 is not late for good
