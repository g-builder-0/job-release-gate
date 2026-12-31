"""How late can a delivery be, and what if it is? (Slice 10, D-103 to D-105). All data is synthetic.

Runs the same coverage and verdict rules with the moved dates in place of the promised ones.
Nothing is saved: the ERP owns purchase orders, and a new date arrives with the next import.
"""

import dataclasses
import datetime

from django.db import transaction

from shop import coverage, deviations, verdict
from shop.models import DeliveryUpdate, PurchaseOrderLine

LAST_DAY = datetime.timedelta(days=366)


class Invalid(ValueError):
    """A move that cannot be worked out. The message says what to change."""


@dataclasses.dataclass
class Change:
    job_number: str
    promised_ship_date: datetime.date
    before_ship_date: datetime.date | None
    after_ship_date: datetime.date | None
    before_verdict: str
    after_verdict: str


@dataclasses.dataclass
class Risk:
    reference: str
    promised_date: datetime.date
    first_late_date: datetime.date
    job_number: str
    promised_ship_date: datetime.date


def _first_late_arrival(job):
    """The day after the last arrival that still lets the job ship on time (spec rule 5)."""
    last = job.promised_ship_date
    while (
        coverage.add_working_days(coverage.next_working_day(last), job.production_days)
        > job.promised_ship_date
    ):
        last -= datetime.timedelta(days=1)
    return last + datetime.timedelta(days=1)


def _late(as_of, substitutions, moves):
    jobs = coverage.evaluate(as_of, substitutions, moves)
    return {job.job_number: job for job in jobs if job.status == coverage.Status.AT_RISK}


def risks(as_of):
    """The first late arrival for each delivery and job, fewest days to spare first.

    One trial per delivery is enough. Moving a delivery later never brings parts forward, so a job
    that is late when it arrives on the last day becomes late on its first late arrival date.
    """
    substitutions = deviations.approved()
    updates = DeliveryUpdate.latest_applied()
    found = []
    for line in PurchaseOrderLine.objects.filter(quantity_open__gt=0).order_by(
        "po_number", "line_number"
    ):
        update = updates.get(line.pk)
        if update and update.event == DeliveryUpdate.Event.ARRIVED:
            continue  # the parts are here, so they cannot be late (D-114)
        promised = update.date if update else line.promised_date  # supplier's latest (D-118)
        if promised is None:
            continue  # not confirmed: no date to be late against (D-133)
        earliest = max(promised, as_of)
        already = _late(as_of, substitutions, {line.pk: earliest})
        late = _late(as_of, substitutions, {line.pk: as_of + LAST_DAY})
        for job_number, job in late.items():
            if job_number not in already:
                first = _first_late_arrival(job)
                found.append(((first - earliest).days, Risk(
                    reference=coverage.reference(line),
                    promised_date=promised,
                    first_late_date=first,
                    job_number=job_number,
                    promised_ship_date=job.promised_ship_date,
                )))
    return [risk for _, risk in sorted(found, key=lambda pair: pair[0])]


def _by_line(moves, as_of):
    """{purchase-order line id: new date} from (reference, date) pairs."""
    open_lines = {
        coverage.reference(line): line.pk
        for line in PurchaseOrderLine.objects.filter(quantity_open__gt=0)
    }
    latest = as_of + LAST_DAY
    moved = {}
    for reference, date in moves:
        if reference not in open_lines:
            raise Invalid(f"No open purchase-order line matches {reference}.")
        if open_lines[reference] in moved:
            raise Invalid(f"{reference} is listed twice. Give it one date.")
        if not as_of <= date <= latest:
            raise Invalid(f"{reference}: choose a date from {as_of} to {latest}.")
        moved[open_lines[reference]] = date
    return moved


@transaction.atomic  # one import's records throughout (D-181)
def compare(moves, as_of):
    """Every job's coverage with the moves, and the jobs whose ship date or verdict changes."""
    moved = _by_line(moves, as_of)
    substitutions = deviations.approved()
    before = verdict.evaluate(as_of, substitutions)
    after = verdict.evaluate(as_of, substitutions, deliveries=moved)
    return coverage.evaluate(as_of, substitutions, moved), changed(before, after)


def changed(before, after):
    """The jobs whose ship date or verdict differs between two sets of verdicts (spec rule 3)."""
    return [
        Change(
            job_number=old.job_number,
            promised_ship_date=old.promised_ship_date,
            before_ship_date=old.ship_date,
            after_ship_date=new.ship_date,
            before_verdict=old.verdict,
            after_verdict=new.verdict,
        )
        for old, new in zip(before, after, strict=True)
        if (old.ship_date, old.verdict) != (new.ship_date, new.verdict)
    ]
