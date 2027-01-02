"""Slice 11 cases 1 to 14: live delivery updates. Expected values come from
docs/slices/slice-11_spec.md, which takes them from the Slice 10 worked examples, with the
working day for verifying a delivery from slice-27_spec.md. All data is synthetic, and the secret
below is a test value, not a real one."""

import datetime
import json
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.utils import timezone

from shop import coverage, delivery_updates, whatif
from shop.models import AuditEvent, DeliveryUpdate, PurchaseOrderLine
from tests.coverage_data import AS_OF, day, job, part, po_line
from tests.test_whatif import example_v
from tests.workflow_data import post, signed_in

pytestmark = pytest.mark.django_db

SECRET = "synthetic-test-secret"
NOW = datetime.datetime(2027, 1, 4, 12, 0, tzinfo=datetime.UTC)  # Monday, today = AS_OF
URL = "/api/delivery-updates/incoming/"
SEED = Path(__file__).parent.parent / "seed_data"


@pytest.fixture(autouse=True)
def configured(settings, monkeypatch):
    settings.DELIVERY_UPDATE_SECRET = SECRET
    monkeypatch.setattr(delivery_updates, "now", lambda: NOW)


def message(message_id="M-1", *, po="PO-41", line=1, event="new_date", date="2027-01-13",
            sent_at="2027-01-04T09:00:00Z", sender="Synthetic Supply", **changes):
    body = {
        "message_id": message_id,
        "sender": sender,
        "sent_at": sent_at,
        "po_number": po,
        "line_number": line,
        "event": event,
        "date": date,
    }
    body.update(changes)
    return {key: value for key, value in body.items() if value is not None}


def send(body, secret=SECRET, signature=None):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    headers = {}
    if signature is None and secret is not None:
        signature = delivery_updates.sign(raw, secret)
    if signature is not None:
        headers["HTTP_X_SIGNATURE"] = signature
    return Client().post(URL, raw, content_type="application/json", **headers)


def sent(body):
    response = send(body)
    assert response.status_code in (200, 422), response.content
    return response.json()


def ships():
    return {j.job_number: (j.start_date, j.ship_date, j.status) for j in coverage.evaluate(AS_OF)}


def ship_changes(answer):
    return {
        c["job_number"]: (c["before_ship_date"], c["after_ship_date"]) for c in answer["changes"]
    }


# Case 1: Example A


def test_a_new_date_applies_and_records_what_changed():
    example_v()
    answer = sent(message())
    assert answer["result"] == "applied"
    assert answer["reference"] == "PO-41 line 1"
    assert ship_changes(answer) == {"J-41": ("2027-01-13", "2027-01-15")}
    assert ships()["J-41"] == (day(14), day(15), "on_time")
    assert ships()["J-42"] == (day(19), day(20), "on_time")
    assert PurchaseOrderLine.objects.get(po_number="PO-41").promised_date == day(11)


# Case 2: Example B


@pytest.mark.parametrize("order", [("M1", "M2"), ("M2", "M1")])
def test_the_latest_sent_wins_whatever_the_arrival_order(order):
    example_v()
    messages = {
        "M1": message("M1", date="2027-01-25", sent_at="2027-01-04T09:00:00Z"),
        "M2": message("M2", date="2027-01-13", sent_at="2027-01-04T10:00:00Z"),
    }
    answers = {name: sent(messages[name]) for name in order}
    assert answers["M2"]["result"] == "applied"
    if order[0] == "M1":
        assert answers["M1"]["result"] == "applied"
        assert ship_changes(answers["M1"]) == {
            "J-41": ("2027-01-13", "2027-01-20"),
            "J-42": ("2027-01-20", "2027-01-27"),
        }
    else:
        assert answers["M1"]["result"] == "ignored"
        assert answers["M1"]["reason"] == (
            "A newer update for PO-41 line 1 (message M2) was already applied."
        )
        assert answers["M1"]["changes"] == []
    assert ships()["J-41"] == (day(14), day(15), "on_time")
    assert ships()["J-42"] == (day(19), day(20), "on_time")


def test_of_two_messages_sent_at_the_same_moment_the_first_received_stands():
    example_v()
    sent(message("M1", date="2027-01-13"))
    second = sent(message("M2", date="2027-01-25"))
    assert second["result"] == "ignored"
    assert ships()["J-41"] == (day(14), day(15), "on_time")


# Case 3: Example C, revised by Slice 12


ARRIVED_41 = "Needs 2 from PO-41 line 1, which arrived on 2027-01-02 and is waiting for receiving."


def reasons(job_number):
    found = {j.job_number: j for j in coverage.evaluate(AS_OF)}[job_number]
    return [reason for line in found.lines for reason in line.reasons]


def test_arrived_needs_review_until_receiving_and_is_final():
    """Slice 12 case 1: Example C, revised (D-124)."""
    example_v()
    answer = sent(message(event="arrived", date="2027-01-02"))
    assert answer["result"] == "applied"
    assert ships()["J-41"] == (None, None, "needs_review")
    assert reasons("J-41") == [ARRIVED_41]
    assert ships()["J-42"] == (day(19), day(20), "on_time")
    assert ship_changes(answer) == {"J-41": ("2027-01-13", None)}
    later = sent(message("M-2", date="2027-01-20", sent_at="2027-01-04T11:00:00Z"))
    assert later["result"] == "ignored"
    assert "already arrived on 2027-01-02" in later["reason"]
    assert ships()["J-41"] == (None, None, "needs_review")


def test_an_arrived_line_has_no_overdue_warning():
    """Slice 12 case 2."""
    p410 = part("P-410")
    po_line("PO-43", p410, 1, day(18, year=2026, month=12))
    job("J-43", 1, day(29), [(p410, 1)])
    sent(message(po="PO-43", event="arrived", date="2027-01-04"))
    assert ships()["J-43"] == (None, None, "needs_review")
    assert reasons("J-43") == [
        "Needs 1 from PO-43 line 1, which arrived on 2027-01-04 and is waiting for receiving."
    ]


# Case 4: Example D


def test_a_new_date_clears_an_overdue_warning():
    p410 = part("P-410")
    po_line("PO-43", p410, 1, day(18, year=2026, month=12))
    job("J-43", 1, day(29), [(p410, 1)])
    assert ships()["J-43"] == (None, None, "needs_review")
    answer = sent(message(po="PO-43", date="2027-01-11"))
    assert ships()["J-43"] == (day(12), day(13), "on_time")
    assert ship_changes(answer) == {"J-43": (None, "2027-01-13")}


# Case 5: Example E


def test_seed_data_po_303_a_week_late_puts_j218_at_risk():
    call_command("seed_shop", str(SEED / "synthetic_shop"), stdout=StringIO())
    answer = sent(message(po="PO-303", date="2027-01-22"))
    changed = {c["job_number"]: c for c in answer["changes"]}
    assert (changed["J-218"]["before_verdict"], changed["J-218"]["after_verdict"]) == (
        "ready", "at_risk"
    )
    assert changed["J-218"]["after_ship_date"] == "2027-02-01"
    assert [j for j, c in changed.items() if c["before_verdict"] != c["after_verdict"]] == [
        "J-218"
    ]


def test_seed_data_po_303_arrived_puts_j218_in_review():
    """Slice 12 case 4 (D-124)."""
    call_command("seed_shop", str(SEED / "synthetic_shop"), stdout=StringIO())
    answer = sent(message(po="PO-303", event="arrived", date="2027-01-04"))
    changed = {c["job_number"]: c for c in answer["changes"]}
    assert (changed["J-218"]["before_verdict"], changed["J-218"]["after_verdict"]) == (
        "ready", "needs_review"
    )
    assert (
        "Needs 1 from PO-303 line 1, which arrived on 2027-01-04 and is waiting for receiving."
        in reasons("J-218")
    )


# Case 6: signatures


@pytest.mark.parametrize(("secret", "signature", "status"), [
    (None, None, 401),
    ("another-secret", None, 401),
    (SECRET, "sha256=0000", 401),
    (SECRET, "not-a-signature", 401),
])
def test_unsigned_or_wrongly_signed_messages_are_refused(secret, signature, status):
    example_v()
    response = send(message(), secret=secret, signature=signature)
    assert response.status_code == status
    assert "X-Signature" in response.json()["detail"]
    assert not DeliveryUpdate.objects.exists()


@pytest.mark.parametrize("debug", [True, False])
def test_a_badly_formed_signature_is_refused_without_showing_the_secret(settings, debug):
    """Slice 23 case 8: with debug pages on, a crash here would print the secret."""
    settings.DEBUG = debug
    client = Client(raise_request_exception=False)
    response = client.post(URL, b"{}", content_type="application/json",
                           HTTP_X_SIGNATURE="sha256=\xe9", HTTP_ACCEPT="text/html")
    assert response.status_code == 401
    assert "X-Signature header is missing or wrong" in response.content.decode()
    assert SECRET.encode() not in response.content
    assert not DeliveryUpdate.objects.exists()


@pytest.mark.parametrize("broken", ["MessageSerializer", "now", "_process", "_audit"])
def test_a_crash_after_the_signature_check_does_not_show_the_secret(settings, monkeypatch, broken):
    """Slice 23 case 9: an unexpected error on a signed message, with debug pages on."""
    settings.DEBUG = True

    def crash(*args, **kwargs):
        raise RuntimeError("synthetic crash")

    monkeypatch.setattr(delivery_updates, broken, crash)
    body = json.dumps(message()).encode()
    # A development server also lists its environment variables on the page.
    client = Client(raise_request_exception=False, JRG_DELIVERY_UPDATE_SECRET=SECRET)
    response = client.post(URL, body, content_type="application/json", HTTP_ACCEPT="text/html",
                           HTTP_X_SIGNATURE=delivery_updates.sign(body, SECRET))
    assert response.status_code == 500
    assert b"synthetic crash" in response.content
    assert b"JRG_DELIVERY_UPDATE_SECRET" in response.content
    assert SECRET.encode() not in response.content


def test_without_a_secret_every_message_is_refused(settings):
    settings.DELIVERY_UPDATE_SECRET = ""
    example_v()
    response = send(message(), secret="")
    assert response.status_code == 503
    assert "JRG_DELIVERY_UPDATE_SECRET" in response.json()["detail"]
    assert not DeliveryUpdate.objects.exists()


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", json.dumps({"sender": "x"}).encode()])
def test_a_body_without_a_message_id_is_refused_and_not_stored(raw):
    response = send(raw)
    assert response.status_code == 400
    assert "message_id" in response.json()["detail"] or "JSON" in response.json()["detail"]
    assert not DeliveryUpdate.objects.exists()


# Case 7: checks


@pytest.mark.parametrize(("changes", "words"), [
    ({"sender": None}, "sender"),
    ({"event": "lost"}, "event"),
    ({"date": "13/01/2027"}, "date"),
    ({"line_number": "one"}, "line_number"),
    ({"sent_at": "2027-01-04T12:05:01Z"}, "ahead of"),
    ({"sent_at": "2027-01-04 09:00"}, "time zone"),
    ({"po": "PO-99"}, "No purchase-order line PO-99 line 1"),
    ({"line": 2}, "No purchase-order line PO-41 line 2"),
    ({"date": "2027-01-03"}, "before today"),
    ({"date": "2028-01-06"}, "2028-01-06 is more than 366 days"),
    ({"event": "arrived", "date": "2027-01-05"}, "after today"),
])
def test_a_message_that_cannot_be_used_fails_with_a_reason(changes, words):
    example_v()
    before = ships()
    response = send(message(**changes))
    assert response.status_code == 422
    answer = response.json()
    assert answer["result"] == "failed"
    assert words in answer["reason"]
    assert DeliveryUpdate.objects.get().result == "failed"
    assert ships() == before


@pytest.mark.parametrize("changes", [
    {"sent_at": "2027-01-04T12:05:00Z"},  # exactly 5 minutes ahead
    {"sent_at": "2027-01-04T07:00:00-05:00"},  # another time zone
    {"date": "2027-01-04"},  # today
    {"event": "shipped", "date": "2028-01-05"},  # 366 days ahead
    {"event": "arrived", "date": "2027-01-04"},
])
def test_the_limits_themselves_are_allowed(changes):
    example_v()
    assert sent(message(**changes))["result"] == "applied"


# Case 8


def test_a_fully_received_line_is_ignored():
    example_v()
    PurchaseOrderLine.objects.filter(po_number="PO-41").update(quantity_open=0)
    answer = sent(message())
    assert answer["result"] == "ignored"
    assert "fully received" in answer["reason"]


# Case 9: duplicates


def test_the_same_message_twice_changes_nothing_the_second_time():
    example_v()
    first = sent(message())
    second = sent(message())
    assert second == first
    assert DeliveryUpdate.objects.count() == 1
    assert AuditEvent.objects.filter(action__startswith="delivery_update").count() == 1


def test_the_same_id_with_other_content_is_refused():
    example_v()
    sent(message())
    response = send(message(date="2027-01-20"))
    assert response.status_code == 409
    assert "M-1" in response.json()["detail"]
    assert DeliveryUpdate.objects.get().date == day(13)
    assert ships()["J-41"] == (day(14), day(15), "on_time")


def test_a_failed_message_sent_again_is_tried_again():
    example_v()
    assert sent(message(po="PO-60"))["result"] == "failed"
    po_line("PO-60", PurchaseOrderLine.objects.get(po_number="PO-41").part, 1, day(25))
    again = sent(message(po="PO-60"))
    assert again["result"] == "applied"
    assert DeliveryUpdate.objects.count() == 1


# Case 10: retry


def retry(client, update_id):
    return post(client, f"/api/delivery-updates/{update_id}/retry/")


def test_a_buyer_can_try_a_failed_message_again_after_the_import():
    example_v()
    sent(message(po="PO-60"))
    record = DeliveryUpdate.objects.get()
    po_line("PO-60", PurchaseOrderLine.objects.get(po_number="PO-41").part, 1, day(25))
    response = retry(signed_in("bea", "buyer"), record.pk)
    assert response.status_code == 200, response.content
    assert response.json()["result"] == "applied"
    assert response.json()["reference"] == "PO-60 line 1"


def test_only_a_buyer_can_try_again():
    example_v()
    sent(message(po="PO-60"))
    record = DeliveryUpdate.objects.get()
    response = retry(signed_in("pat", "planner"), record.pk)
    assert response.status_code == 403
    assert "Buyer" in response.json()["detail"]
    assert DeliveryUpdate.objects.get().result == "failed"


def test_only_a_failed_message_can_be_tried_again():
    example_v()
    sent(message())
    response = retry(signed_in("bea", "buyer"), DeliveryUpdate.objects.get().pk)
    assert response.status_code == 409
    assert retry(signed_in("bob", "buyer"), 999).status_code == 404


def test_a_retry_that_still_fails_keeps_the_reason():
    example_v()
    sent(message(po="PO-60"))
    response = retry(signed_in("bea", "buyer"), DeliveryUpdate.objects.get().pk)
    assert response.status_code == 200
    assert response.json()["result"] == "failed"
    assert "PO-60" in response.json()["reason"]


# Case 11: audit


def test_every_stored_message_and_retry_is_audited():
    example_v()
    sent(message("A"))
    sent(message("B", sent_at="2027-01-04T08:00:00Z"))
    sent(message("C", po="PO-60"))
    retry(signed_in("bea", "buyer"), DeliveryUpdate.objects.get(message_id="C").pk)
    events = list(AuditEvent.objects.order_by("id").values_list("actor", "action", "target"))
    assert events == [
        ("Synthetic Supply", "delivery_update_applied", "A"),
        ("Synthetic Supply", "delivery_update_ignored", "B"),
        ("Synthetic Supply", "delivery_update_failed", "C"),
        ("bea", "delivery_update_retried", "C"),
    ]


# Case 12: status


def test_the_list_gives_status_failed_and_recent_messages():
    example_v()
    sent(message("A"))
    sent(message("B", sent_at="2027-01-04T08:00:00Z"))
    sent(message("C", po="PO-60"))
    body = signed_in("reader").get("/api/delivery-updates/").json()
    assert body["status"] == {
        "configured": True,
        "last_received_at": "2027-01-04T12:00:00Z",
        "applied": 1,
        "ignored": 1,
        "failed": 1,
    }
    assert [u["message_id"] for u in body["failed"]] == ["C"]
    assert [u["message_id"] for u in body["recent"]] == ["C", "B", "A"]


def test_the_status_says_when_no_secret_is_set(settings):
    settings.DELIVERY_UPDATE_SECRET = ""
    body = signed_in("reader").get("/api/delivery-updates/").json()
    assert body["status"] == {
        "configured": False, "last_received_at": None, "applied": 0, "ignored": 0, "failed": 0,
    }


def test_the_list_needs_a_signed_in_user():
    assert Client().get("/api/delivery-updates/").status_code == 403


# Case 13


def test_tipping_points_start_from_the_supplier_date():
    example_v()
    sent(message(po="PO-42", date="2027-01-19"))
    found = {(r.reference, r.job_number): r for r in whatif.risks(AS_OF)}
    risk = found[("PO-42 line 1", "J-42")]
    assert (risk.promised_date, risk.first_late_date) == (day(19), day(20))


def test_an_arrived_delivery_has_no_tipping_point():
    example_v()
    sent(message(event="arrived", date="2027-01-04"))
    assert "PO-41 line 1" not in {r.reference for r in whatif.risks(AS_OF)}


# Case 14


def test_the_command_signs_and_sends_through_the_same_code():
    example_v()
    out = StringIO()
    call_command(
        "send_delivery_update", "PO-41", "1", "new_date", "2027-01-13",
        "--sender", "Synthetic Supply", "--message-id", "CMD-1", stdout=out,
    )
    record = DeliveryUpdate.objects.get()
    assert (record.message_id, record.result) == ("CMD-1", "applied")
    assert "applied" in out.getvalue()
    assert "J-41" in out.getvalue()


def test_the_command_needs_the_secret(settings):
    settings.DELIVERY_UPDATE_SECRET = ""
    with pytest.raises(CommandError, match="JRG_DELIVERY_UPDATE_SECRET"):
        call_command("send_delivery_update", "PO-41", "1", "new_date", "2027-01-13")



def test_a_fixed_clock_can_be_set_for_the_demonstration(settings, monkeypatch):
    monkeypatch.undo()  # the real now(), not the test's stand-in
    settings.DELIVERY_UPDATE_SECRET = SECRET
    settings.DELIVERY_UPDATE_CLOCK = "2027-01-04T12:00:00Z"
    assert delivery_updates.now() == NOW
    settings.DELIVERY_UPDATE_CLOCK = ""
    assert abs(delivery_updates.now() - timezone.now()) < datetime.timedelta(minutes=1)
