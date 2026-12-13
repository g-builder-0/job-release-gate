"""Slice 9 cases 1 to 3: which part has the problem, and whether approval would be refused.
Expected values come from docs/slices/slice-9_spec.md. All data is synthetic."""

import datetime
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command

from shop import compliance
from shop.models import BomLine
from tests.compliance_data import family, job, part, tennant_parts
from tests.workflow_data import AS_OF_QUERY, decide, request_substitute, signed_in

pytestmark = pytest.mark.django_db

SEED = Path(__file__).parent.parent / "seed_data" / "synthetic_shop"
AS_OF = datetime.date(2027, 1, 4)
# Each kind and the rule result it must go with.
RULE_FOR = {
    "rating_too_low": ("R-03", "fail"),
    "rating_missing": ("R-02", "needs_review"),
    "engineer_check": ("R-08", "needs_review"),
    "not_listed": ("R-04", "fail"),
    "substitute_refused": ("R-09", "fail"),
}


@pytest.fixture
def seeded():
    call_command("seed_shop", str(SEED), stdout=StringIO())


def problems(result):
    return {(p.part, p.kind) for p in result.part_problems}


def test_low_rating_is_on_its_line_with_its_value(client):
    job(lines=tennant_parts("OL-5"))
    body = signed_in("reader").get(f"/api/jobs/J-80/compliance/{AS_OF_QUERY}").json()["job"]
    assert body["part_problems"] == [
        {"line_number": 3, "part": "OL-5", "kind": "rating_too_low", "rating_a": 5000}
    ]


def test_every_part_below_the_requirement_is_named():
    low, lower = part("P-1", sccr_a=5_000), part("P-2", sccr_a=5_001)
    job(lines=[low, lower])
    result = compliance.job_compliance("J-80", AS_OF)
    assert problems(result) == {("P-1", "rating_too_low"), ("P-2", "rating_too_low")}


def test_control_circuit_parts_have_no_problems():
    bad = part("P-1", basis="unknown", ul_status="none", combination_rated=True)
    job(lines=[*tennant_parts("OL-10"), (bad, "control")])
    assert problems(compliance.job_compliance("J-80", AS_OF)) == set()


@pytest.mark.parametrize(("number", "expected"), [
    ("J-101", set()),
    ("J-104", {("OL-5", "rating_too_low")}),
    ("J-106", {("DB-NL", "not_listed")}),
    ("J-109", {("DS-U", "rating_missing")}),
    ("J-110", {("OL-D", "rating_too_low"), ("OL-D", "rating_defaulted")}),
    ("J-111", {("FU-CL", "engineer_check")}),
    ("J-201", {("TB-D", "rating_defaulted")}),
])
def test_seed_jobs(seeded, number, expected):
    assert problems(compliance.job_compliance(number, AS_OF)) == expected


def test_part_problems_agree_with_the_rules(seeded):
    """Both directions, for every seed job: the labels must not drift from the rules."""
    for result in compliance.evaluate(AS_OF):
        status = {r.rule_id: r.status for r in result.results}
        kinds = {p.kind for p in result.part_problems}
        for kind, (rule_id, bad) in RULE_FOR.items():
            assert (kind in kinds) == (status[rule_id] == bad), (result.job_number, kind)


def test_request_names_the_refusal_before_anyone_decides(seeded):
    body = request_substitute(signed_in("b", "buyer"), "J-108", 1, "CB-10").json()
    expected = ["R-09: CB-10 interrupts 10000 A, below the 25000 A of CB-8."]
    assert body["approval_refused_because"] == expected

    engineer = signed_in("e", "engineer")
    refused = decide(engineer, body["id"], "approve")
    assert refused.status_code == 409
    assert refused.json()["reasons"] == expected

    assert decide(engineer, body["id"], "reject").json()["approval_refused_because"] == []


def test_substitute_that_fails_r09_is_labeled(seeded):
    from shop.deviations import with_request
    from shop.models import SubstitutionRequest

    body = request_substitute(signed_in("b", "buyer"), "J-108", 1, "CB-10").json()
    overlay = with_request(SubstitutionRequest.objects.get(pk=body["id"]))
    result = compliance.job_compliance("J-108", AS_OF, substitutions=overlay)
    assert problems(result) == {("CB-10", "substitute_refused")}


def test_acceptable_or_undecidable_substitutes_are_not_refused():
    """Only a failed rule refuses approval (D-054): needs review and a shortage do not."""
    job(lines=tennant_parts("OL-5"), fam=family())
    part("OL-10", sccr_a=10_000, stock=None)  # none in stock: the job stays blocked by supply
    body = request_substitute(signed_in("b", "buyer")).json()
    assert body["after"]["verdict"] == "blocked"
    assert body["approval_refused_because"] == []
    assert BomLine.objects.get(line_number=3).part.part_number == "OL-5"
