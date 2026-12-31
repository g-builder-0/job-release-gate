"""Synthetic ERP-shaped rows for the import tests. Every name and number here is invented."""

import csv
import json

ROWS = {
    "families": [
        {"code": "CP", "name": "Synthetic control panel", "standard": "UL 508A"},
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
            "interrupting_rating_a": "", "lead_time_days": "21",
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
}


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_json(path, rows):
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def write_folder(folder):
    """Write one CSV file per entity into folder, as the seed command expects."""
    folder.mkdir(exist_ok=True)
    for entity, rows in ROWS.items():
        write_csv(folder / f"{entity}.csv", rows)
    return folder


def load_prerequisites(tmp_path, import_file, upto):
    """Import every entity before `upto`, so references resolve."""
    for entity, rows in ROWS.items():
        if entity == upto:
            return
        report = import_file(entity, write_csv(tmp_path / f"pre_{entity}.csv", rows))
        assert not report.rejected, report.rejected
