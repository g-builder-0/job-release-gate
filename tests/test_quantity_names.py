"""Slice 20: quantity columns that say what they count (docs/slices/slice-20_spec.md, D-156).
All data is synthetic."""

import datetime

import pytest

from shop import import_contract
from tests.coverage_data import job, part
from tests.shop_files import ROWS, refusal

pytestmark = pytest.mark.django_db

RENAMED = [("bom_lines", "quantity_required"), ("receipts", "quantity_received")]


@pytest.mark.parametrize(("name", "column"), RENAMED)
def test_the_old_name_is_refused_and_the_new_one_named(tmp_path, name, column):
    rows = [
        {("quantity" if key == column else key): value for key, value in row.items()}
        for row in ROWS[name]
    ]
    assert refusal(tmp_path, **{name: rows}) == [f"{name}.csv: add the column {column}."]


@pytest.mark.parametrize(("name", "column"), RENAMED)
def test_the_contract_says_what_each_column_counts(name, column):
    schema = import_contract.build()["$defs"][name]
    assert column in schema["required"]
    assert schema["properties"][column]["description"]
    assert "quantity" not in schema["properties"]


def test_the_api_names_a_lines_required_quantity(client, django_user_model):
    client.force_login(django_user_model.objects.create_user("reader"))
    job("J-1", 1, datetime.date(2027, 1, 20), [(part("P-1", stock=9), 4)])
    line = client.get("/api/jobs/J-1/coverage/?as_of=2027-01-04").json()["job"]["lines"][0]
    assert line["quantity_required"] == "4.000"
    assert "quantity" not in line
