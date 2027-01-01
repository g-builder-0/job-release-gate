"""Slice 24: complete sets of ERP files, or nothing (docs/slices/slice-24_spec.md). Also the
Slice 1 cases that still hold. All data is synthetic."""

import json

import pytest
from django.db import connection
from django.forms.models import model_to_dict

from shop import compliance, coverage, whatif
from shop.importers import ENTITIES, ImportRefused, import_folder
from shop.models import AssemblyFamily, BomLine, Component, ErpImport, Job, Receipt
from tests.coverage_data import AS_OF
from tests.shop_files import (
    NO_JOB_DETAILS,
    ROWS,
    changed,
    import_set,
    refusal,
    write_csv,
    write_folder,
    write_json,
)

pytestmark = pytest.mark.django_db

EMPTY_ALLOWED = [name for name in ENTITIES if name not in (
    "jobs", "components", "stock", "capacity", "hours_worked"  # hours_worked keeps its rows (D-201)
)]


def stored():
    """Every stored ERP record, in use or not."""
    return {
        name: [model_to_dict(obj) for obj in entity.model._base_manager.order_by("pk")]
        for name, entity in ENTITIES.items()
    }


def counts(report):
    return report.created, report.updated, report.unchanged, report.gone


def test_case_1_a_complete_set_loads_and_loading_it_again_changes_nothing(tmp_path):
    first = import_set(tmp_path)
    assert {name: counts(first[name]) for name in ROWS} == {
        name: (len(rows), 0, 0, []) for name, rows in ROWS.items()
    }
    assert Receipt.objects.get().po_line.part.part_number == "P-200"
    line = BomLine.objects.get(line_number=2)
    assert (line.job.job_number, line.part.part_number, line.revision) == ("J-1", "P-200", "A")
    before = stored()
    second = import_set(tmp_path)
    assert {name: counts(second[name]) for name in ROWS} == {
        name: (0, 0, len(rows), []) for name, rows in ROWS.items()
    }
    assert stored() == before


def test_case_1_json_matches_csv(tmp_path):
    import_set(tmp_path)
    before = stored()
    folder = tmp_path / "json"
    folder.mkdir()
    for name, rows in ROWS.items():
        write_json(folder / f"{name}.json", rows)
    assert all(report.unchanged == len(ROWS[report.entity]) for report in import_folder(folder))
    assert stored() == before


def test_a_changed_value_updates_one_record(tmp_path):
    import_set(tmp_path)
    report = import_set(tmp_path, components=changed("components", 1, lead_time_days="30"))
    assert counts(report["components"]) == (0, 1, 1, [])
    assert Component.objects.get(part_number="P-200").lead_time_days == 30


def test_case_2_every_missing_file_is_named(tmp_path):
    problems = refusal(tmp_path, stock=None, receipts=None)
    assert [p.split(":")[0] for p in problems] == ["stock", "receipts"]
    assert "stock.csv or stock.json" in problems[0]
    assert not Job.objects.exists()


def test_case_2_two_files_for_one_entity(tmp_path):
    folder = write_folder(tmp_path / "set")
    write_json(folder / "stock.json", ROWS["stock"])
    with pytest.raises(ImportRefused) as refused:
        import_folder(folder)
    (problem,) = refused.value.problems
    assert "stock.csv" in problem and "stock.json" in problem and "Keep one" in problem


def refused_with(folder, name, text):
    (folder / name).write_text(text, encoding="utf-8")
    with pytest.raises(ImportRefused) as refused:
        import_folder(folder)
    return refused.value.problems


@pytest.mark.parametrize("text", ["", "\n"], ids=["no bytes", "blank line"])
def test_case_3_a_csv_without_headings(tmp_path, text):
    (problem,) = refused_with(write_folder(tmp_path / "set"), "receipts.csv", text)
    assert problem.startswith("receipts.csv: ") and "headings" in problem


@pytest.mark.parametrize(
    ("name", "column"),
    [
        ("components", "interrupting_rating_a"),
        ("families", "envelope_max_voltage_v"),
        ("families", "envelope_max_sccr_a"),
        ("jobs", "status"),
    ],
)
def test_case_3_a_missing_required_column_is_named_once(tmp_path, name, column):
    rows = [{k: v for k, v in row.items() if k != column} for row in ROWS[name]]
    assert refusal(tmp_path, **{name: rows}) == [f"{name}.csv: add the column {column}."]


@pytest.mark.parametrize(
    ("text", "expected"),
    [('{"part": "P-100"}', "a list of objects"), ("[", "not valid JSON"),
     ('["P-100"]', "row 1: each row must be an object")],
    ids=["one object", "broken", "a list of text"],
)
def test_case_3_json_of_the_wrong_shape(tmp_path, text, expected):
    folder = write_folder(tmp_path / "set", stock=None)
    (problem,) = refused_with(folder, "stock.json", text)
    assert problem.startswith("stock.json") and expected in problem


def test_case_3_a_csv_that_is_not_utf8_is_refused_by_name(tmp_path):
    folder = write_folder(tmp_path / "set")
    (folder / "stock.csv").write_bytes(b"part,quantity_on_hand\nP-\xff,1\n")
    with pytest.raises(ImportRefused) as refused:
        import_folder(folder)
    (problem,) = refused.value.problems
    assert problem.startswith("stock.csv: ") and "UTF-8" in problem


def test_case_4_one_wrong_row_in_the_last_file_changes_nothing(tmp_path):
    import_set(tmp_path)
    before, imports = stored(), list(ErpImport.objects.values())
    problems = refusal(
        tmp_path,
        components=changed("components", 1, lead_time_days="30"),
        stock=changed("stock", quantity_on_hand="9"),
        po_lines=[],
        receipts=[],
        alternates=changed("alternates", approved_by=""),
    )
    assert len(problems) == 1
    assert problems[0].startswith("alternates.csv row 2: approved_by: ")
    assert stored() == before
    assert list(ErpImport.objects.values()) == imports


def test_case_4_wrong_rows_in_unrelated_files_are_all_named(tmp_path):
    problems = refusal(
        tmp_path,
        bom_lines=changed("bom_lines", 1, part="XX-999"),
        receipts=changed("receipts", po_line_number="9"),
    )
    assert len(problems) == 2
    assert problems[0].startswith("bom_lines.csv row 3: part: ") and "XX-999" in problems[0]
    assert problems[1] == (
        "receipts.csv row 2: po_line_number: No purchase-order line PO-1 line 9."
    )


def test_case_4_files_that_depend_on_a_wrong_one_are_not_checked(tmp_path):
    problems = refusal(tmp_path, po_lines=changed("po_lines", requested_date="soon"))
    assert problems[0].startswith("po_lines.csv row 2: requested_date: ")
    assert problems[1:] == ["receipts.csv: not checked, because po_lines.csv has wrong rows."]


def test_case_4_the_cause_is_named_through_a_chain_of_files(tmp_path):
    """Receipts name purchase-order lines, which name components; only components is wrong."""
    problems = refusal(tmp_path, components=changed("components", 1, manufacturer=""))
    assert problems[0].startswith("components.csv row 3: manufacturer: ")
    assert problems[1:] == [
        f"{name}.csv: not checked, because components.csv has wrong rows."
        for name in ("bom_lines", "stock", "po_lines", "receipts", "alternates")
    ]


BAD_ROWS = [
    ("missing required value", "components", {"manufacturer": ""}, "manufacturer"),
    ("not a whole number", "components", {"sccr_a": "10kA"}, "sccr_a"),
    ("choice not allowed", "components", {"ul_status": "approved"}, "ul_status"),
    ("marked rating with no value", "components", {"sccr_a": ""}, "sccr_a"),
    ("unknown rating with a value", "components", {"sccr_basis": "unknown"}, "sccr_a"),
    ("key repeated in the file", "components", {"part_number": "P-100"}, "same as row 2"),
]


@pytest.mark.parametrize(
    ("entity", "changes", "text"), [case[1:] for case in BAD_ROWS], ids=[c[0] for c in BAD_ROWS]
)
def test_a_wrong_row_is_named_with_its_reason(tmp_path, entity, changes, text):
    problems = refusal(tmp_path, **{entity: changed(entity, 1, **changes)})
    # The headings are row 1, so the second record is row 3.
    assert problems[0].startswith(f"{entity}.csv row 3: ") and text in problems[0]
    assert not Component.objects.exists()


def test_json_rows_are_numbered_from_one(tmp_path):
    folder = write_folder(tmp_path / "set", stock=None)
    (problem,) = refused_with(folder, "stock.json", json.dumps([{"part": "P-100"}]))
    assert problem.startswith("stock.json row 1: quantity_on_hand: ")


def test_a_receipt_matches_the_right_purchase_order_line(tmp_path):
    line = ROWS["po_lines"][0]
    import_set(
        tmp_path,
        po_lines=[line, {**line, "line_number": "2", "part": "P-100"}],
        receipts=changed("receipts", po_line_number="2"),
    )
    assert Receipt.objects.get().po_line.part.part_number == "P-100"


def test_combination_rated_is_optional_and_resets_when_left_out(tmp_path):
    import_set(tmp_path, components=changed("components", combination_rated="true"))
    assert Component.objects.get(part_number="P-100").combination_rated is True
    import_set(tmp_path)
    assert Component.objects.get(part_number="P-100").combination_rated is False


def _none_of(entity):
    """A set in which this file has no rows, and neither does any file that refers to it."""
    dependents = {"po_lines": ["receipts"], "routing_steps": ["hours_worked"]}
    if entity == "families":
        return None
    return {name: [] for name in [entity, *dependents.get(entity, [])]}


@pytest.mark.parametrize("entity", [name for name in EMPTY_ALLOWED if name != "families"])
def test_case_8_headings_and_no_rows_mean_none_today(tmp_path, entity):
    import_set(tmp_path)
    report = import_set(tmp_path, **_none_of(entity))
    assert len(report[entity].gone) == len(ROWS[entity])
    assert not ENTITIES[entity].model.objects.exists()


def test_case_8_an_empty_families_file_is_refused_only_through_its_jobs(tmp_path):
    problems = refusal(tmp_path, families=[], alternates=[])
    assert problems[0].startswith("jobs.csv row 2: family: ")


@pytest.mark.parametrize("entity", ["jobs", "components", "stock"])
def test_case_8_empty_jobs_components_or_stock_refuses(tmp_path, entity):
    expected = "has no rows. The ERP's export has probably failed"
    (problem,) = refusal(tmp_path, **{entity: []})
    assert problem.startswith(f"{entity}.csv: ") and expected in problem
    folder = write_folder(tmp_path / "json", **{entity: None})
    (problem,) = refused_with(folder, f"{entity}.json", "[]")
    assert problem.startswith(f"{entity}.json: ") and expected in problem


def test_case_8_an_empty_json_list_means_none_today(tmp_path):
    folder = write_folder(tmp_path / "set", receipts=None)
    (folder / "receipts.json").write_text("[]", encoding="utf-8")
    import_folder(folder)
    assert not Receipt.objects.exists()


NUMBERS = [
    ("bom_lines", "quantity_required", False),
    ("receipts", "quantity_received", False),
    ("routing_steps", "hours", False),
    ("bom_lines", "quantity_issued", True),
    ("stock", "quantity_on_hand", True),
    ("po_lines", "quantity_open", True),
]


@pytest.mark.parametrize(("entity", "column", "zero_allowed"), NUMBERS)
def test_case_9_numbers(tmp_path, entity, column, zero_allowed):
    for value, allowed in [("-1", False), ("0", zero_allowed), ("1", True)]:
        problems = refusal(tmp_path, **{entity: changed(entity, **{column: value})})
        if allowed:
            assert problems == [], value
        else:
            assert problems[0].startswith(f"{entity}.csv row 2: {column}: "), value


NONE_COLUMNS = [
    ("families", "envelope_max_voltage_v"),
    ("families", "envelope_max_sccr_a"),
    ("components", "interrupting_rating_a"),
]


@pytest.mark.parametrize(("entity", "column"), NONE_COLUMNS)
def test_case_10_blank_is_refused_and_none_is_accepted(tmp_path, entity, column):
    for value in ("", "None", "n/a", "-1"):
        problems = refusal(tmp_path, **{entity: changed(entity, **{column: value})})
        assert problems[0].startswith(f"{entity}.csv row 2: {column}: "), value
        assert "the word none" in problems[0], value
    for value, kept in (("7", 7), ("none", None)):
        import_set(tmp_path, **{entity: changed(entity, **{column: value})})
        assert getattr(ENTITIES[entity].model.objects.order_by("pk")[0], column) == kept


def test_case_10_a_ul_891_family_with_none_needs_review(tmp_path):
    import_set(tmp_path, families=changed("families", standard="UL 891"))
    assert AssemblyFamily.objects.get().envelope_max_sccr_a is None
    result = compliance.job_compliance("J-1", AS_OF)
    assert next(r for r in result.results if r.rule_id == "R-05").status == "needs_review"


def test_every_job_status_is_accepted(tmp_path):
    rows = [
        {**ROWS["jobs"][0], "job_number": f"J-{n}", "status": status}
        for n, status in enumerate(["open", "released", "complete", "cancelled"])
    ]
    assert import_set(tmp_path, jobs=rows, **NO_JOB_DETAILS)["jobs"].created == 4


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("path", ["/api/verdicts/", "/api/coverage/", "/api/shortages/"])
def test_case_12_an_answer_reads_one_snapshot(tmp_path, client, django_user_model, monkeypatch,
                                              path):
    """SQLite gives a transaction one unchanging view, so the whole answer must be inside one."""
    import_set(tmp_path)
    client.force_login(django_user_model.objects.create_user("reader"))
    inside = []
    original = coverage._jobs
    monkeypatch.setattr(
        coverage, "_jobs", lambda: (inside.append(connection.in_atomic_block), original())[1]
    )
    assert client.get(f"{path}?as_of=2027-01-04").status_code == 200
    assert inside and all(inside)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "evaluate", [compliance.evaluate, lambda as_of: whatif.compare([], as_of)],
    ids=["compliance", "what-if"],
)
def test_case_12_an_evaluation_outside_a_read_uses_one_snapshot(tmp_path, monkeypatch, evaluate):
    """A decision evaluates before it writes, and a what-if is not a read request (D-181)."""
    import_set(tmp_path)
    inside = []
    original = coverage._jobs
    monkeypatch.setattr(
        coverage, "_jobs", lambda: (inside.append(connection.in_atomic_block), original())[1]
    )
    evaluate(AS_OF)
    assert inside and all(inside)


def test_extra_columns_are_ignored(tmp_path):
    rows = changed("stock", note="counted twice")
    folder = write_folder(tmp_path / "set")
    write_csv(folder / "stock.csv", rows)
    import_folder(folder)
