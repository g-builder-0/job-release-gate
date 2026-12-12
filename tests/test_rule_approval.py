"""Slice 4 in-app rule approval (D-052), Example V. All data is synthetic."""

import pytest
from django.utils import timezone

from shop import compliance
from shop.models import AuditEvent, RuleApproval
from tests.workflow_data import post, signed_in

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("r09_unreviewed")]


def rule(rules, rule_id):
    return next(r for r in rules if r["id"] == rule_id)


def test_rule_approver_approves_an_unreviewed_rule():
    approver = signed_in("approver-1", "rule_approver")

    response = post(approver, "/api/rules/R-09/approve/")

    assert response.status_code == 201
    r09 = rule(approver.get("/api/rules/").json()["rules"], "R-09")
    assert r09["status"] == "reviewed"
    assert r09["reviewer"] == "approver-1"
    assert r09["reviewed_on"] == timezone.now().date().isoformat()  # stored in UTC
    event = AuditEvent.objects.get()
    assert (event.actor, event.action, event.target) == ("approver-1", "rule_approved", "R-09")
    assert event.details == {"statement": r09["statement"]}


def test_changed_statement_voids_the_approval():
    approver = signed_in("approver-1", "rule_approver")
    post(approver, "/api/rules/R-09/approve/")
    RuleApproval.objects.update(statement="An older wording of the rule.")

    r09 = next(r for r in compliance.load_rules() if r.id == "R-09")

    assert r09.reviewed is False
    assert r09.reviewer is None


def test_only_a_rule_approver_can_approve():
    engineer = signed_in("engineer-1", "engineer")

    response = post(engineer, "/api/rules/R-09/approve/")

    assert response.status_code == 403
    assert RuleApproval.objects.count() == 0


def test_reviewed_rule_cannot_be_approved_again():
    approver = signed_in("approver-1", "rule_approver")

    response = post(approver, "/api/rules/R-01/approve/")

    assert response.status_code == 409
    assert response.json()["detail"] == "Rule R-01 is already reviewed."


def test_unknown_rule_is_404():
    approver = signed_in("approver-1", "rule_approver")

    response = post(approver, "/api/rules/R-99/approve/")

    assert response.status_code == 404
    assert response.json()["detail"] == "No rule R-99."
