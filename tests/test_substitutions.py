"""Slice 4 substitution workflow, Examples S to W. Expected values come from
docs/slices/slice-4_spec.md, where the arithmetic is shown. All data is synthetic."""

import pytest

from shop.models import AuditEvent, Job, SubstitutionRequest
from tests.compliance_data import family, job, part, tennant_parts
from tests.workflow_data import (
    alternate,
    decide,
    post,
    request_substitute,
    signed_in,
    verdict,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def buyer():
    return signed_in("buyer-1", "buyer")


@pytest.fixture
def engineer():
    return signed_in("engineer-1", "engineer")


@pytest.fixture
def approver():
    return signed_in("approver-1", "rule_approver")


@pytest.fixture
def example_s():
    job("J-80", lines=tennant_parts("OL-5"))
    part("OL-10", sccr_a=10_000)


@pytest.fixture
def example_u():
    job("J-81", lines=tennant_parts("OL-10"))
    part("OL-5", sccr_a=5_000)


def test_example_s_request_shows_before_and_after(buyer, example_s):
    response = request_substitute(buyer)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "requested"
    assert (body["job_number"], body["line_number"]) == ("J-80", 3)
    assert (body["original_part"], body["substitute"]) == ("OL-5", "OL-10")
    assert body["requested_by"] == "buyer-1"
    assert body["before"]["verdict"] == "blocked"
    assert body["before"]["computed_sccr_a"] == 5000
    assert body["after"]["verdict"] == "ready_with_deviations"
    assert body["after"]["computed_sccr_a"] == 10000
    assert body["after"]["ship_date"] == "2027-01-05"


def test_example_s_approval_makes_a_deviation(buyer, engineer, example_s):
    request_id = request_substitute(buyer).json()["id"]

    response = decide(engineer, request_id, "approve", "Same family, higher rating.")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert body["decided_by"] == "engineer-1"
    assert body["decision_reason"] == "Same family, higher rating."
    assert body["before"]["verdict"] == "blocked"
    assert body["after"]["verdict"] == "ready_with_deviations"
    v = verdict(engineer)
    assert v["verdict"] == "ready_with_deviations"
    assert v["computed_sccr_a"] == 10000
    assert v["deviations"] == [{
        "substitution_id": request_id,
        "line_number": 3,
        "original_part": "OL-5",
        "substitute": "OL-10",
        "approved_by": "engineer-1",
        "reason": "Same family, higher rating.",
    }]


def test_example_t_rejection_changes_nothing(buyer, engineer, example_s):
    request_id = request_substitute(buyer).json()["id"]

    response = decide(engineer, request_id, "reject", "Not on the approved drawing.")

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    v = verdict(engineer)
    assert (v["verdict"], v["computed_sccr_a"], v["deviations"]) == ("blocked", 5000, [])


def test_example_u_approval_refused_below_required_rating(buyer, engineer, example_u):
    created = request_substitute(buyer, job="J-81", substitute="OL-5").json()
    assert created["before"]["verdict"] == "ready"
    assert created["after"]["verdict"] == "blocked"

    response = decide(engineer, created["id"], "approve")

    assert response.status_code == 409
    body = response.json()
    assert "fail" in body["detail"]
    assert any(reason.startswith("R-03:") for reason in body["reasons"])
    assert SubstitutionRequest.objects.get().status == "requested"
    assert verdict(engineer, "J-81")["verdict"] == "ready"


def test_example_v_alternate_breaker_needs_rule_approval(
    buyer, engineer, approver, example_u, r09_unreviewed
):
    part("CB-30", basis="unknown", interrupting_a=30_000)
    alternate("CB-25", "CB-30")
    request_id = request_substitute(buyer, job="J-81", line=1, substitute="CB-30").json()["id"]

    assert decide(engineer, request_id, "approve").status_code == 200

    v = verdict(engineer, "J-81")
    assert v["verdict"] == "needs_review"
    assert "R-09: Rule R-09 has not been reviewed, so it cannot pass a job." in v["reasons"]

    assert post(approver, "/api/rules/R-09/approve/").status_code == 201

    assert verdict(engineer, "J-81")["verdict"] == "ready_with_deviations"


@pytest.mark.parametrize("substitute, interrupting_a, approved_alternate", [
    ("CB-30", 30_000, False),  # not an approved alternate
    ("CB-20", 20_000, True),   # approved, but 20,000 < 25,000
])
def test_example_v_r09_fails_and_approval_is_refused(
    buyer, engineer, example_u, substitute, interrupting_a, approved_alternate
):
    part(substitute, basis="unknown", interrupting_a=interrupting_a)
    if approved_alternate:
        alternate("CB-25", substitute)
    created = request_substitute(buyer, job="J-81", line=1, substitute=substitute).json()

    assert created["after"]["verdict"] == "blocked"
    response = decide(engineer, created["id"], "approve")

    assert response.status_code == 409
    assert any(reason.startswith("R-09:") for reason in response.json()["reasons"])


def test_example_v_alternate_in_another_family_does_not_count(buyer, engineer, example_u):
    family("SB", "UL 891")
    part("CB-30", basis="unknown", interrupting_a=30_000)
    alternate("CB-25", "CB-30", family_code="SB")
    created = request_substitute(buyer, job="J-81", line=1, substitute="CB-30").json()

    assert decide(engineer, created["id"], "approve").status_code == 409


def test_example_w_substitute_supply_is_claimed(buyer, engineer):
    job("J-80", lines=tennant_parts("OL-5"))
    part("OL-10", sccr_a=10_000, stock=None)

    after = request_substitute(buyer).json()["after"]

    assert (after["verdict"], after["supply_status"]) == ("blocked", "short")
    assert after["compliance_status"] == "pass"
    assert "Short 1 of OL-10." in after["reasons"]


def test_request_detail_and_list(buyer, example_s):
    request_id = request_substitute(buyer).json()["id"]

    detail = buyer.get(f"/api/substitutions/{request_id}/?as_of=2027-01-04")
    listing = buyer.get("/api/substitutions/")

    assert detail.status_code == 200
    assert detail.json()["after"]["verdict"] == "ready_with_deviations"
    assert [r["id"] for r in listing.json()["substitutions"]] == [request_id]


@pytest.mark.parametrize("changes, field, message", [
    ({"job": "J-404"}, "job_number", "No job J-404."),
    ({"line": 9}, "line_number", "J-80 has no line 9 at revision A."),
    ({"substitute": "P-404"}, "substitute", "No part P-404."),
    ({"substitute": "OL-5"}, "substitute", "OL-5 is already the part on line 3."),
    ({"reason": "  "}, "reason", "Say why the substitute is needed."),
])
def test_bad_requests_are_refused(buyer, example_s, changes, field, message):
    response = request_substitute(buyer, **changes)

    assert response.status_code == 400
    assert response.json()[field] == [message]


def test_line_at_another_revision_is_refused(buyer, example_s):
    Job.objects.filter(job_number="J-80").update(revision="B", drawing_revision="B")

    response = request_substitute(buyer)

    assert response.status_code == 400
    assert response.json()["line_number"] == ["J-80 has no line 3 at revision B."]


def test_one_active_request_per_line(buyer, engineer, example_s):
    first = request_substitute(buyer).json()["id"]

    second = request_substitute(buyer)

    assert second.status_code == 400
    assert second.json()["line_number"] == [
        f"Line 3 of J-80 already has an active substitution request ({first})."
    ]
    decide(engineer, first, "reject")
    assert request_substitute(buyer).status_code == 201


def test_decisions_need_a_requested_request_and_a_reason(buyer, engineer, example_s):
    request_id = request_substitute(buyer).json()["id"]

    blank = decide(engineer, request_id, "approve", reason="")
    assert blank.status_code == 400
    assert blank.json()["reason"] == ["Say why you made this decision."]

    decide(engineer, request_id, "reject")
    again = decide(engineer, request_id, "approve")
    assert again.status_code == 409
    assert again.json()["detail"] == f"Substitution request {request_id} is already rejected."
    assert decide(engineer, 999, "approve").status_code == 404


def test_audit_trail_records_each_change(buyer, engineer, example_s):
    request_id = request_substitute(buyer).json()["id"]
    decide(engineer, request_id, "approve", "Same family, higher rating.")

    events = engineer.get("/api/audit/").json()["events"]

    assert [(e["actor"], e["action"], e["target"]) for e in events] == [
        ("buyer-1", "substitution_requested", f"substitution {request_id}"),
        ("engineer-1", "substitution_approved", f"substitution {request_id}"),
    ]
    assert events[0]["details"] == {
        "job": "J-80", "line": 3, "original": "OL-5", "substitute": "OL-10",
        "reason": "OL-5 is short.",
    }
    assert events[1]["details"] == {"reason": "Same family, higher rating."}
    assert all(e["at"] for e in events)


def test_audit_records_cannot_be_changed_or_deleted():
    event = AuditEvent.objects.create(actor="someone", action="test", target="nothing")

    event.action = "edited"
    with pytest.raises(ValueError, match="cannot be changed"):
        event.save()
    with pytest.raises(ValueError, match="cannot be deleted"):
        event.delete()
