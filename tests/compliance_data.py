"""Builders for the Slice 3 worked examples. All data is synthetic.

The ratings of CB-25, MC-10, OL-5 and OL-10 are Tennant's example (Machine Design, 2006).
Every other number is illustrative and comes from no standard. Envelope limits are set relative
to the job's own requirement, so no real envelope value appears here.
"""

import dataclasses
import json
from decimal import Decimal
from pathlib import Path

from shop import compliance
from shop.models import (
    AssemblyFamily,
    BomLine,
    Component,
    DesignRevision,
    Job,
    RoutingStep,
    Stock,
)
from tests.coverage_data import WORK_CENTER, day, enough_people

REQUIRED_SCCR_A = 10_000
REQUIRED_VOLTAGE_V = 100  # illustrative placeholder


def reviewed_rules():
    """The committed rules, all marked reviewed, for examples that need a pass to be possible."""
    return [dataclasses.replace(rule, status="reviewed") for rule in compliance.load_rules()]


def unreviewed_rules():
    """The committed rules, none reviewed, for the review gate's examples."""
    return [
        dataclasses.replace(rule, status="unreviewed", reviewer=None, reviewed_on=None)
        for rule in compliance.load_rules()
    ]


def write_rules_with_r09_unreviewed(path):
    """A copy of the committed rules with R-09 set back to unreviewed, for the tests and the
    walk-through of in-app rule approval, which need a rule left to approve (D-078)."""
    committed = Path(compliance.__file__).with_name("rules.json")
    data = json.loads(committed.read_text(encoding="utf-8"))
    for record in data["rules"]:
        if record["id"] == "R-09":
            record.update(status="unreviewed", reviewer=None, reviewed_on=None)
    Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def family(code="CP", standard="UL 508A", max_voltage_v=None, max_sccr_a=None):
    return AssemblyFamily.objects.create(
        code=code,
        name=f"Synthetic {standard} family",
        standard=standard,
        envelope_max_voltage_v=max_voltage_v,
        envelope_max_sccr_a=max_sccr_a,
    )


def part(part_number, sccr_a=None, basis="marked", interrupting_a=None, ul_status="listed",
         combination_rated=False, stock=10):
    component = Component.objects.create(
        part_number=part_number,
        manufacturer="Synthetic Mfg",
        catalog_number=f"SYN-{part_number}",
        category="synthetic part",
        ul_status=ul_status,
        sccr_a=sccr_a,
        sccr_basis=basis,
        interrupting_rating_a=interrupting_a,
        combination_rated=combination_rated,
        lead_time_days=10,
    )
    if stock is not None:
        Stock.objects.create(part=component, quantity_on_hand=Decimal(stock))
    return component


def tennant_parts(relay="OL-5"):
    """CB-25, MC-10 and an overload relay, OL-5 or OL-10, as in examples H and I."""
    cb = part("CB-25", basis="unknown", interrupting_a=25_000)
    mc = part("MC-10", sccr_a=10_000)
    ol = part(relay, sccr_a=5_000 if relay == "OL-5" else 10_000)
    return cb, mc, ol


def job(job_number="J-80", lines=(), fam=None, revision="A", drawing_revision=None,
        design_revision=True, routing=True, required_sccr_a=REQUIRED_SCCR_A,
        required_voltage_v=REQUIRED_VOLTAGE_V, priority=1, promised=None):
    """lines: parts on the power circuit, or (part, role) pairs; numbered from 1.
    design_revision: True for a record at the job's revision, a revision letter, or False."""
    record = Job.objects.create(
        job_number=job_number,
        customer="Synthetic Customer",
        family=fam or AssemblyFamily.objects.first() or family(),
        required_voltage_v=required_voltage_v,
        required_sccr_a=required_sccr_a,
        promised_ship_date=promised or day(20),
        priority=priority,
        revision=revision,
        drawing_revision=drawing_revision or revision,
    )
    if design_revision:
        at = revision if design_revision is True else design_revision
        DesignRevision.objects.create(job=record, revision=at, eco_number="ECO-1")
    for number, line in enumerate(lines, start=1):
        component, role = line if isinstance(line, tuple) else (line, "power")
        BomLine.objects.create(
            job=record, revision=revision, line_number=number, part=component,
            quantity_required=Decimal(1), circuit_role=role,
        )
    if routing:
        enough_people()
        RoutingStep.objects.create(
            job=record, revision=revision, sequence=10, work_center=WORK_CENTER,
            hours=Decimal(8),
        )
    return record
