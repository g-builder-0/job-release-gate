"""The shop's seed data gives each situation the verdict in docs/slices/slice-1_plan.md (D-079 to
D-083). All data is synthetic."""

import csv
import datetime
import shutil
from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError

from accounts.models import User
from shop import compliance, coverage, verdict, whatif, workflow
from shop.models import AssemblyFamily, Component, Job, PurchaseOrderLine
from tests.shop_files import write_csv

pytestmark = pytest.mark.django_db

SEED = Path(__file__).parent.parent / "seed_data"
AS_OF = datetime.date(2027, 1, 4)

# Job: (verdict, text its reasons must contain). The job number is 100 plus the situation number.
SITUATIONS = {
    "J-101": ("ready", "every rule passes"),
    "J-102": ("ready", "every rule passes"),
    "J-103": ("ready", "every rule passes"),
    "J-104": ("blocked", "R-03: OL-5 is rated 5000 A, below the required 10000 A."),
    "J-105": ("blocked", "R-07: The drawing is at revision B but the job is at revision C."),
    "J-106": ("blocked", "R-04: DB-NL has UL status 'none'."),
    "J-107": ("blocked", "R-05: The required voltage of 1200 V is above family CP's maximum"),
    "J-108": ("blocked", "Short 1 of CB-8."),
    "J-109": ("needs_review", "R-02: DS-U has no known rating."),
    "J-110": ("blocked", "R-03: OL-D is rated 5000 A, below the required 10000 A."),
    "J-111": ("needs_review", "R-08: FU-CL is current-limiting"),
    "J-112": ("needs_review", "receipt REC-112, which is still waiting on verification."),
    "J-113": ("at_risk", "after the promised"),
    "J-114": ("blocked", "Short 2 of CR-14."),
    "J-115": ("needs_review", "was promised for 2026-12-18, which has passed."),
    "J-116": ("blocked", "Short 1 of CB-16."),
    "J-118": ("blocked", "R-07: No routing at revision A."),
    "J-120": ("needs_review", "R-05: Family SBX is a UL 891 switchboard with no maximum"),
    "J-121": ("needs_review", "PO-121 line 1, which has no date confirmed by the supplier"),
}


@pytest.fixture
def seeded():
    call_command("seed_shop", str(SEED / "synthetic_shop"), stdout=StringIO())


def verdicts():
    return {v.job_number: v for v in verdict.evaluate(AS_OF)}


def user(name, role):
    person = User.objects.create_user(name)
    person.groups.add(Group.objects.get(name=role))
    return person


def test_each_situation_has_its_verdict_and_reason(seeded):
    found = verdicts()
    assert {job: found[job].verdict for job in SITUATIONS} == {
        job: expected for job, (expected, _) in SITUATIONS.items()
    }
    for job, (_, text) in SITUATIONS.items():
        assert text in " ".join(found[job].reasons), job


def test_every_blocked_situation_has_one_cause(seeded):
    """Each compliance situation fails only its own rule, so the demo shows one problem at once."""
    failing = {
        result.job_number: [r.rule_id for r in result.results if r.status == "fail"]
        for result in compliance.evaluate(AS_OF)
    }
    assert {job: rules for job, rules in failing.items() if rules} == {
        "J-104": ["R-03"], "J-105": ["R-07"], "J-106": ["R-04"], "J-107": ["R-05"],
        "J-110": ["R-03"], "J-118": ["R-07"],
    }


def test_ordinary_jobs_are_ready(seeded):
    ordinary = {job: v for job, v in verdicts().items() if job not in SITUATIONS}
    assert len(ordinary) == 25
    assert {v.verdict for v in ordinary.values()} == {"ready"}


def test_jobs_that_are_not_open_get_no_verdict(seeded):
    """Slice 14 Example E (D-141)."""
    statuses = dict(Job.objects.exclude(status="open").values_list("job_number", "status"))
    assert statuses == {
        "J-122": "released", "J-123": "complete", "J-124": "cancelled", "J-125": "released",
    }
    assert len(verdicts()) == 44
    assert not set(statuses) & set(verdicts())


def test_complete_and_cancelled_jobs_would_take_parts_if_counted(seeded):
    """J-123 and J-124 matter: counted as open, they would leave open jobs short."""
    Job.objects.filter(job_number__in=["J-123", "J-124"]).update(status="open")
    assert any(job.status == coverage.Status.SHORT and job.job_number.startswith("J-2")
               for job in coverage.evaluate(AS_OF))


def test_default_rating_that_meets_the_requirement_is_flagged_but_ready(seeded):
    result = compliance.job_compliance("J-201", AS_OF)
    assert result.status == "pass"
    r02 = next(r for r in result.results if r.rule_id == "R-02")
    assert r02.reasons == ["TB-D uses a defaulted rating of 10000 A, not a marked one."]


def test_situation_8_approval_is_refused_for_a_lower_interrupting_rating(seeded):
    request = workflow.request_substitution(
        user("buyer-x", "buyer"), "J-108", 1, "CB-10", "CB-8 is short."
    )
    with pytest.raises(workflow.Conflict) as refused:
        workflow.decide(user("eng-x", "engineer"), request.pk, True, "Checked.", AS_OF)
    assert refused.value.reasons == [
        "R-09: CB-10 interrupts 10000 A, below the 25000 A of CB-8."
    ]


def test_situation_16_is_ready_with_deviations_once_the_alternate_is_approved(seeded):
    request = workflow.request_substitution(
        user("buyer-x", "buyer"), "J-116", 1, "CB-25", "CB-16 is short."
    )
    workflow.decide(user("eng-x", "engineer"), request.pk, True, "Checked.", AS_OF)
    assert verdicts()["J-116"].verdict == "ready_with_deviations"


def test_standard_values_are_the_ones_graham_supplied(seeded):
    envelopes = AssemblyFamily.objects.values_list(
        "code", "envelope_max_voltage_v", "envelope_max_sccr_a"
    )
    # UL 508A 1.1; UL 891 1.1.1 and 1.1.4.
    assert set(envelopes) == {("CP", 1000, None), ("SB", 1000, 200_000), ("SBX", None, None)}
    # UL 508A Table SB4.1: overload relay and terminal block.
    defaults = Component.objects.filter(sccr_basis="defaulted").values_list("part_number", "sccr_a")
    assert set(defaults) == {("OL-D", 5000), ("TB-D", 10_000)}


def test_other_ratings_come_from_the_worked_example(seeded):
    rated = Component.objects.exclude(sccr_basis="defaulted")
    values = set(rated.values_list("sccr_a", flat=True)) | set(
        rated.values_list("interrupting_rating_a", flat=True)
    )
    assert values - {None} == {5000, 10_000, 25_000}


def test_loading_twice_changes_nothing(seeded):
    out = StringIO()
    call_command("seed_shop", str(SEED / "synthetic_shop"), stdout=out)
    for line in out.getvalue().splitlines():
        assert ": 0 new, 0 changed, " in line and "no longer" not in line
    assert Job.objects.count() == 48


def test_situations_17_and_19_are_refused_by_the_import(seeded, tmp_path):
    """Each file of bad rows, added to the end of the shop's own file."""
    folder = shutil.copytree(SEED / "synthetic_shop", tmp_path / "shop")
    for bad in (SEED / "synthetic_bad_rows").glob("*.csv"):
        with open(folder / bad.name, newline="", encoding="utf-8") as f:
            shop_rows = list(csv.DictReader(f))
        with open(bad, newline="", encoding="utf-8") as f:
            write_csv(folder / bad.name, shop_rows + list(csv.DictReader(f)))
    before = verdicts()
    out = StringIO()
    with pytest.raises(CommandError, match="Nothing was imported"):
        call_command("seed_shop", str(folder), stdout=out)
    assert verdicts() == before
    assert "part_number=XX-999 does not exist" in out.getvalue()
    assert "No purchase-order line PO-999 line 1." in out.getvalue()


def test_a_late_busbar_delivery_puts_one_switchboard_at_risk(seeded):
    """Slice 10 case 7: PO-303 a week late."""
    _, changes = whatif.compare([("PO-303 line 1", datetime.date(2027, 1, 22))], AS_OF)
    found = {c.job_number: (c.after_ship_date, c.before_verdict, c.after_verdict) for c in changes}
    assert found["J-218"] == (datetime.date(2027, 1, 29), "ready", "at_risk")
    assert [job for job, (_, old, new) in found.items() if old != new] == ["J-218"]


def test_tipping_points_match_trying_every_day(seeded):
    """Slice 10 case 9."""

    records = coverage.Records(AS_OF)

    def late(moves=None):
        jobs = coverage.evaluate(AS_OF, deliveries=moves, records=records)
        return {j.job_number for j in jobs if j.status == coverage.Status.AT_RISK}

    found = {(r.reference, r.job_number): r.first_late_date for r in whatif.risks(AS_OF)}
    assert [(j, d.isoformat()) for (po, j), d in found.items() if po == "PO-303 line 1"] == [
        ("J-218", "2027-01-22"), ("J-224", "2027-01-29"), ("J-120", "2027-02-05"),
    ]
    tried = {}
    limits = {}
    for line in PurchaseOrderLine.objects.filter(quantity_open__gt=0):
        if line.promised_date is None:
            continue  # unconfirmed: nothing to be late against (D-133)
        start = max(line.promised_date, AS_OF)
        reference = coverage.reference(line)
        limits[reference] = start + datetime.timedelta(days=30)
        already = late({line.pk: start})
        for days in range(1, 31):
            date = start + datetime.timedelta(days=days)
            for job in late({line.pk: date}) - already:
                tried.setdefault((reference, job), date)
    assert len(tried) > 10
    assert {key: d for key, d in found.items() if d <= limits[key[0]]} == tried


def test_j_125_is_short_on_the_floor(seeded):
    """D-157: J-125 is released, needs 4 CR-14 and has been issued 1, so it is short 4 - 1 = 3.
    J-114 is short 2, so CR-14 is short 3 + 2 = 5, and it comes first."""
    first, *others = coverage.shortages(AS_OF)
    assert (first.part, first.total_short, first.counted) == ("CR-14", 5, [])
    assert first.jobs == [("J-125", 3, "released"), ("J-114", 2, "open")]
    assert "J-125" not in {job.job_number for s in others for job in s.jobs}


def test_example_a_cr_14_estimate(seeded):
    """Slice 16, Example A: an estimate for the buyer, never a date for J-114 (D-146)."""
    cr14 = next(s for s in coverage.shortages(AS_OF) if s.part == "CR-14")
    assert cr14.estimated_arrival == datetime.date(2027, 3, 5)
    j114 = coverage.job_coverage("J-114", AS_OF)
    assert (j114.status, j114.start_date, j114.ship_date) == ("short", None, None)
