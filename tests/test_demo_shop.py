"""Slice 5 case 5: the demo data gives each job the verdict in the spec. All data is synthetic."""

import datetime

import pytest

from shop import verdict
from tests import demo_shop

pytestmark = pytest.mark.django_db

AS_OF = datetime.date.fromisoformat(demo_shop.AS_OF)


def test_each_demo_job_has_the_verdict_in_the_spec():
    demo_shop.build()

    verdicts = {v.job_number: v.verdict for v in verdict.evaluate(AS_OF)}

    assert verdicts == {
        "J-80": "blocked",
        "J-81": "ready",
        "J-82": "at_risk",
        "J-83": "needs_review",
        "J-84": "blocked",
        "J-85": "blocked",
    }


def test_why_the_blocked_demo_jobs_are_blocked():
    demo_shop.build()

    reasons = {v.job_number: " ".join(v.reasons) for v in verdict.evaluate(AS_OF)}

    assert "R-03" in reasons["J-80"]
    assert "Short 1 of PB-1." in reasons["J-84"]
    assert "R-0" not in reasons["J-84"]
    assert "R-07" in reasons["J-85"]


def test_role_users_hold_one_role_each():
    users = demo_shop.add_role_users("synthetic-test-pass-5")

    assert users["buyer"].username == "buyer-1"
    assert list(users["rule_approver"].groups.values_list("name", flat=True)) == ["rule_approver"]
