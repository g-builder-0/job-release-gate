"""The seed_shop management command. All data is synthetic."""

from io import StringIO

import pytest
from django.core.management import call_command, get_commands
from django.core.management.base import CommandError

from shop.models import Component, Job
from tests.shop_files import changed, write_folder

pytestmark = pytest.mark.django_db


def run(*args):
    out = StringIO()
    call_command(*args, stdout=out)
    return out.getvalue()


def test_a_folder_loads_and_loading_it_again_changes_nothing(tmp_path):
    folder = write_folder(tmp_path / "seed")
    assert "jobs: 1 new, 0 changed, 0 unchanged" in run("seed_shop", str(folder))
    assert Job.objects.count() == 1
    second = run("seed_shop", str(folder))
    assert "jobs: 0 new, 0 changed, 1 unchanged" in second
    assert second.count("0 new, 0 changed") == 12


def test_records_no_longer_in_the_files_are_named(tmp_path):
    run("seed_shop", str(write_folder(tmp_path / "seed")))
    output = run("seed_shop", str(write_folder(tmp_path / "seed", receipts=[], alternates=[])))
    assert "receipts: 0 new, 0 changed, 0 unchanged, 1 no longer in the files: R-1" in output


def test_missing_folder(tmp_path):
    with pytest.raises(CommandError, match="No folder"):
        run("seed_shop", str(tmp_path / "nowhere"))


def test_every_problem_is_printed_and_nothing_is_imported(tmp_path):
    folder = write_folder(
        tmp_path / "seed",
        stock=changed("stock", quantity_on_hand="lots"),
        receipts=changed("receipts", quantity_received="0"),
    )
    out = StringIO()
    with pytest.raises(CommandError, match="Nothing was imported"):
        call_command("seed_shop", str(folder), stdout=out)
    assert "stock.csv row 2: quantity_on_hand: " in out.getvalue()
    assert "receipts.csv row 2: quantity_received: " in out.getvalue()
    assert not Component.objects.exists()


def test_one_file_cannot_be_imported_by_itself():
    """D-181: import_erp is gone."""
    assert "import_erp" not in get_commands()
