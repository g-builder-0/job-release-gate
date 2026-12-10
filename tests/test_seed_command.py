"""import_erp and seed_shop management commands. All data is synthetic."""

import copy
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from shop.models import Component, Job
from tests.shop_files import ROWS, write_csv, write_folder

pytestmark = pytest.mark.django_db


def run(*args):
    out = StringIO()
    call_command(*args, stdout=out)
    return out.getvalue()


def test_import_erp_reports_counts(tmp_path):
    output = run("import_erp", "components", str(write_csv(tmp_path / "c.csv", ROWS["components"])))
    assert "2 created, 0 updated, 0 unchanged, 0 rejected" in output


def test_import_erp_exits_with_error_on_rejected_rows(tmp_path):
    rows = copy.deepcopy(ROWS["components"])
    rows[0]["ul_status"] = "approved"
    out = StringIO()
    with pytest.raises(CommandError, match="1 row rejected"):
        call_command("import_erp", "components", str(write_csv(tmp_path / "c.csv", rows)),
                     stdout=out)
    assert "row 2: ul_status" in out.getvalue()
    assert Component.objects.count() == 1


def test_seed_loads_folder_and_is_idempotent(tmp_path):
    folder = write_folder(tmp_path / "seed")
    first = run("seed_shop", str(folder))
    assert "jobs: 1 created" in first
    assert Job.objects.count() == 1
    second = run("seed_shop", str(folder))
    assert " created" not in second.replace("0 created", "")
    assert "jobs: 0 created, 0 updated, 1 unchanged, 0 rejected" in second


def test_seed_missing_folder(tmp_path):
    with pytest.raises(CommandError, match="No folder"):
        run("seed_shop", str(tmp_path / "nowhere"))


def test_seed_exits_with_error_on_rejected_rows(tmp_path):
    folder = write_folder(tmp_path / "seed")
    # Stock is a leaf entity, so one bad row there rejects nothing else.
    rows = copy.deepcopy(ROWS["stock"])
    rows[0]["quantity_on_hand"] = "lots"
    write_csv(folder / "stock.csv", rows)
    with pytest.raises(CommandError, match="1 row rejected"):
        run("seed_shop", str(folder))
