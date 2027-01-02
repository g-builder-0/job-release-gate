"""Slice 28: a job with an unfixed compliance problem gets no place in the forecast. Expected
values come from the worked examples in docs/slices/slice-28_spec.md. All data is synthetic."""

import dataclasses
from decimal import Decimal

import pytest

from shop import compliance, deviations, verdict, whatif
from shop.coverage import evaluate
from shop.models import BomLine, Component, Job, RoutingStep, SubstitutionRequest
from tests import compliance_data
from tests.coverage_data import AS_OF, capacity, day, job, part, po_line, receipt
from tests.workflow_data import decide, request_substitute, signed_in

pytestmark = pytest.mark.django_db

FAR = day(28, month=5)


@pytest.fixture
def good():
    """In stock, and passes every rule."""
    return part("P-1", stock=100)


@pytest.fixture
def too_low():
    """Rated below the 1 A these synthetic jobs need, so it fails R-03."""
    component = part("P-LOW", stock=100)
    Component.objects.filter(pk=component.pk).update(sccr_a=0)
    return component


@pytest.fixture
def unrated():
    """No known rating, so its job needs a compliance review."""
    component = part("P-UNRATED", stock=100)
    Component.objects.filter(pk=component.pk).update(sccr_basis="unknown", sccr_a=None)
    return component


def wiring(number, priority, component, promised=FAR, hours=16, **more):
    return job(number, priority, promised, [(component, 1)], hours=[("Wiring", hours)], **more)


def forecast():
    return {
        job.job_number: ([d.day for step in job.steps for d in step.days], job.ship_date)
        for job in evaluate(AS_OF)
    }


@pytest.mark.parametrize(("problem", "says"), [("too_low", "blocked"), ("unrated", "needs_review")])
def test_example_1_the_ready_job_gets_the_time(request, good, problem, says):
    capacity("Wiring", 1)
    wiring("J-1", 1, request.getfixturevalue(problem))
    wiring("J-2", 2, good, promised=day(7))
    assert forecast() == {"J-1": ([4, 5], day(6)), "J-2": ([4, 5], day(6))}
    found = {v.job_number: v.verdict for v in verdict.evaluate(AS_OF)}
    assert found == {"J-1": says, "J-2": "ready"}


def test_example_2_once_fixed_it_takes_its_turn(good, too_low):
    capacity("Wiring", 1)
    wiring("J-1", 1, too_low)
    wiring("J-2", 2, good, promised=day(7))
    Component.objects.filter(pk=too_low.pk).update(sccr_a=1)
    assert forecast() == {"J-1": ([4, 5], day(6)), "J-2": ([6, 7], day(8))}
    assert verdict.job_verdict("J-2", AS_OF).verdict == "at_risk"


def test_example_3_its_own_date_still_waits_for_more_urgent_jobs(good, too_low):
    capacity("Wiring", 1)
    wiring("J-1", 1, good)
    wiring("J-2", 2, too_low)
    wiring("J-3", 3, too_low)
    wiring("J-4", 4, good)
    assert forecast() == {
        "J-1": ([4, 5], day(6)), "J-2": ([6, 7], day(8)), "J-3": ([6, 7], day(8)),
        "J-4": ([6, 7], day(8)),
    }


@pytest.mark.parametrize("unreviewed", ["R-01", "R-06"])
def test_an_unreviewed_rule_passes_no_job_so_none_takes_time(good, unreviewed):
    capacity("Wiring", 1)
    wiring("J-1", 1, good)
    wiring("J-2", 2, good)
    rules = [
        dataclasses.replace(rule, status="unreviewed" if rule.id == unreviewed else "reviewed")
        for rule in compliance.load_rules()
    ]
    found = [(v.verdict, v.ship_date) for v in verdict.evaluate(AS_OF, rules=rules)]
    assert found == [("needs_review", day(6)), ("needs_review", day(6))]


def test_a_receipt_waiting_on_verification_takes_no_time(good):
    capacity("Wiring", 1)
    waiting = part("P-WAIT", stock=0)
    receipt("REC-1", po_line("PO-1", waiting, 0, AS_OF), 1, "pending")
    wiring("J-1", 1, waiting)
    wiring("J-2", 2, good)
    assert forecast() == {"J-1": ([], None), "J-2": ([4, 5], day(6))}


def test_a_released_job_keeps_its_time_whatever_its_parts(good, too_low):
    """It is on the floor, and a released job gets no verdict (D-136)."""
    capacity("Wiring", 1)
    wiring("J-1", 2, too_low, status=Job.Status.RELEASED)
    wiring("J-2", 1, good)
    assert forecast() == {"J-2": ([6, 7], day(8))}


def test_late_deliveries_of_an_unfixed_job_do_not_hurt_others(good, too_low):
    capacity("Wiring", 1)
    late = part("P-LATE", stock=0)
    po_line("PO-1", late, 1, AS_OF)
    job("J-1", 1, FAR, [(too_low, 1), (late, 1)], hours=[("Wiring", 16)])
    wiring("J-2", 2, good, promised=day(7))
    _, changes = whatif.compare([("PO-1 line 1", day(5))], AS_OF)
    assert [c.job_number for c in changes] == ["J-1"]


def test_late_delivery_warnings_leave_out_an_unfixed_job(good, too_low):
    """J-2 is promised for Thu 14, so its two days of work must start by Tue 12 and its part
    arrive by Mon 11. The first late arrival is Tue 12. J-1 waits for the same delivery."""
    capacity("Wiring", 1)
    late = part("P-LATE", stock=0)
    po_line("PO-1", late, 2, day(5))
    for number, priority, promised, parts in (
        ("J-1", 1, FAR, [(too_low, 1), (late, 1)]),
        ("J-2", 2, day(14), [(good, 1), (late, 1)]),
    ):
        job(number, priority, promised, parts, hours=[("Wiring", 16)])
    found = {r.job_number: r.first_late_date for r in whatif.risks(AS_OF)}
    assert found["J-2"] == day(12)


@pytest.fixture
def swap():
    """J-1 is blocked by OL-5 on line 3, and J-2 is ready. Each needs one day in Wiring, which has
    one person. A buyer has asked for OL-10 in place of OL-5."""
    cb, mc, low = compliance_data.tennant_parts("OL-5")
    better = compliance_data.part("OL-10", sccr_a=10_000)
    compliance_data.job("J-1", [cb, mc, low], priority=1)
    compliance_data.job("J-2", [cb, mc, better], priority=2, promised=day(5))
    capacity("Wiring", 1)
    RoutingStep.objects.update(work_center="Wiring", hours=Decimal(8))
    assert request_substitute(signed_in("buyer", "buyer"), job="J-1").status_code == 201
    return SubstitutionRequest.objects.get()


def both(substitutions=None, **more):
    found = {v.job_number: v for v in verdict.evaluate(AS_OF, substitutions, **more)}
    return [(found[name].verdict, found[name].ship_date) for name in ("J-1", "J-2")]


def test_a_substitute_that_fixes_the_problem_gives_the_job_its_turn(swap):
    assert both() == [("blocked", day(5)), ("ready", day(5))]
    after = both(deviations.with_request(swap))
    assert after == [("ready_with_deviations", day(5)), ("at_risk", day(6))]


def test_a_part_an_engineer_must_confirm_counts_as_unfixed(swap):
    """The ERP has changed a part that had an approved substitute (D-173)."""
    answer = decide(signed_in("engineer", "engineer"), swap.pk, "approve")
    assert answer.status_code == 200, answer.json()
    other = compliance_data.part("OL-11", sccr_a=10_000)
    BomLine.objects.filter(pk=swap.bom_line_id).update(part=other)
    assert both() == [("needs_review", day(5)), ("ready", day(5))]
    confirmed = both(settled_line=swap.bom_line_id)  # what the engineer is shown beforehand
    assert confirmed == [("ready", day(5)), ("at_risk", day(6))]
