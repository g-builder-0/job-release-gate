"""Slice 4 release verdict, Example X. Expected values come from docs/slices/slice-4_spec.md and
the Slice 3 examples it builds on. All data is synthetic."""

from decimal import Decimal

import pytest

from accounts.models import User
from shop import verdict
from shop.models import BomLine, PurchaseOrderLine, SubstitutionRequest
from tests.compliance_data import job, part, tennant_parts
from tests.coverage_data import AS_OF, day, receipt

pytestmark = pytest.mark.django_db


def test_example_x_ready():
    job("J-81", lines=tennant_parts("OL-10"))

    v = verdict.job_verdict("J-81", AS_OF)

    assert v.verdict == "ready"
    assert (v.supply_status, v.compliance_status) == ("on_time", "pass")
    assert v.ship_date == day(5)
    assert v.computed_sccr_a == 10_000
    assert v.deviations == []
    assert v.reasons


def test_example_x_at_risk():
    job("J-81", lines=tennant_parts("OL-10"), promised=day(4))

    v = verdict.job_verdict("J-81", AS_OF)

    assert v.verdict == "at_risk"
    assert v.ship_date == day(5)
    assert any("2027-01-05" in reason for reason in v.reasons)


def test_example_x_needs_review():
    _, mc, ol = tennant_parts("OL-10")
    cb = part("CB-27", basis="unknown", interrupting_a=25_000, combination_rated=True)
    job("J-81", lines=[cb, mc, ol])

    v = verdict.job_verdict("J-81", AS_OF)

    assert v.verdict == "needs_review"
    assert any(reason.startswith("R-08:") for reason in v.reasons)


def test_example_x_blocked():
    job("J-80", lines=tennant_parts("OL-5"))

    v = verdict.job_verdict("J-80", AS_OF)

    assert v.verdict == "blocked"
    assert v.computed_sccr_a == 5_000
    assert any(reason.startswith("R-03:") for reason in v.reasons)


def test_short_supply_blocks_even_when_compliance_passes():
    cb, mc, _ = tennant_parts()
    ol = part("OL-12", sccr_a=10_000, stock=None)
    job("J-81", lines=[cb, mc, ol])

    v = verdict.job_verdict("J-81", AS_OF)

    assert (v.verdict, v.supply_status, v.compliance_status) == ("blocked", "short", "pass")
    assert "Short 1 of OL-12." in v.reasons


def test_every_job_gets_a_verdict_with_reasons():
    job("J-80", lines=tennant_parts("OL-5"))
    job("J-81", lines=[], priority=2)

    verdicts = verdict.evaluate(AS_OF)

    assert [v.job_number for v in verdicts] == ["J-80", "J-81"]
    assert all(v.reasons for v in verdicts)


def test_unknown_job_raises():
    with pytest.raises(verdict.UnknownJob):
        verdict.job_verdict("J-404", AS_OF)


def test_supply_needs_review_alone_gives_needs_review():
    # Slice 3 Example P on a control line: compliance passes, supply needs review.
    relay = part("CR-3", sccr_a=1_000, stock=None)
    line = PurchaseOrderLine.objects.create(
        po_number="PO-1", line_number=1, part=relay, quantity_open=0,
        requested_date=AS_OF, promised_date=AS_OF,
    )
    receipt("RC-1", line, 1, "pending")
    job("J-81", lines=[*tennant_parts("OL-10"), (relay, "control")])

    v = verdict.job_verdict("J-81", AS_OF)

    assert (v.verdict, v.supply_status, v.compliance_status) == (
        "needs_review", "needs_review", "pass"
    )


def test_deviation_at_another_revision_is_not_in_force():
    record = job("J-81", lines=tennant_parts("OL-10"), revision="B")
    old_line = BomLine.objects.create(
        job=record, revision="A", line_number=3, part=part("OL-5", sccr_a=5_000),
        quantity_required=Decimal(1), circuit_role="power",
    )
    engineer = User.objects.create_user("engineer-1")
    SubstitutionRequest.objects.create(
        bom_line=old_line, original_part=old_line.part,
        substitute=part("OL-13", sccr_a=10_000), reason="Synthetic.",
        status="approved", requested_by=engineer, decided_by=engineer,
        decision_reason="Synthetic.",
    )

    v = verdict.job_verdict("J-81", AS_OF)

    assert (v.verdict, v.deviations) == ("ready", [])
