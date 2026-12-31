"""Slice 2 coverage endpoints. Expected values come from worked example C in
docs/slices/slice-2_spec.md. All data is synthetic."""

import datetime

import pytest

from accounts.models import User
from tests.coverage_data import example_c, job, part, po_line

pytestmark = pytest.mark.django_db


@pytest.fixture
def signed_in(client):
    client.force_login(User.objects.create_user("planner"))
    return client


def test_job_coverage_endpoint(signed_in):
    example_c()

    response = signed_in.get("/api/jobs/J-32/coverage/?as_of=2027-01-04")

    assert response.status_code == 200
    body = response.json()
    assert body["as_of"] == "2027-01-04"
    result = body["job"]
    assert result["job_number"] == "J-32"
    assert result["status"] == "at_risk"
    assert result["start_date"] == "2027-01-15"
    assert result["ship_date"] == "2027-01-18"
    assert result["production_days"] == 1
    line = result["lines"][0]
    assert line["part"] == "P-300"
    assert line["status"] == "covered"
    assert line["covered_date"] == "2027-01-15"
    assert [(s["kind"], s["reference"], s["quantity"], s["date"]) for s in line["sources"]] == [
        ("stock", None, "1.000", "2027-01-04"),
        ("purchase_order", "PO-30 line 1", "1.000", "2027-01-15"),
    ]


def test_all_jobs_endpoint(signed_in):
    example_c()

    response = signed_in.get("/api/coverage/?as_of=2027-01-04")

    assert response.status_code == 200
    jobs = response.json()["jobs"]
    assert [(j["job_number"], j["status"]) for j in jobs] == [
        ("J-31", "on_time"),
        ("J-32", "at_risk"),
    ]


def test_shortages_endpoint(signed_in):
    # Slice 19: J-94 is released and claims the 1 in stock and the 1 on order, so it is short
    # 3 - 2 = 1; J-95 is short all 3; the part is short 1 + 3 = 4.
    p = part("P-950", stock=1, lead_time_days=12)
    po_line("PO-95", p, 1, datetime.date(2027, 1, 8))
    job("J-94", 1, datetime.date(2027, 1, 20), [(p, 3)], status="released")
    job("J-95", 1, datetime.date(2027, 1, 20), [(p, 3)])

    response = signed_in.get("/api/shortages/?as_of=2027-01-04")

    assert response.status_code == 200
    assert response.json()["shortages"] == [
        {
            "part": "P-950",
            "total_short": "4.000",
            "lead_time_days": 12,
            "estimated_arrival": "2027-01-16",  # Slice 16: 2027-01-04 + 12 days
            "most_urgent_priority": 1,
            "jobs": [
                {"job_number": "J-94", "short_quantity": "1.000", "status": "released"},
                {"job_number": "J-95", "short_quantity": "3.000", "status": "open"},
            ],
            "counted": [
                {"kind": "purchase_order", "reference": "PO-95 line 1", "quantity": "1.000",
                 "date": "2027-01-08", "requested_date": "2027-01-08"},
            ],
        }
    ]


def test_as_of_defaults_to_today(signed_in):
    response = signed_in.get("/api/coverage/")

    assert response.status_code == 200
    assert response.json()["as_of"] == datetime.date.today().isoformat()


@pytest.mark.parametrize("url", ["/api/coverage/", "/api/shortages/", "/api/jobs/J-1/coverage/"])
def test_endpoints_require_sign_in(client, url):
    assert client.get(url).status_code in (401, 403)


def test_unknown_job_is_404(signed_in):
    response = signed_in.get("/api/jobs/J-404/coverage/")

    assert response.status_code == 404
    assert response.json()["detail"] == "No job J-404."


def test_bad_as_of_is_400(signed_in):
    response = signed_in.get("/api/coverage/?as_of=04/01/2027")

    assert response.status_code == 400
    assert response.json()["as_of"] == ["Give the date as YYYY-MM-DD, for example 2027-01-04."]
