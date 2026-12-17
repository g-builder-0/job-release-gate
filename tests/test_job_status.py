"""Slice 14 cases 1 to 4, 6 and 7: job status. Expected values come from the worked examples in
docs/slices/slice-14_spec.md. All data is synthetic."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from accounts.models import User
from shop import coverage, verdict
from shop.importers import import_file
from tests.coverage_data import AS_OF, day, job, part
from tests.shop_files import ROWS, load_prerequisites, write_csv
from tests.workflow_data import request_substitute, signed_in

pytestmark = pytest.mark.django_db

NOT_OPEN = {
    "released": "J-2 is already on the floor, so there's nothing to check before release.",
    "complete": "J-2 is complete, so there's nothing to check before release.",
    "cancelled": "J-2 was cancelled, so there's nothing to check before release.",
}


def test_example_a_released_job_claims_first():
    widget = part("P-1", stock=1)
    job("J-1", 1, day(29), [(widget, 1)])
    job("J-2", 5, day(29), [(widget, 1)], status="released")
    found = coverage.evaluate(AS_OF)
    assert [c.job_number for c in found] == ["J-1"]
    assert found[0].status == coverage.Status.SHORT
    assert found[0].lines[0].reasons == ["Short 1 of P-1."]


def test_example_b_complete_and_cancelled_claim_nothing():
    widget = part("P-1", stock=1)
    job("J-3", 1, day(29), [(widget, 1)], status="complete")
    job("J-4", 1, day(29), [(widget, 1)], status="cancelled")
    job("J-1", 2, day(29), [(widget, 1)])
    found = coverage.evaluate(AS_OF)
    assert [c.job_number for c in found] == ["J-1"]
    assert found[0].lines[0].status == coverage.LineStatus.COVERED
    assert [v.job_number for v in verdict.evaluate(AS_OF)] == ["J-1"]


@pytest.mark.parametrize("what", ["coverage", "compliance", "verdict"])
@pytest.mark.parametrize("status", ["released", "complete", "cancelled"])
def test_example_c_a_job_that_is_not_open_says_so(client, what, status):
    widget = part("P-1", stock=1)
    job("J-2", 5, day(29), [(widget, 1)], status=status)
    client.force_login(User.objects.create_user("planner"))
    response = client.get(f"/api/jobs/J-2/{what}/?as_of=2027-01-04")
    assert response.status_code == 404
    assert response.json() == {"detail": NOT_OPEN[status], "job_status": status}


def test_example_c_an_unknown_job_is_still_unknown(client):
    client.force_login(User.objects.create_user("planner"))
    response = client.get("/api/jobs/J-99/verdict/?as_of=2027-01-04")
    assert response.json()["detail"] == "No job J-99."


@pytest.mark.parametrize("status", ["done", ""], ids=["unknown status", "no status"])
def test_example_d_bad_status_is_rejected(tmp_path, status):
    load_prerequisites(tmp_path, import_file, upto="jobs")
    row = {**ROWS["jobs"][0], "status": status}
    report = import_file("jobs", write_csv(tmp_path / "jobs.csv", [row]))
    assert len(report.rejected) == 1
    assert "status" in report.rejected[0].reason


def test_example_d_every_status_is_accepted(tmp_path):
    load_prerequisites(tmp_path, import_file, upto="jobs")
    rows = [
        {**ROWS["jobs"][0], "job_number": f"J-{n}", "status": status}
        for n, status in enumerate(["open", "released", "complete", "cancelled"])
    ]
    report = import_file("jobs", write_csv(tmp_path / "jobs.csv", rows))
    assert (report.created, report.rejected) == (4, [])


def test_substitute_only_for_open_jobs():
    widget = part("P-1", stock=0)
    part("P-2", stock=1)
    job("J-2", 5, day(29), [(widget, 1)], status="released")
    buyer = signed_in("b", "buyer")
    response = request_substitute(buyer, job="J-2", line=1, substitute="P-2", reason="Short.")
    assert response.status_code == 400
    assert "J-2 is released. Substitutes can be proposed only for open jobs." in str(
        response.json()
    )


@pytest.mark.django_db(transaction=True)
def test_migration_makes_stored_jobs_open():
    executor = MigrationExecutor(connection)
    before = [("shop", "0005_requested_and_promised_dates")]
    after = [("shop", "0006_job_status")]
    executor.migrate(before)
    old = executor.loader.project_state(before).apps
    family = old.get_model("shop", "AssemblyFamily").objects.create(
        code="FAM-1", name="Synthetic control panel", standard="UL 508A"
    )
    old.get_model("shop", "Job").objects.create(
        job_number="J-1", customer="Synthetic Customer", family=family, required_voltage_v=1,
        required_sccr_a=1, promised_ship_date=day(29), priority=1, revision="A",
        drawing_revision="A",
    )
    executor = MigrationExecutor(connection)
    executor.migrate(after)
    new = executor.loader.project_state(after).apps
    assert new.get_model("shop", "Job").objects.get(job_number="J-1").status == "open"
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())
