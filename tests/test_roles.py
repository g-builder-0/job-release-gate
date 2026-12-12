"""Slice 4 roles (D-051) and the assign_role command. All data is synthetic."""

import io

import pytest
from django.contrib.auth.models import Group
from django.core.management import CommandError, call_command

from accounts.models import User
from accounts.roles import Role
from shop.models import AuditEvent, SubstitutionRequest
from tests.compliance_data import job, part, tennant_parts
from tests.workflow_data import decide, request_substitute, signed_in

pytestmark = pytest.mark.django_db


@pytest.fixture
def requested():
    job("J-80", lines=tennant_parts("OL-5"))
    part("OL-10", sccr_a=10_000)
    return request_substitute(signed_in("buyer-1", "buyer")).json()["id"]


def test_role_groups_exist():
    assert set(Group.objects.values_list("name", flat=True)) == set(Role.values)


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_buyer_cannot_decide(requested, action):
    buyer = signed_in("buyer-2", "buyer")

    response = decide(buyer, requested, action)

    assert response.status_code == 403
    assert response.json()["detail"] == "Only a user with the engineer role can do this."


@pytest.fixture
def lead():
    """One person with a requesting role and the engineer role (Slice 8)."""
    return signed_in("lead-1", "buyer", "engineer")


@pytest.fixture
def own_request(lead):
    job("J-80", lines=tennant_parts("OL-5"))
    part("OL-10", sccr_a=10_000)
    return request_substitute(lead).json()["id"]


def test_requester_cannot_approve_their_own_request(lead, own_request):
    events = AuditEvent.objects.count()

    response = decide(lead, own_request, "approve")

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You made this request, so another engineer must approve it."
    )
    assert SubstitutionRequest.objects.get().status == "requested"
    assert AuditEvent.objects.count() == events


def test_requester_can_reject_their_own_request(lead, own_request):
    response = decide(lead, own_request, "reject", "Proposed by mistake.")

    assert response.status_code == 200
    assert response.json()["status"] == "rejected"


def test_another_engineer_can_approve_it(own_request):
    response = decide(signed_in("engineer-1", "engineer"), own_request, "approve")

    assert response.status_code == 200
    assert response.json()["decided_by"] == "engineer-1"


def test_engineer_cannot_request():
    job("J-80", lines=tennant_parts("OL-5"))
    part("OL-10", sccr_a=10_000)

    response = request_substitute(signed_in("engineer-1", "engineer"))

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Only a user with the buyer, planner or production_supervisor role can do this."
    )


@pytest.mark.parametrize("role", ["buyer", "planner", "production_supervisor"])
def test_requesters_can_request(role):
    job("J-80", lines=tennant_parts("OL-5"))
    part("OL-10", sccr_a=10_000)

    response = request_substitute(signed_in(f"{role}-1", role))

    assert response.status_code == 201
    assert response.json()["requested_by"] == f"{role}-1"


@pytest.mark.parametrize("role", ["data_technician", "warehouse", "rule_approver"])
def test_other_roles_cannot_request(role):
    job("J-80", lines=tennant_parts("OL-5"))
    part("OL-10", sccr_a=10_000)

    assert request_substitute(signed_in(f"{role}-1", role)).status_code == 403


def test_user_with_no_role_can_read_but_not_write(requested):
    reader = signed_in("reader-1")

    for url in ["/api/substitutions/", f"/api/substitutions/{requested}/", "/api/audit/",
                "/api/verdicts/", "/api/jobs/J-80/verdict/", "/api/rules/"]:
        assert reader.get(url).status_code == 200, url
    assert request_substitute(reader).status_code == 403
    assert decide(reader, requested, "approve").status_code == 403


@pytest.mark.parametrize("url", ["/api/substitutions/", "/api/audit/", "/api/verdicts/",
                                 "/api/jobs/J-80/verdict/"])
def test_reads_need_sign_in(client, url):
    assert client.get(url).status_code in (401, 403)


def test_assign_role_adds_and_removes():
    user = User.objects.create_user("manager-1")
    out = io.StringIO()

    call_command("assign_role", "manager-1", "rule_approver", stdout=out)
    assert user.groups.filter(name="rule_approver").exists()
    assert "manager-1 now has the rule_approver role." in out.getvalue()

    call_command("assign_role", "manager-1", "rule_approver", "--remove", stdout=out)
    assert not user.groups.filter(name="rule_approver").exists()

    events = [(e.actor, e.action, e.target, e.details) for e in AuditEvent.objects.all()]
    assert events == [
        ("manage.py", "role_assigned", "user manager-1", {"role": "rule_approver"}),
        ("manage.py", "role_removed", "user manager-1", {"role": "rule_approver"}),
    ]


def test_assign_role_refuses_unknown_user_or_role():
    User.objects.create_user("manager-1")

    with pytest.raises(CommandError, match="No user named nobody."):
        call_command("assign_role", "nobody", "buyer")
    with pytest.raises(CommandError, match="No role named boss. Use one of: data_technician"):
        call_command("assign_role", "manager-1", "boss")
