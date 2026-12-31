"""Slice 15 cases 1 to 6: the import-file contract. Expected values in the examples come from
the import as it is (docs/slices/slice-15_spec.md). All data is synthetic."""

import csv
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command

from shop import import_contract
from shop.importers import ENTITIES, import_file
from tests.shop_files import ROWS, load_prerequisites, write_csv

pytestmark = pytest.mark.django_db

SEED = Path(__file__).parent.parent / "seed_data" / "synthetic_shop"
OUTPUTS = ("import_contract.json", "docs/import_format.md")


@pytest.fixture(scope="module")
def contract():
    return import_contract.build()


def test_committed_contract_is_up_to_date(tmp_path):
    call_command("import_contract", "--out", str(tmp_path), stdout=StringIO())
    for name in OUTPUTS:
        committed = settings.BASE_DIR / name
        generated = tmp_path / name
        assert committed.read_text(encoding="utf-8") == generated.read_text(encoding="utf-8"), (
            f"{name} is out of date. Regenerate it with: python manage.py import_contract"
        )


def test_every_file_lists_the_columns_the_import_reads(contract):
    assert contract["x-load-order"] == list(ENTITIES)
    for name, entity in ENTITIES.items():
        assert list(contract["$defs"][name]["properties"]) == entity.serializer.Meta.fields


def test_example_a_jobs(contract):
    jobs = contract["$defs"]["jobs"]
    assert jobs["properties"]["status"]["enum"] == ["open", "released", "complete", "cancelled"]
    assert {"status", "family"} <= set(jobs["required"])
    assert jobs["properties"]["family"]["x-refers-to"] == {"file": "families", "column": "code"}
    assert jobs["x-key"] == ["job_number"]


def test_example_b_purchase_order_lines(contract):
    lines = contract["$defs"]["po_lines"]
    assert lines["properties"]["requested_date"]["format"] == "date"
    assert lines["properties"]["promised_date"]["format"] == "date"
    assert "requested_date" in lines["required"]
    assert "promised_date" not in lines["required"]
    assert lines["x-key"] == ["po_number", "line_number"]


def test_example_c_components(contract):
    components = contract["$defs"]["components"]
    assert components["properties"]["sccr_a"]["type"] == "integer"
    assert "sccr_a" not in components["required"]
    assert "x-rules" in components


def _import_one(tmp_path, name, row):
    return import_file(name, write_csv(tmp_path / f"{name}-one.csv", [row]))


@pytest.mark.parametrize("name", list(ENTITIES))
def test_required_columns_are_required(tmp_path, contract, name):
    load_prerequisites(tmp_path, import_file, upto=name)
    base = ROWS[name][0]
    assert _import_one(tmp_path, name, base).rejected == []
    schema = contract["$defs"][name]
    ruled = {column for rule in schema.get("x-rules", []) for column in rule["columns"]}
    for column in schema["properties"]:
        row = {k: v for k, v in base.items() if k != column}
        rejected = _import_one(tmp_path, name, row).rejected
        if column in schema["required"]:
            assert rejected and column in rejected[0].reason, (name, column)
        elif column in base and column not in ruled:
            assert rejected == [], (name, column, rejected)


@pytest.mark.parametrize("name", list(ENTITIES))
def test_values_outside_the_list_are_rejected(tmp_path, contract, name):
    load_prerequisites(tmp_path, import_file, upto=name)
    for column, spec in contract["$defs"][name]["properties"].items():
        if "enum" not in spec:
            continue
        row = {**ROWS[name][0], column: "not-a-listed-value"}
        rejected = _import_one(tmp_path, name, row).rejected
        assert rejected and column in rejected[0].reason, (name, column)


def test_seed_headers_are_in_the_contract(contract):
    for name in ENTITIES:
        with open(SEED / f"{name}.csv", newline="", encoding="utf-8-sig") as f:
            header = next(csv.reader(f))
        assert set(header) <= set(contract["$defs"][name]["properties"]), name


def test_stock_file_states_what_the_erp_must_count(contract):
    """D-152: the ERP sends one total per part, of parts a job could use right now."""
    note = contract["$defs"]["stock"]["properties"]["quantity_on_hand"]["description"]
    leave_out, keep = note.split("Keep")
    for excluded in ("rejected", "quarantined", "scrapped", "issued", "not yet verified"):
        assert excluded in leave_out
    assert "reserved" in keep


def test_a_second_stock_row_for_a_part_is_rejected(tmp_path):
    """D-152: one total per part, so rows are never added together."""
    load_prerequisites(tmp_path, import_file, upto="stock")
    row = ROWS["stock"][0]
    report = import_file("stock", write_csv(tmp_path / "stock-twice.csv", [row, row]))
    assert [r.row for r in report.rejected] == [3]
    assert "same as row 2" in report.rejected[0].reason


def test_jobs_file_states_when_the_erp_marks_a_job_released(contract):
    """D-153: the ERP's status is trusted, so the contract says when it must change."""
    note = contract["$defs"]["jobs"]["properties"]["status"]["description"]
    assert "released before work starts" in note
    assert "cannot check" in note
