"""Import adapter: idempotent upserts and row-level rejection. All data is synthetic."""

import copy

import pytest
from django.forms.models import model_to_dict

from shop.importers import ENTITIES, ImportFileError, import_file
from shop.models import BomLine, Component, Receipt
from tests.shop_files import ROWS, load_prerequisites, write_csv, write_json

pytestmark = pytest.mark.django_db


def snapshot(model):
    return [model_to_dict(obj) for obj in model.objects.order_by("pk")]


def test_csv_import_creates_records(tmp_path):
    report = import_file("components", write_csv(tmp_path / "c.csv", ROWS["components"]))
    assert (report.created, report.updated, report.unchanged, report.rejected) == (2, 0, 0, [])
    breaker = Component.objects.get(part_number="P-100")
    assert breaker.interrupting_rating_a == 25000
    assert breaker.sccr_a is None


def test_every_entity_imports_cleanly(tmp_path):
    for entity, rows in ROWS.items():
        report = import_file(entity, write_csv(tmp_path / f"{entity}.csv", rows))
        assert report.rejected == [], entity
        assert report.created == len(rows), entity
    assert Receipt.objects.get().po_line.part.part_number == "P-200"


def test_second_import_changes_nothing(tmp_path):
    for entity, rows in ROWS.items():
        import_file(entity, write_csv(tmp_path / f"{entity}.csv", rows))
    before = {entity: snapshot(ENTITIES[entity].model) for entity in ROWS}
    for entity, rows in ROWS.items():
        report = import_file(entity, tmp_path / f"{entity}.csv")
        assert (report.created, report.updated, report.unchanged) == (0, 0, len(rows)), entity
    assert {entity: snapshot(ENTITIES[entity].model) for entity in ROWS} == before


def test_json_import_matches_csv(tmp_path):
    import_file("components", write_csv(tmp_path / "c.csv", ROWS["components"]))
    from_csv = snapshot(Component)
    report = import_file("components", write_json(tmp_path / "c.json", ROWS["components"]))
    assert report.unchanged == 2
    assert snapshot(Component) == from_csv


def test_changed_value_updates_one_record(tmp_path):
    import_file("components", write_csv(tmp_path / "c.csv", ROWS["components"]))
    rows = copy.deepcopy(ROWS["components"])
    rows[1]["lead_time_days"] = "30"
    report = import_file("components", write_csv(tmp_path / "c2.csv", rows))
    assert (report.created, report.updated, report.unchanged) == (0, 1, 1)
    assert Component.objects.get(part_number="P-200").lead_time_days == 30


def _bad(entity, row_index, **changes):
    rows = copy.deepcopy(ROWS[entity])
    rows[row_index].update(changes)
    return rows


BAD_ROWS = [
    ("missing required field", "components", _bad("components", 1, manufacturer=""),
     "manufacturer"),
    ("not a whole number", "components", _bad("components", 1, sccr_a="10kA"), "sccr_a"),
    ("choice not allowed", "components", _bad("components", 1, ul_status="approved"),
     "ul_status"),
    ("marked rating with no value", "components", _bad("components", 1, sccr_a=""), "sccr_a"),
    ("unknown rating with a value", "components",
     _bad("components", 1, sccr_basis="unknown"), "sccr_a"),
    ("reference to a missing record", "bom_lines", _bad("bom_lines", 1, part="P-999"), "part"),
    ("key repeated in the file", "components",
     [ROWS["components"][0], ROWS["components"][1], ROWS["components"][1]], "part_number"),
]


@pytest.mark.parametrize(
    ("entity", "rows", "field"), [case[1:] for case in BAD_ROWS], ids=[c[0] for c in BAD_ROWS]
)
def test_bad_rows_are_rejected_with_reasons(tmp_path, entity, rows, field):
    load_prerequisites(tmp_path, import_file, upto=entity)
    report = import_file(entity, write_csv(tmp_path / "bad.csv", rows))
    assert len(report.rejected) == 1
    rejection = report.rejected[0]
    # The header is row 1, so the second data row is row 3 and the third is row 4.
    assert rejection.row == len(rows) + 1
    assert field in rejection.reason
    assert report.created == len(rows) - 1


def test_valid_rows_load_beside_bad_rows(tmp_path):
    rows = _bad("components", 0, current_rating_a="thirty")
    report = import_file("components", write_csv(tmp_path / "c.csv", rows))
    assert [r.row for r in report.rejected] == [2]
    assert list(Component.objects.values_list("part_number", flat=True)) == ["P-200"]


def test_json_rows_are_numbered_from_one(tmp_path):
    rows = _bad("components", 1, ul_status="approved")
    report = import_file("components", write_json(tmp_path / "c.json", rows))
    assert [r.row for r in report.rejected] == [2]


def test_bom_line_reference_resolves(tmp_path):
    load_prerequisites(tmp_path, import_file, upto="bom_lines")
    import_file("bom_lines", write_csv(tmp_path / "b.csv", ROWS["bom_lines"]))
    line = BomLine.objects.get(line_number=2)
    assert (line.job.job_number, line.part.part_number, line.revision) == ("J-1", "P-200", "A")


def test_unsupported_file_type(tmp_path):
    path = tmp_path / "c.xlsx"
    path.write_text("x")
    with pytest.raises(ImportFileError, match=r"\.csv or \.json"):
        import_file("components", path)


def test_unknown_entity(tmp_path):
    with pytest.raises(ImportFileError, match="components"):
        import_file("widgets", write_csv(tmp_path / "c.csv", ROWS["components"]))


def test_receipt_matches_the_right_po_line(tmp_path):
    load_prerequisites(tmp_path, import_file, upto="po_lines")
    lines = copy.deepcopy(ROWS["po_lines"])
    lines.append({**lines[0], "line_number": "2", "part": "P-100"})
    import_file("po_lines", write_csv(tmp_path / "po.csv", lines))
    receipts = [{**ROWS["receipts"][0], "po_line_number": "2"}]
    import_file("receipts", write_csv(tmp_path / "r.csv", receipts))
    assert Receipt.objects.get().po_line.part.part_number == "P-100"


def test_receipt_for_missing_po_line_is_rejected(tmp_path):
    load_prerequisites(tmp_path, import_file, upto="receipts")
    receipts = [{**ROWS["receipts"][0], "po_line_number": "9"}]
    report = import_file("receipts", write_csv(tmp_path / "r.csv", receipts))
    assert [r.reason for r in report.rejected] == [
        "po_line_number: No purchase-order line PO-1 line 9."
    ]


def test_combination_rated_column_is_optional(tmp_path):
    rows = copy.deepcopy(ROWS["components"])
    rows[0]["combination_rated"] = "true"

    report = import_file("components", write_csv(tmp_path / "c.csv", rows))

    assert report.rejected == []
    assert Component.objects.get(part_number="P-100").combination_rated is True
    # ROWS has no combination_rated column at all for P-200's file.
    import_file("components", write_csv(tmp_path / "c2.csv", ROWS["components"][1:]))
    assert Component.objects.get(part_number="P-200").combination_rated is False
