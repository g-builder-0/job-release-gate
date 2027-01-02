"""Slice 25: an approval covers one exact swap. The worked example and cases are in
docs/slices/slice-25_spec.md; its ratings are those of the synthetic seed data."""

import pytest

from shop.models import AuditEvent, Job, SubstitutionRequest
from tests.shop_files import ROWS, import_set
from tests.workflow_data import (
    AS_OF_QUERY,
    decide,
    post,
    request_substitute,
    signed_in,
    verdict,
)

pytestmark = pytest.mark.django_db

WARNING = "CB-10 interrupts 10,000 A, below the 25,000 A of CB-16."
NOT_ALTERNATE = "CB-10 is not an approved alternate for CB-16 in family CP."
REVIEW = (
    "Line 1: the ERP now lists CB-10, but substitution {} approved CB-25 in place of CB-16. "
    "An engineer must confirm the ERP's part or approve a new substitute."
)
REASON = "The drawing now calls for CB-10."


def _component(number, interrupting):
    return {**ROWS["components"][0], "part_number": number, "catalog_number": f"SYN-{number}",
            "interrupting_rating_a": interrupting}


def _alternate(part, substitute):
    return {**ROWS["alternates"][0], "part": part, "substitute": substitute}


class Shop:
    """The ERP of the worked example: job J-90, with one protective device on line 1."""

    def __init__(self, folder):
        self.folder = folder
        self.alternates = [_alternate("CB-16", "CB-25")]
        self.job = {}
        self.line = {}

    def sends(self, part):
        import_set(
            self.folder,
            components=[_component("CB-16", "25000"), _component("CB-25", "25000"),
                        _component("CB-10", "10000"), _component("CB-30", "30000"),
                        _component("CB-26", "25000"), _component("TB-1", "none")],
            jobs=[{**ROWS["jobs"][0], "job_number": "J-90", **self.job}],
            revisions=[{**ROWS["revisions"][0], "job": "J-90"}],
            bom_lines=[{**ROWS["bom_lines"][0], "job": "J-90", "part": part, **self.line}],
            routing_steps=[{**ROWS["routing_steps"][0], "job": "J-90"}],
            hours_worked=[],
            stock=[{"part": p, "quantity_on_hand": "5"}
                   for p in ("CB-16", "CB-25", "CB-26", "CB-10", "CB-30", "TB-1")],
            po_lines=[], receipts=[], alternates=self.alternates,
        )


@pytest.fixture
def shop(tmp_path):
    return Shop(tmp_path)


@pytest.fixture
def buyer():
    return signed_in("buyer-1", "buyer")


@pytest.fixture
def engineer():
    return signed_in("engineer-1", "engineer")


def propose(buyer, substitute="CB-25"):
    answer = request_substitute(buyer, "J-90", 1, substitute, "The part is short.")
    assert answer.status_code == 201, answer.content
    return answer.json()["id"]


@pytest.fixture
def approved(shop, buyer, engineer):
    """CB-25 approved in place of CB-16: step 1 of the worked example."""
    shop.sends("CB-16")
    number = propose(buyer)
    assert decide(engineer, number, "approve").status_code == 200
    return number


def confirm(client, number, part="CB-10", reason=REASON):
    return post(client, f"/api/substitutions/{number}/confirm-erp-part/{AS_OF_QUERY}",
                {"erp_part": part, "reason": reason})


def opened(client, number):
    return client.get(f"/api/substitutions/{number}/{AS_OF_QUERY}")


def part_used(client):
    job = client.get(f"/api/jobs/J-90/coverage/{AS_OF_QUERY}").json()["job"]
    return job["lines"][0]["part"]


def test_case_1_the_worked_example(shop, approved, engineer):
    assert part_used(engineer) == "CB-25"
    assert verdict(engineer, "J-90")["verdict"] == "ready_with_deviations"

    shop.sends("CB-10")
    assert part_used(engineer) == "CB-10"
    found = verdict(engineer, "J-90")
    assert found["verdict"] == "needs_review"
    assert found["reasons"] == [REVIEW.format(approved)]
    assert (found["deviations"], found["computed_sccr_a"]) == ([], 10000)
    shown = opened(engineer, approved).json()
    assert (shown["status"], shown["out_of_date"]) == ("approved", True)
    assert (shown["original_part"], shown["substitute"], shown["erp_part"]) == (
        "CB-16", "CB-25", "CB-10")
    assert WARNING in shown["confirmation_warnings"]
    assert shown["before"]["verdict"] == "needs_review"
    assert shown["after"]["verdict"] == "ready"

    answer = confirm(engineer, approved)
    assert answer.status_code == 200, answer.content
    body = answer.json()
    assert (body["status"], body["out_of_date"]) == ("retired", False)
    assert (body["retired_by"], body["retirement_reason"], body["confirmed_part"]) == (
        "engineer-1", REASON, "CB-10")
    assert body["retired_at"]
    assert body["decided_by"] == "engineer-1"  # who approved it is kept
    assert part_used(engineer) == "CB-10"
    found = verdict(engineer, "J-90")
    assert (found["verdict"], found["deviations"]) == ("ready", [])
    event = AuditEvent.objects.last()
    assert (event.actor, event.action, event.target) == (
        "engineer-1", "erp_part_confirmed", f"substitution {approved}")
    assert event.details == {
        "job": "J-90", "line": 1, "original": "CB-16", "substitute": "CB-25",
        "confirmed_part": "CB-10", "reason": REASON,
        "warnings": [NOT_ALTERNATE, WARNING],
    }


def test_case_1_every_list_of_verdicts_agrees(shop, approved, engineer):
    shop.sends("CB-10")
    board = engineer.get(f"/api/verdicts/{AS_OF_QUERY}").json()["jobs"]
    assert [job["verdict"] for job in board] == ["needs_review"]
    (listed,) = engineer.get("/api/substitutions/").json()["substitutions"]
    assert (listed["out_of_date"], listed["erp_part"]) == (True, "CB-10")


def test_case_2_a_blocked_job_stays_blocked_and_says_both(shop, approved, engineer):
    shop.job = {"required_sccr_a": "20000"}
    shop.sends("CB-10")
    found = verdict(engineer, "J-90")
    assert found["verdict"] == "blocked"
    assert any(reason.startswith("R-03:") for reason in found["reasons"])
    assert REVIEW.format(approved) in found["reasons"]


def test_case_3_a_released_job_is_not_flagged(shop, approved, engineer):
    shop.job = {"status": "released"}
    shop.line = {"quantity_required": "7", "quantity_issued": "0"}
    shop.sends("CB-10")
    (short,) = engineer.get(f"/api/shortages/{AS_OF_QUERY}").json()["shortages"]
    assert (short["part"], short["total_short"]) == ("CB-10", "2.000")
    (listed,) = engineer.get("/api/substitutions/").json()["substitutions"]
    assert listed["out_of_date"] is False


@pytest.mark.parametrize("reason", ["", "   "])
def test_case_4_a_reason_is_required(shop, approved, engineer, reason):
    shop.sends("CB-10")
    events = AuditEvent.objects.count()
    answer = confirm(engineer, approved, reason=reason)
    assert (answer.status_code, answer.json()) == (
        400, {"reason": ["Say why the ERP's part is the right one."]})
    assert SubstitutionRequest.objects.get().status == "approved"
    assert AuditEvent.objects.count() == events


def test_case_4_only_an_engineer_can_confirm(shop, approved, buyer):
    shop.sends("CB-10")
    assert confirm(buyer, approved).status_code == 403
    assert SubstitutionRequest.objects.get().status == "approved"


def test_case_5_a_retired_approval_never_applies_again(shop, approved, engineer):
    shop.sends("CB-10")
    confirm(engineer, approved)
    shop.sends("CB-16")
    assert part_used(engineer) == "CB-16"
    assert verdict(engineer, "J-90")["verdict"] == "ready"
    shown = opened(engineer, approved).json()
    assert shown["after"] == shown["before"]  # nothing more it could do


def test_an_approval_at_an_older_revision_is_not_flagged(shop, approved, engineer):
    """An approval belongs to one revision's line (Slice 4), so a new revision starts afresh."""
    shop.sends("CB-10")
    Job.objects.update(revision="B", drawing_revision="B")
    shown = opened(engineer, approved).json()
    assert (shown["status"], shown["out_of_date"]) == ("approved", False)
    assert not any("the ERP now lists" in r for r in verdict(engineer, "J-90")["reasons"])


def test_case_5_an_approval_not_retired_applies_again(shop, approved, engineer):
    shop.sends("CB-10")
    shop.sends("CB-16")
    assert part_used(engineer) == "CB-25"
    assert verdict(engineer, "J-90")["verdict"] == "ready_with_deviations"


@pytest.mark.parametrize("alternates, part, expected", [
    ([], "CB-10", [NOT_ALTERNATE, WARNING]),
    (["CB-10"], "CB-10", [WARNING]),
    (["CB-30"], "CB-30", []),
    ([], "CB-30", ["CB-30 is not an approved alternate for CB-16 in family CP."]),
    (["CB-26"], "CB-26", []),  # the same rating is not below it
    (["TB-1"], "TB-1", ["TB-1 has no interrupting rating; CB-16 interrupts 25,000 A."]),
])
def test_case_6_the_comparison_with_the_original(
    shop, approved, engineer, alternates, part, expected
):
    shop.alternates += [_alternate("CB-16", other) for other in alternates]
    shop.sends(part)
    assert opened(engineer, approved).json()["confirmation_warnings"] == expected
    assert confirm(engineer, approved, part).status_code == 200  # a warning does not block


def test_case_6_no_comparison_on_a_control_circuit_line(shop, approved, engineer):
    shop.line = {"circuit_role": "control"}
    shop.sends("CB-10")
    shown = opened(engineer, approved).json()
    assert (shown["out_of_date"], shown["confirmation_warnings"]) == (True, [])


def test_case_6_no_comparison_when_the_original_has_no_interrupting_rating(
    shop, buyer, engineer
):
    shop.line = {"circuit_role": "control"}
    shop.sends("TB-1")
    number = propose(buyer)
    assert decide(engineer, number, "approve").status_code == 200
    shop.line = {}
    shop.sends("CB-10")
    shown = opened(engineer, number).json()
    assert (shown["out_of_date"], shown["confirmation_warnings"]) == (True, [])


def test_case_7_a_waiting_request_goes_out_of_date(shop, buyer, engineer):
    shop.sends("CB-16")
    number = propose(buyer)
    shop.sends("CB-10")
    shown = opened(engineer, number).json()
    why = (
        "The ERP now lists CB-10 on line 1, not CB-16, so this request is out of date. "
        "Reject it. If CB-10 needs a substitute, someone can propose one."
    )
    assert (shown["out_of_date"], shown["approval_refused_because"]) == (True, [why])
    assert shown["confirmation_warnings"] == []
    assert shown["before"] == shown["after"]
    assert verdict(engineer, "J-90")["verdict"] == "ready"  # nothing was approved

    answer = decide(engineer, number, "approve")
    assert (answer.status_code, answer.json()["detail"]) == (409, why)
    assert confirm(engineer, number).status_code == 409
    other = propose(buyer, "CB-30")
    assert other != number
    assert decide(engineer, number, "reject").status_code == 200


def test_case_7_a_waiting_request_counts_again_if_the_part_comes_back(shop, buyer, engineer):
    shop.sends("CB-16")
    number = propose(buyer)
    shop.sends("CB-10")
    shop.sends("CB-16")
    assert opened(engineer, number).json()["out_of_date"] is False
    assert decide(engineer, number, "approve").status_code == 200


def test_case_7_a_waiting_request_the_erp_already_carried_out(shop, buyer, engineer):
    shop.sends("CB-16")
    number = propose(buyer)
    shop.sends("CB-25")
    shown = opened(engineer, number).json()
    assert shown["out_of_date"] is True
    assert decide(engineer, number, "approve").status_code == 409


def test_case_7_an_out_of_date_request_does_not_settle_the_line(
    shop, approved, buyer, engineer
):
    shop.sends("CB-10")
    number = propose(buyer, "CB-30")
    shop.sends("CB-26")
    shown = opened(engineer, number).json()
    assert shown["out_of_date"] is True
    assert shown["before"]["verdict"] == shown["after"]["verdict"] == "needs_review"


def test_case_8_the_erp_lists_the_approved_substitute(shop, approved, buyer, engineer):
    shop.sends("CB-25")
    found = verdict(engineer, "J-90")
    assert (found["verdict"], found["deviations"]) == ("ready", [])
    shown = opened(engineer, approved).json()
    assert (shown["status"], shown["out_of_date"]) == ("approved", False)
    shop.alternates.append(_alternate("CB-25", "CB-30"))
    shop.sends("CB-25")
    number = propose(buyer, "CB-30")
    assert decide(engineer, number, "approve").status_code == 200
    assert part_used(engineer) == "CB-30"
    # The ERP carries that one out too; the first approval must not come back to life.
    shop.sends("CB-30")
    assert verdict(engineer, "J-90")["verdict"] == "ready"


def test_case_9_a_new_substitute_settles_the_line(shop, approved, buyer, engineer):
    shop.alternates.append(_alternate("CB-10", "CB-30"))
    shop.sends("CB-10")
    number = propose(buyer, "CB-30")
    shown = opened(engineer, number).json()
    assert shown["before"]["verdict"] == "needs_review"
    assert shown["after"]["verdict"] == "ready_with_deviations"
    assert verdict(engineer, "J-90")["verdict"] == "needs_review"  # until it is approved

    assert decide(engineer, number, "approve").status_code == 200
    found = verdict(engineer, "J-90")
    assert found["verdict"] == "ready_with_deviations"
    assert [(d["original_part"], d["substitute"]) for d in found["deviations"]] == [
        ("CB-10", "CB-30")]
    old = opened(engineer, approved).json()
    assert (old["status"], old["retired_by"], old["confirmed_part"]) == (
        "retired", "engineer-1", None)
    assert old["retirement_reason"] == f"Replaced by substitution {number}."
    events = [(e.action, e.target) for e in AuditEvent.objects.all()][-2:]
    assert events == [
        ("substitution_retired", f"substitution {approved}"),
        ("substitution_approved", f"substitution {number}"),
    ]


def test_case_9_rejecting_the_new_substitute_leaves_the_review(shop, approved, buyer, engineer):
    shop.sends("CB-10")
    number = propose(buyer, "CB-30")
    decide(engineer, number, "reject")
    assert verdict(engineer, "J-90")["verdict"] == "needs_review"
    assert SubstitutionRequest.objects.get(pk=approved).status == "approved"


def test_case_10_the_part_changed_since_it_was_shown(shop, approved, engineer):
    shop.sends("CB-10")
    shop.sends("CB-30")
    answer = confirm(engineer, approved, "CB-10")
    assert (answer.status_code, answer.json()["detail"]) == (
        409, "The ERP now lists CB-30 on line 1, not CB-10. Check CB-30 before you confirm it.")
    assert SubstitutionRequest.objects.get().status == "approved"


def test_case_10_an_approval_that_still_applies_cannot_be_set_aside(approved, engineer):
    answer = confirm(engineer, approved, "CB-16")
    assert (answer.status_code, answer.json()["detail"]) == (
        409, f"Substitution {approved} is not out of date, so there is nothing to confirm.")
    assert SubstitutionRequest.objects.get().status == "approved"


def test_case_10_it_cannot_be_confirmed_twice(shop, approved, engineer):
    shop.sends("CB-10")
    confirm(engineer, approved)
    assert confirm(engineer, approved).status_code == 409
    assert AuditEvent.objects.filter(action="erp_part_confirmed").count() == 1


def test_case_11_a_request_on_a_released_job(shop, buyer, engineer):
    shop.sends("CB-16")
    number = propose(buyer)
    shop.job = {"status": "released"}
    shop.sends("CB-16")
    events = AuditEvent.objects.count()
    why = "J-90 is already on the floor, so there's nothing to check before release."
    for answer in (opened(engineer, number), decide(engineer, number, "approve"),
                   decide(engineer, number, "reject")):
        assert (answer.status_code, answer.json()) == (
            404, {"detail": why, "job_status": "released"})
    assert SubstitutionRequest.objects.get().status == "requested"
    assert AuditEvent.objects.count() == events
    assert engineer.get("/api/substitutions/").json()["substitutions"] == []


def test_case_11_a_decided_request_stays_in_the_list(shop, approved, engineer):
    shop.job = {"status": "released"}
    shop.sends("CB-10")
    (listed,) = engineer.get("/api/substitutions/").json()["substitutions"]
    assert listed["id"] == approved
    assert confirm(engineer, approved).status_code == 404
