"""Slice 26, cases 7 to 10: the simulated ERP by itself, and its command. All data is synthetic."""

import ast
from decimal import Decimal
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from shop.models import Job
from simulated_erp import erp as erp_module
from simulated_erp.erp import FILES, Erp, Impossible, Problems
from simulated_erp.shop_days import run
from tests.simulation_data import SEED, erp_with, jan, seed_erp


def contents(folder):
    return {path.name: path.read_bytes() for path in Path(folder).iterdir()}


@pytest.mark.django_db
def test_the_same_start_gives_the_same_files_with_or_without_a_stop(tmp_path):
    first, again, stopped = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    list(run(erp_with("J-218", "J-121"), first, 12))
    list(run(erp_with("J-218", "J-121"), again, 12))
    list(run(erp_with("J-218", "J-121"), stopped, 10))  # to Fri 15: PO-303 is not verified yet
    list(run(Erp.read(stopped), stopped, 2))
    assert contents(first) == contents(again) == contents(stopped)
    assert len(contents(first)) == len(FILES) + 1


def refused(message, action, *args):
    with pytest.raises(Impossible, match=message):
        action(*args)


def test_what_could_not_happen_is_refused():
    erp = erp_with("J-218", "J-121", "J-205")
    refused("J-205 is not released", erp.issue, "J-205")
    refused("the job is open", erp.work, "J-205", 10, Decimal(4), jan(4))
    erp.release("J-205")
    refused("J-205 is released, so it cannot be released", erp.release, "J-205")
    refused("an earlier step is not finished", erp.work, "J-205", 20, Decimal(4), jan(4))
    refused("nobody at Panel layout", erp.work, "J-205", 10, Decimal(4), jan(9))  # a Saturday
    erp.release("J-121")
    refused("does not have all of its parts", erp.work, "J-121", 10, Decimal(4), jan(4))
    line = next(row for row in erp.rows("po_lines") if row["po_number"] == "PO-303")
    refused("3 arrived, but only 2 are owed", erp.receive, line, Decimal(3), jan(4))
    erp.end_day(jan(4))
    refused("2027-01-04 is over", erp.start_day, jan(4))


def test_working_more_hours_than_people_have_is_refused():
    """Panel layout has 2 people for 8 hours, so 16 hours a day."""
    erp = erp_with("J-205")
    erp.release("J-205")
    erp.steps("J-205")[0]["hours"] = "20"
    erp.work("J-205", 10, Decimal(16), jan(4))
    refused("nobody at Panel layout", erp.work, "J-205", 10, Decimal(1), jan(4))


@pytest.mark.parametrize(("problems", "message"), [
    (Problems(deliveries={("PO-999", 1): []}), "no purchase-order line PO-999 line 1"),
    (Problems(verified_same_day={("PO-303", 2)}), "no purchase-order line PO-303 line 2"),
    (Problems(released_by_mistake={"J-999": jan(4)}), "no job J-999"),
    (Problems(extra_hours={("J-218", 15): 8}), "no step 15 on job J-218"),
])
def test_a_problem_named_for_something_that_does_not_exist_is_refused(problems, message):
    refused(message, seed_erp, problems)


@pytest.mark.django_db
def test_a_shop_that_never_opens_is_refused(tmp_path):
    erp = erp_with("J-218")
    for row in erp.rows("capacity"):
        row["people"] = "0"
    refused("No work center has any hours", list, run(erp, tmp_path, 1))


def test_the_erp_uses_none_of_the_tools_code():
    tree = ast.parse(Path(erp_module.__file__).read_text(encoding="utf-8"))
    used = {a.name for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names}
    used |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert used == {"csv", "datetime", "collections", "dataclasses", "decimal", "pathlib"}


@pytest.mark.django_db
def test_the_command_starts_continues_and_says_what_happened(tmp_path, capsys):
    source, folder = tmp_path / "source", tmp_path / "simulation"
    erp_with("J-205").write(source)
    before = contents(source)
    call_command("simulate_erp", folder, start_from=source, first_day=jan(4), days=2)
    assert capsys.readouterr().out.splitlines() == [
        "2027-01-04: released J-205; worked on J-205", "2027-01-05: worked on J-205"]
    call_command("simulate_erp", folder)
    assert capsys.readouterr().out == "2027-01-06: worked on J-205; completed J-205\n"
    assert Job.objects.get(job_number="J-205").status == "complete"  # the tool knows too
    call_command("simulate_erp", folder)
    assert capsys.readouterr().out == "2027-01-07: no work\n"
    assert contents(source) == before


@pytest.mark.django_db
@pytest.mark.parametrize(("options", "message"), [
    ({}, "holds no simulation yet"),
    ({"first_day": jan(4)}, "--first-day goes with --start-from"),
    ({"start_from": SEED}, "needs --first-day"),
    ({"days": 0}, "1 or more"),
    ({"start_from": "no-such-folder", "first_day": jan(4)}, "no-such-folder"),
])
def test_the_command_says_what_is_wrong(tmp_path, options, message):
    with pytest.raises(CommandError, match=message):
        call_command("simulate_erp", tmp_path / "new", **options)


def test_the_command_never_writes_into_a_folder_with_files(tmp_path):
    (tmp_path / "notes.txt").write_text("keep", encoding="utf-8")
    for folder in (tmp_path, SEED):
        with pytest.raises(CommandError, match="already has files in it"):
            call_command("simulate_erp", folder, start_from=SEED, first_day=jan(4))
    assert contents(tmp_path) == {"notes.txt": b"keep"}
