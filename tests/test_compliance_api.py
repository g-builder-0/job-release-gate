"""Slice 3 compliance endpoints. Expected values come from worked examples H and I in
docs/slices/slice-3_spec.md. All data is synthetic."""

import datetime

import pytest

from accounts.models import User
from tests.compliance_data import job, tennant_parts

pytestmark = pytest.mark.django_db


@pytest.fixture
def signed_in(client):
    client.force_login(User.objects.create_user("engineer"))
    return client


def test_job_compliance_endpoint(signed_in):
    job(lines=tennant_parts("OL-5"))

    response = signed_in.get("/api/jobs/J-80/compliance/?as_of=2027-01-04")

    assert response.status_code == 200
    body = response.json()
    assert body["as_of"] == "2027-01-04"
    result = body["job"]
    assert result["job_number"] == "J-80"
    assert result["status"] == "fail"
    assert result["computed_sccr_a"] == 5000
    assert result["required_sccr_a"] == 10000
    r03 = next(r for r in result["results"] if r["rule_id"] == "R-03")
    assert r03["status"] == "fail"
    assert r03["reviewed"] is True
    assert r03["title"] == "Meets the required rating"
    assert r03["reasons"]


def test_all_compliance_endpoint(signed_in):
    job("J-81", lines=tennant_parts("OL-10"))

    response = signed_in.get("/api/compliance/?as_of=2027-01-04")

    assert response.status_code == 200
    jobs = response.json()["jobs"]
    assert [j["job_number"] for j in jobs] == ["J-81"]
    # Example I with the committed rules, all reviewed by Graham (D-049).
    assert jobs[0]["status"] == "pass"
    assert jobs[0]["computed_sccr_a"] == 10000


def test_rules_endpoint(signed_in):
    response = signed_in.get("/api/rules/")

    assert response.status_code == 200
    rules = response.json()["rules"]
    assert [r["id"] for r in rules] == [f"R-0{n}" for n in range(1, 10)]
    assert rules[0]["title"] == "Weakest link"
    assert rules[0]["status"] == "reviewed"
    assert rules[0]["reviewer"] == "Graham"
    assert rules[0]["reviewed_on"] == "2026-12-11"
    assert rules[0]["source"].startswith("D-036")
    assert rules[0]["proposed_by"] == "Graham"


def test_as_of_defaults_to_today(signed_in):
    response = signed_in.get("/api/compliance/")

    assert response.status_code == 200
    assert response.json()["as_of"] == datetime.date.today().isoformat()


@pytest.mark.parametrize("url", ["/api/compliance/", "/api/rules/", "/api/jobs/J-1/compliance/"])
def test_endpoints_require_sign_in(client, url):
    assert client.get(url).status_code in (401, 403)


def test_unknown_job_is_404(signed_in):
    response = signed_in.get("/api/jobs/J-404/compliance/")

    assert response.status_code == 404
    assert response.json()["detail"] == "No job J-404."


def test_bad_as_of_is_400(signed_in):
    response = signed_in.get("/api/compliance/?as_of=04/01/2027")

    assert response.status_code == 400
    assert response.json()["as_of"] == ["Give the date as YYYY-MM-DD, for example 2027-01-04."]
