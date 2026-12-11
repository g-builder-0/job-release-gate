"""Slice 5 cases 1-3: sign in and out through /api/session/ (D-066). All data is synthetic."""

import pytest
from django.contrib.auth.models import Group
from django.test import Client

from accounts.models import User

pytestmark = pytest.mark.django_db

PASSWORD = "synthetic-test-pass-5"  # test value for this app only


@pytest.fixture
def buyer():
    user = User.objects.create_user("buyer-1", password=PASSWORD)
    user.groups.add(Group.objects.get(name="buyer"), Group.objects.get(name="planner"))
    return user


def csrf_client():
    client = Client(enforce_csrf_checks=True)
    response = client.get("/api/session/")
    return client, response.cookies["csrftoken"].value


def test_visitor_is_told_no_one_is_signed_in_and_gets_a_csrf_cookie():
    client = Client()
    response = client.get("/api/session/")

    assert response.status_code == 200
    assert response.json() == {"user": None}
    assert "csrftoken" in response.cookies


def test_signed_in_user_sees_name_and_roles(buyer):
    client = Client()
    client.force_login(buyer)

    body = client.get("/api/session/").json()

    assert body == {"user": {"username": "buyer-1", "roles": ["buyer", "planner"]}}


def test_sign_in_with_right_pair(buyer):
    client, token = csrf_client()

    response = client.post(
        "/api/session/", {"username": "buyer-1", "password": PASSWORD},
        content_type="application/json", HTTP_X_CSRFTOKEN=token,
    )

    assert response.status_code == 200
    assert response.json()["user"]["username"] == "buyer-1"
    assert client.get("/api/verdicts/?as_of=2027-01-04").status_code == 200


def test_sign_in_with_wrong_pair_is_refused_plainly(buyer):
    client, token = csrf_client()

    response = client.post(
        "/api/session/", {"username": "buyer-1", "password": "wrong"},
        content_type="application/json", HTTP_X_CSRFTOKEN=token,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "That username and password don't match. Check them and try again."
    )


def test_sign_in_without_csrf_token_is_refused(buyer):
    client, _ = csrf_client()

    response = client.post(
        "/api/session/", {"username": "buyer-1", "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == 403
    assert client.get("/api/session/").json() == {"user": None}


def test_sign_in_needs_both_fields(buyer):
    client, token = csrf_client()

    response = client.post(
        "/api/session/", {"username": "buyer-1"},
        content_type="application/json", HTTP_X_CSRFTOKEN=token,
    )

    assert response.status_code == 400
    assert "password" in response.json()


def test_sign_out(buyer):
    client, token = csrf_client()
    client.post(
        "/api/session/", {"username": "buyer-1", "password": PASSWORD},
        content_type="application/json", HTTP_X_CSRFTOKEN=token,
    )
    token = client.cookies["csrftoken"].value  # rotated on sign-in

    response = client.delete("/api/session/", HTTP_X_CSRFTOKEN=token)

    assert response.status_code == 204
    assert client.get("/api/session/").json() == {"user": None}
    assert client.get("/api/verdicts/").status_code == 403
