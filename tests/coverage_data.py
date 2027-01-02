"""Builders for the Slice 2 worked examples. All data is synthetic.

Jobs carry placeholder requirements of 1 A and 1 V, and parts a placeholder rating of 1 A, so that
every job passes the compliance rules and takes its turn in the forecast (Slice 28). These are not
values from any standard.
"""

import datetime
from decimal import Decimal

from shop.models import (
    AssemblyFamily,
    BomLine,
    Capacity,
    Component,
    DesignRevision,
    Job,
    PurchaseOrderLine,
    Receipt,
    RoutingStep,
    Stock,
)

AS_OF = datetime.date(2027, 1, 4)  # Monday


def day(month_day, year=2027, month=1):
    return datetime.date(year, month, month_day)


def family():
    fam, _ = AssemblyFamily.objects.get_or_create(
        code="FAM-1", defaults={"name": "Synthetic control panel", "standard": "UL 508A"}
    )
    return fam


def part(part_number, stock=None, lead_time_days=10):
    component = Component.objects.create(
        part_number=part_number,
        manufacturer="Synthetic Mfg",
        catalog_number=f"SYN-{part_number}",
        category="synthetic part",
        ul_status="listed",
        sccr_a=1,
        sccr_basis="marked",
        lead_time_days=lead_time_days,
    )
    if stock is not None:
        Stock.objects.create(part=component, quantity_on_hand=Decimal(stock))
    return component


WORK_CENTER = "Synthetic work center"


def capacity(work_center=WORK_CENTER, people=100, hours=8, first_day=None, last_day=None):
    """People at a work center. By default enough that no job waits for another."""
    return Capacity.objects.create(
        work_center=work_center, first_day=first_day or datetime.date(2026, 1, 1),
        last_day=last_day, people=people, hours_per_person=Decimal(hours),
    )


def enough_people(work_center=WORK_CENTER):
    if not Capacity.objects.filter(work_center=work_center).exists():
        capacity(work_center)


def job(job_number, priority, promised, lines=(), hours=(8,), revision="A", status="open"):
    """lines: (part, quantity) pairs, numbered from 1. hours: one routing step per value, which is
    a number of hours at the usual work center or a (work center, hours) pair."""
    record = Job.objects.create(
        job_number=job_number,
        status=status,
        customer="Synthetic Customer",
        family=family(),
        required_voltage_v=1,
        required_sccr_a=1,
        promised_ship_date=promised,
        priority=priority,
        revision=revision,
        drawing_revision=revision,
    )
    DesignRevision.objects.create(job=record, revision=revision, eco_number="ECO-1")
    for number, (component, quantity) in enumerate(lines, start=1):
        BomLine.objects.create(
            job=record,
            revision=revision,
            line_number=number,
            part=component,
            quantity_required=Decimal(quantity),
            circuit_role="power",
        )
    for sequence, step in enumerate(hours, start=1):
        work_center, value = step if isinstance(step, tuple) else (WORK_CENTER, step)
        if work_center == WORK_CENTER:
            enough_people()
        RoutingStep.objects.create(
            job=record,
            revision=revision,
            sequence=sequence * 10,
            work_center=work_center,
            hours=Decimal(value),
        )
    return record


def po_line(po_number, component, quantity_open, promised_date, line_number=1,
            requested_date=None):
    """promised_date None makes an unconfirmed line. The requested date defaults to the promised
    one."""
    return PurchaseOrderLine.objects.create(
        po_number=po_number,
        line_number=line_number,
        part=component,
        quantity_open=Decimal(quantity_open),
        requested_date=requested_date or promised_date,
        promised_date=promised_date,
    )


def receipt(receipt_number, line, quantity, verification):
    return Receipt.objects.create(
        receipt_number=receipt_number,
        po_line=line,
        quantity_received=Decimal(quantity),
        received_date=AS_OF,
        verification=verification,
    )


def example_c(j32_priority=2):
    p300 = part("P-300", stock=3)
    po_line("PO-30", p300, 5, day(15))
    job("J-31", 1, day(20), [(p300, 2)], hours=(8,))
    job("J-32", j32_priority, day(11), [(p300, 2)], hours=(8,))
