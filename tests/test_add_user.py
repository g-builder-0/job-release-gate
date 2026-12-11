"""Slice 5 case 4: the add_user command (D-066). All data is synthetic."""

import pytest
from django.core.management import CommandError, call_command

from accounts.models import User
from shop.models import AuditEvent

pytestmark = pytest.mark.django_db

PASSWORD = "synthetic-test-pass-5"  # test value for this app only


@pytest.fixture
def typed(monkeypatch):
    """The password typed twice at the prompt."""
    answers = iter([PASSWORD, PASSWORD])
    monkeypatch.setattr("getpass.getpass", lambda prompt="": next(answers))


def test_adds_user_with_password_and_roles(typed):
    call_command("add_user", "eng-1", "--role", "engineer", "--role", "rule_approver")

    user = User.objects.get(username="eng-1")
    assert user.check_password(PASSWORD)
    assert sorted(user.groups.values_list("name", flat=True)) == ["engineer", "rule_approver"]
    assert AuditEvent.objects.filter(action="user_added", target="user eng-1").exists()


def test_refuses_existing_user(typed):
    User.objects.create_user("eng-1")

    with pytest.raises(CommandError, match="A user named eng-1 already exists."):
        call_command("add_user", "eng-1")


def test_refuses_unknown_role(typed):
    with pytest.raises(CommandError, match="No role named boss. Use one of: data_technician"):
        call_command("add_user", "eng-1", "--role", "boss")
    assert not User.objects.filter(username="eng-1").exists()


def test_refuses_passwords_that_differ(monkeypatch):
    answers = iter([PASSWORD, "other"])
    monkeypatch.setattr("getpass.getpass", lambda prompt="": next(answers))

    with pytest.raises(CommandError, match="The two passwords differ. Run the command again."):
        call_command("add_user", "eng-1")
    assert not User.objects.filter(username="eng-1").exists()


def test_refuses_blank_password(monkeypatch):
    monkeypatch.setattr("getpass.getpass", lambda prompt="": "")

    with pytest.raises(CommandError, match="Type a password"):
        call_command("add_user", "eng-1")
