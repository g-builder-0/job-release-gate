"""Slice 13 cases 1 to 8: requested and promised dates. Expected values come from the worked
examples in docs/slices/slice-13_spec.md. All data is synthetic, and the secret below is a test
value, not a real one."""

import datetime
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from accounts.models import User
from shop import coverage, delivery_updates, verdict, whatif
from shop.importers import import_file
from shop.models import PurchaseOrderLine
from tests.coverage_data import AS_OF, day, job, part, po_line
from tests.shop_files import ROWS, load_prerequisites, write_csv
from tests.test_delivery_updates import NOW, SECRET, message, send

pytestmark = pytest.mark.django_db

SEED = Path(__file__).parent.parent / "seed_data"
REASON_121 = (
    "Needs 1 from PO-121 line 1, which has no date confirmed by the supplier "
    "(requested 2027-01-20)."
)


@pytest.fixture
def seeded():
    call_command("seed_shop", str(SEED / "synthetic_shop"), stdout=StringIO())


@pytest.fixture
def updates_accepted(settings, monkeypatch):
    settings.DELIVERY_UPDATE_SECRET = SECRET
    monkeypatch.setattr(delivery_updates, "now", lambda: NOW)


def test_example_a_unconfirmed_line_puts_the_job_in_review(seeded):
    found = coverage.job_coverage("J-121", AS_OF)
    assert found.status == coverage.Status.NEEDS_REVIEW
    assert (found.start_date, found.ship_date) == (None, None)
    line = next(line for line in found.lines if line.part == "PS-21")
    assert line.reasons == [REASON_121]
    source = line.sources[0]
    assert (source.reference, source.date, source.requested_date) == (
        "PO-121 line 1", None, day(20),
    )
    assert verdict.job_verdict("J-121", AS_OF).verdict == "needs_review"


def test_example_b_a_delivery_update_confirms_the_line(seeded, updates_accepted):
    response = send(message("SUP-121", po="PO-121", line=1, date="2027-01-20"))
    assert response.status_code in (200, 201, 202), response.content
    found = coverage.job_coverage("J-121", AS_OF)
    assert found.status == coverage.Status.ON_TIME
    assert (found.start_date, found.ship_date) == (day(20), day(25))
    assert verdict.job_verdict("J-121", AS_OF).verdict == "ready"


def test_example_c_confirmed_supply_is_claimed_first():
    widget = part("P-1", stock=0)
    po_line("PO-A", widget, 1, day(12))
    po_line("PO-B", widget, 1, None, requested_date=day(8))
    job("J-1", 1, day(29), [(widget, 1)])
    job("J-2", 2, day(29), [(widget, 1)])
    first, second = coverage.evaluate(AS_OF)
    assert [s.reference for s in first.lines[0].sources] == ["PO-A line 1"]
    assert first.lines[0].covered_date == day(12)
    assert [s.reference for s in second.lines[0].sources] == ["PO-B line 1"]
    assert second.status == coverage.Status.NEEDS_REVIEW


def _import_po_lines(tmp_path, **changes):
    load_prerequisites(tmp_path, import_file, upto="po_lines")
    row = {**ROWS["po_lines"][0], **changes}
    return import_file("po_lines", write_csv(tmp_path / "po.csv", [row]))


def test_example_d_blank_promised_date_is_accepted(tmp_path):
    report = _import_po_lines(tmp_path, requested_date="2027-01-20", promised_date="")
    assert report.rejected == []
    line = PurchaseOrderLine.objects.get(po_number="PO-1")
    assert (line.requested_date, line.promised_date) == (day(20), None)


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"requested_date": ""}, "requested_date"),
        ({"promised_date": "2027-13-01"}, "promised_date"),
    ],
    ids=["no requested date", "malformed promised date"],
)
def test_example_d_bad_dates_are_rejected(tmp_path, changes, field):
    report = _import_po_lines(tmp_path, **changes)
    assert len(report.rejected) == 1
    assert field in report.rejected[0].reason


def test_coverage_api_gives_requested_date(client):
    widget = part("P-1", stock=0)
    po_line("PO-A", widget, 1, day(12), requested_date=day(8))
    po_line("PO-B", widget, 1, None, requested_date=day(8))
    job("J-1", 1, day(29), [(widget, 2)])
    client.force_login(User.objects.create_user("planner"))
    body = client.get("/api/jobs/J-1/coverage/?as_of=2027-01-04").json()
    sources = body["job"]["lines"][0]["sources"]
    assert [(s["reference"], s["date"], s["requested_date"]) for s in sources] == [
        ("PO-A line 1", "2027-01-12", "2027-01-08"),
        ("PO-B line 1", None, "2027-01-08"),
    ]


def test_risks_leave_out_unconfirmed_lines(seeded):
    assert "PO-121 line 1" not in {risk.reference for risk in whatif.risks(AS_OF)}


@pytest.mark.django_db(transaction=True)
def test_migration_copies_the_old_date():
    executor = MigrationExecutor(connection)
    before = [("shop", "0004_delivery_update")]
    after = [("shop", "0005_requested_and_promised_dates")]
    executor.migrate(before)
    old = executor.loader.project_state(before).apps
    Component = old.get_model("shop", "Component")
    Line = old.get_model("shop", "PurchaseOrderLine")
    widget = Component.objects.create(
        part_number="P-1", manufacturer="Synthetic Mfg", catalog_number="SYN-P-1",
        category="synthetic part", ul_status="listed", sccr_basis="unknown", lead_time_days=10,
    )
    Line.objects.create(
        po_number="PO-1", line_number=1, part=widget, quantity_open=1,
        promise_date=datetime.date(2027, 1, 15),
    )
    executor = MigrationExecutor(connection)
    executor.migrate(after)
    new = executor.loader.project_state(after).apps
    line = new.get_model("shop", "PurchaseOrderLine").objects.get(po_number="PO-1")
    assert (line.requested_date, line.promised_date) == (day(15), day(15))
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())
