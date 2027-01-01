"""Synthetic ERP-shaped rows for the import tests. Every name and number here is invented."""

import copy
import csv
import json

from shop.importers import ImportRefused, import_folder

ROWS = {
    "families": [
        {"code": "CP", "name": "Synthetic control panel", "standard": "UL 508A",
         "envelope_max_voltage_v": "none", "envelope_max_sccr_a": "none"},
    ],
    "components": [
        {
            "part_number": "P-100", "manufacturer": "Synthetic Mfg", "catalog_number": "SYN-CB-1",
            "category": "circuit breaker", "ul_status": "listed", "voltage_rating_v": "480",
            "current_rating_a": "30", "sccr_a": "", "sccr_basis": "unknown",
            "interrupting_rating_a": "25000", "lead_time_days": "14",
        },
        {
            "part_number": "P-200", "manufacturer": "Synthetic Mfg", "catalog_number": "SYN-MC-2",
            "category": "motor controller", "ul_status": "recognized", "voltage_rating_v": "480",
            "current_rating_a": "18", "sccr_a": "10000", "sccr_basis": "marked",
            "interrupting_rating_a": "none", "lead_time_days": "21",
        },
    ],
    "jobs": [
        {
            "job_number": "J-1", "customer": "Synthetic Customer", "family": "CP",
            "required_voltage_v": "480", "required_sccr_a": "10000",
            "promised_ship_date": "2027-02-01", "priority": "1", "revision": "A",
            "drawing_revision": "A", "status": "open",
        },
    ],
    "revisions": [
        {"job": "J-1", "revision": "A", "eco_number": "ECO-1"},
    ],
    "bom_lines": [
        {"job": "J-1", "revision": "A", "line_number": "1", "part": "P-100",
         "quantity_required": "1",
         "circuit_role": "power"},
        {"job": "J-1", "revision": "A", "line_number": "2", "part": "P-200",
         "quantity_required": "2",
         "circuit_role": "power"},
    ],
    "routing_steps": [
        {"job": "J-1", "revision": "A", "sequence": "10", "work_center": "Wiring",
         "hours": "6.5"},
    ],
    "stock": [
        {"part": "P-100", "quantity_on_hand": "4"},
    ],
    "po_lines": [
        {"po_number": "PO-1", "line_number": "1", "part": "P-200", "quantity_open": "2",
         "requested_date": "2027-01-15", "promised_date": "2027-01-15"},
    ],
    "receipts": [
        {"receipt_number": "R-1", "po_number": "PO-1", "po_line_number": "1",
         "quantity_received": "1",
         "received_date": "2027-01-10", "verification": "pending"},
    ],
    "alternates": [
        {"part": "P-200", "substitute": "P-100", "family": "CP",
         "approved_by": "Synthetic Engineer", "rationale": "Synthetic example"},
    ],
    "capacity": [
        {"work_center": "Wiring", "first_day": "2026-01-01", "last_day": "", "people": "3",
         "hours_per_person": "8"},
    ],
    "hours_worked": [
        {"job": "J-1", "revision": "A", "sequence": "10", "work_date": "2027-01-04",
         "hours_worked": "2.5", "step_finished": "no"},
    ],
}


def write_csv(path, rows, columns=None):
    """Columns are every key used by any row, so a key left out of one row is a blank cell."""
    columns = columns or list(dict.fromkeys(name for row in rows for name in row))
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_json(path, rows):
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def write_folder(folder, **files):
    """Write a complete set of files, one per entity. Name an entity to replace its rows, or give
    None to leave its file out."""
    folder.mkdir(parents=True, exist_ok=True)
    for entity, usual in ROWS.items():
        path = folder / f"{entity}.csv"
        rows = files.get(entity, usual)
        if rows is None:
            path.unlink(missing_ok=True)
        else:
            write_csv(path, rows, None if rows else list(usual[0]))
    return folder


def import_set(tmp_path, **files):
    """Import a complete set, with any named entity's rows replaced. Returns {entity: report}."""
    reports = import_folder(write_folder(tmp_path / "set", **files))
    return {report.entity: report for report in reports}


def refusal(tmp_path, **files):
    """The problems that refuse a set, as text; an empty list if it is accepted."""
    try:
        import_set(tmp_path, **files)
    except ImportRefused as exc:
        return exc.problems
    return []


def changed(entity, index=0, **changes):
    """The usual rows, with one row's values changed. None leaves the value out."""
    rows = copy.deepcopy(ROWS[entity])
    rows[index].update(changes)
    rows[index] = {name: value for name, value in rows[index].items() if value is not None}
    return rows


# Every file that names the usual job, with no rows, for a set that has other jobs.
NO_JOB_DETAILS = {"revisions": [], "bom_lines": [], "routing_steps": [], "hours_worked": []}
