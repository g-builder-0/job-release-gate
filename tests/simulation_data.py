"""Builders for the simulated ERP's tests (Slice 26). All data is synthetic."""

import datetime
from pathlib import Path

from simulated_erp.erp import Erp

SEED = Path(__file__).resolve().parent.parent / "seed_data" / "synthetic_shop"
BEFORE = datetime.date(2027, 1, 3)  # the last day before the simulation starts


def jan(day):
    return datetime.date(2027, 1, day)


def seed_erp(problems=None):
    return Erp.read(SEED, BEFORE, problems)


def erp_with(*jobs, problems=None):
    """The seed data with only these jobs, and none of BB-25 in stock."""
    whole = seed_erp()
    files = {}
    for name, (columns, rows) in whole._files.items():
        key = {"jobs": "job_number"}.get(name, "job")
        files[name] = (columns, [r for r in rows if key not in columns or r[key] in jobs])
    for row in files["stock"][1]:
        if row["part"] == "BB-25":
            row["quantity_on_hand"] = "0"
    return Erp(files, BEFORE, problems)
