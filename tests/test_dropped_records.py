"""Slice 24 cases 5 to 7, 13 and 14: records that are no longer in the ERP's files
(docs/slices/slice-24_spec.md, D-190 to D-193). All data is synthetic."""

import pytest

from shop import coverage, verdict
from shop.models import (
    ApprovedAlternate,
    AuditEvent,
    BomLine,
    DeliveryUpdate,
    Job,
    PurchaseOrderLine,
    SubstitutionRequest,
)
from tests.coverage_data import AS_OF
from tests.shop_files import NO_JOB_DETAILS, ROWS, changed, import_set, refusal
from tests.workflow_data import AS_OF_QUERY, decide, request_substitute, signed_in

pytestmark = pytest.mark.django_db

J1 = ROWS["jobs"][0]
J2 = {**J1, "job_number": "J-2", "priority": "2"}
J2_DETAILS = {
    name: [{**row, "job": "J-2"} for row in ROWS[name]]
    for name in ("revisions", "bom_lines", "routing_steps", "hours_worked")
}
BOTH = {
    "jobs": [J1, J2],
    **{name: ROWS[name] + J2_DETAILS[name] for name in J2_DETAILS},
}
ONLY_J2 = {"jobs": [J2], **J2_DETAILS}


def numbers(as_of=AS_OF):
    return [v.job_number for v in verdict.evaluate(as_of)]


def substitute_approved():
    """J-1 line 2 calls for P-200; P-100 is its approved alternate in the usual files."""
    response = request_substitute(signed_in("b", "buyer"), "J-1", 2, "P-100", "P-200 is late.")
    assert response.status_code == 201, response.content
    # P-100's stock of 4 covers both lines, and it carries an interrupting rating.
    record = SubstitutionRequest.objects.get()
    record.status = "approved"
    record.save()
    return record


def test_case_5_a_dropped_job_is_not_used_and_keeps_its_history(tmp_path, client,
                                                              django_user_model):
    import_set(tmp_path, stock=[{"part": "P-100", "quantity_on_hand": "1"}], **BOTH)
    record = substitute_approved()
    audit = AuditEvent.objects.count()
    assert numbers() == ["J-1", "J-2"]

    report = import_set(tmp_path, stock=[{"part": "P-100", "quantity_on_hand": "1"}], **ONLY_J2)
    assert report["jobs"].gone == ["J-1"]
    assert len(report["bom_lines"].gone) == 2
    assert numbers() == ["J-2"]
    # The one P-100 on hand went to J-1 before; now J-2 gets it.
    assert coverage.job_coverage("J-2", AS_OF).lines[0].sources[0].kind == "stock"
    client.force_login(django_user_model.objects.create_user("reader"))
    assert client.get(f"/api/jobs/J-1/verdict/{AS_OF_QUERY}").status_code == 404
    assert SubstitutionRequest.objects.get() == record
    assert AuditEvent.objects.count() == audit

    report = import_set(tmp_path, **BOTH)
    assert (report["jobs"].created, report["jobs"].unchanged) == (1, 1)
    back = verdict.job_verdict("J-1", AS_OF)
    assert [d.substitute for d in back.deviations] == ["P-100"]


def test_case_6_a_dropped_purchase_order_line_is_closed(tmp_path):
    import_set(tmp_path, receipts=[])
    assert coverage.job_coverage("J-1", AS_OF).lines[1].status == "covered"
    report = import_set(tmp_path, po_lines=[], receipts=[])
    assert report["po_lines"].gone == ["PO-1 line 1"]
    assert coverage.job_coverage("J-1", AS_OF).lines[1].status == "short"


def test_case_6_a_part_left_out_of_stock_has_none_on_hand(tmp_path):
    import_set(tmp_path)
    report = import_set(tmp_path, stock=[{"part": "P-200", "quantity_on_hand": "5"}])
    assert report["stock"].gone == ["P-100 on hand"]
    first, second = coverage.job_coverage("J-1", AS_OF).lines
    assert (first.status, second.status) == ("short", "covered")


def test_case_6_an_alternate_left_out_is_no_longer_approved(tmp_path):
    import_set(tmp_path)
    import_set(tmp_path, alternates=[])
    assert not ApprovedAlternate.objects.exists()


def test_a_delivery_update_is_kept_with_its_dropped_line(tmp_path):
    import_set(tmp_path)
    line = PurchaseOrderLine.objects.get()
    update = DeliveryUpdate.objects.create(
        message_id="M-1", payload={}, po_line=line, event="new_date", date="2027-01-20",
        sent_at="2027-01-04T09:00:00Z", received_at="2027-01-04T09:00:00Z", result="applied",
    )
    import_set(tmp_path, po_lines=[], receipts=[])
    import_set(tmp_path)
    update.refresh_from_db()
    assert update.po_line == PurchaseOrderLine.objects.get()


def test_case_7_a_row_that_still_names_a_dropped_job_refuses_the_set(tmp_path):
    import_set(tmp_path, **BOTH)
    files = {**ONLY_J2, "bom_lines": BOTH["bom_lines"]}
    problems = refusal(tmp_path, **files)
    assert [p.split(": ")[0] for p in problems] == ["bom_lines.csv row 2", "bom_lines.csv row 3"]
    assert "J-1" in problems[0]
    assert numbers() == ["J-1", "J-2"]


def test_a_dropped_line_leaves_the_job_it_was_on(tmp_path):
    import_set(tmp_path)
    report = import_set(tmp_path, bom_lines=ROWS["bom_lines"][:1])
    assert report["bom_lines"].gone == ["J-1 rev A line 2"]
    assert [line.part for line in coverage.job_coverage("J-1", AS_OF).lines] == ["P-100"]
    assert Job.objects.get().bomline_set.count() == 1
    assert BomLine.all_records.count() == 2


def test_case_13_a_request_on_a_dropped_line_cannot_be_opened_or_decided(tmp_path):
    import_set(tmp_path)
    buyer = signed_in("b", "buyer")
    engineer = signed_in("e", "engineer")
    number = request_substitute(buyer, "J-1", 2, "P-100", "P-200 is late.").json()["id"]
    listed = f"/api/substitutions/{AS_OF_QUERY}"
    assert [s["id"] for s in engineer.get(listed).json()["substitutions"]] == [number]

    import_set(tmp_path, bom_lines=ROWS["bom_lines"][:1])
    assert engineer.get(listed).json()["substitutions"] == []
    gone = (
        f"Substitution request {number} is for J-1 line 2, which is no longer in the ERP's files."
    )
    opened = engineer.get(f"/api/substitutions/{number}/{AS_OF_QUERY}")
    assert (opened.status_code, opened.json()["detail"]) == (404, gone)
    for action in ("approve", "reject"):
        answer = decide(engineer, number, action)
        assert (answer.status_code, answer.json()["detail"]) == (404, gone)
    assert SubstitutionRequest.objects.get().status == "requested"

    import_set(tmp_path)
    assert [s["id"] for s in engineer.get(listed).json()["substitutions"]] == [number]


def test_case_14_a_substitute_that_is_no_longer_in_the_files_is_short(tmp_path):
    """J-1 line 2 uses P-300 in place of P-200; then the ERP drops P-300."""
    third = {**ROWS["components"][1], "part_number": "P-300", "lead_time_days": "33"}
    import_set(tmp_path, components=[*ROWS["components"], third],
               stock=[*ROWS["stock"], {"part": "P-300", "quantity_on_hand": "2"}])
    buyer = signed_in("b", "buyer")
    assert request_substitute(buyer, "J-1", 2, "P-300", "P-200 is late.").status_code == 201
    SubstitutionRequest.objects.update(status="approved")
    assert coverage.shortages(AS_OF) == []

    assert import_set(tmp_path)["components"].gone == ["P-300"]
    (short,) = coverage.shortages(AS_OF)
    assert (short.part, short.lead_time_days) == ("P-300", 33)
    again = request_substitute(buyer, "J-1", 1, "P-300", "Try it on line 1.")
    assert again.json()["substitute"] == ["No part P-300."]


def test_a_set_of_other_jobs_needs_no_details_for_the_dropped_one(tmp_path):
    import_set(tmp_path)
    report = import_set(tmp_path, jobs=changed("jobs", job_number="J-9"), **NO_JOB_DETAILS)
    assert (report["jobs"].created, report["jobs"].gone) == (1, ["J-1"])
