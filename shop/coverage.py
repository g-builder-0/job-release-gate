"""Supply coverage and dates (Slice 2). All data is synthetic.

Allocates stock, open purchase-order lines and pending receipts to every job's bill of materials
lines in allocation order, then works out each job's start and ship dates in working days.
The rules are numbered in docs/slices/slice-2_spec.md; decisions D-024 to D-035.
"""

import datetime
import math
from collections import defaultdict
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import NamedTuple

from django.conf import settings
from django.db.models import Case, Prefetch, When

from shop import deviations
from shop.models import (
    BomLine,
    Component,
    DeliveryUpdate,
    Job,
    PurchaseOrderLine,
    Receipt,
    RoutingStep,
    Stock,
)

ZERO = Decimal(0)


class Status:
    ON_TIME = "on_time"
    AT_RISK = "at_risk"
    NEEDS_REVIEW = "needs_review"
    SHORT = "short"


class LineStatus:
    COVERED = "covered"
    NEEDS_REVIEW = "needs_review"
    SHORT = "short"


class SourceKind:
    STOCK = "stock"
    PURCHASE_ORDER = "purchase_order"
    PENDING_RECEIPT = "pending_receipt"


@dataclass(frozen=True)
class Source:
    kind: str
    reference: str | None
    quantity: Decimal
    date: datetime.date | None
    requested_date: datetime.date | None = None  # purchase-order lines only (D-132)


@dataclass
class LineCoverage:
    line_number: int
    part: str
    quantity_required: Decimal
    sources: list[Source] = field(default_factory=list)
    short_quantity: Decimal = ZERO
    status: str = LineStatus.COVERED
    covered_date: datetime.date | None = None
    reasons: list[str] = field(default_factory=list)


@dataclass
class JobCoverage:
    job_number: str
    priority: int
    promised_ship_date: datetime.date
    status: str
    start_date: datetime.date | None
    production_days: int | None
    ship_date: datetime.date | None
    lines: list[LineCoverage]
    reasons: list[str]


class ShortJob(NamedTuple):
    job_number: str
    short_quantity: Decimal
    status: str  # open or released (D-154)


@dataclass
class Shortage:
    part: str
    total_short: Decimal
    lead_time_days: int
    # For buyers only: the as-of date plus the lead time in calendar days. An estimate, not a
    # promise; nothing gives a job a date from it (D-146, D-147).
    estimated_arrival: datetime.date
    most_urgent_priority: int
    jobs: list[ShortJob]
    counted: list[Source]  # purchase-order lines and pending receipts any job has claimed (D-155)


class UnknownJob(LookupError):
    pass


class NotOpen(LookupError):
    """The job is stored but is not open, so there is nothing to check (D-136, D-142)."""

    WHAT = {
        Job.Status.RELEASED: "is already on the floor",
        Job.Status.COMPLETE: "is complete",
        Job.Status.CANCELLED: "was cancelled",
    }

    def __init__(self, job_number, status):
        self.status = status
        super().__init__(
            f"{job_number} {self.WHAT[status]}, so there's nothing to check before release."
        )


def missing(job_number):
    """The error for a job that is not among the open jobs: unknown, or not open."""
    job = Job.objects.filter(job_number=job_number).first()
    return UnknownJob(job_number) if job is None else NotOpen(job_number, job.status)


def _plain(quantity):
    """2.000 -> 2, 2.500 -> 2.5, for messages."""
    return f"{quantity.normalize():f}"


def is_working_day(date):
    return date.weekday() < 5  # Monday to Friday; no holidays (D-026)


def next_working_day(date):
    while not is_working_day(date):
        date += datetime.timedelta(days=1)
    return date


def add_working_days(start, days):
    date = start
    for _ in range(days):
        date = next_working_day(date + datetime.timedelta(days=1))
    return date


def production_days(total_hours):
    return math.ceil(total_hours / Decimal(settings.SHOP_HOURS_PER_DAY))


def reference(po_line):
    return f"{po_line.po_number} line {po_line.line_number}"


class _Supply:
    """What is left to claim per part: stock, PO lines, then pending receipts (D-025, D-029)."""

    def __init__(self, deliveries):
        self.stock = {s.part_id: s.quantity_on_hand for s in Stock.objects.all()}
        self.po_lines = defaultdict(list)
        po_lines = list(PurchaseOrderLine.objects.filter(quantity_open__gt=0))
        updates = DeliveryUpdate.latest_applied()
        for line in po_lines:  # dates here are never saved (D-104, D-109)
            update = updates.get(line.pk)
            line.arrived = bool(update and update.event == DeliveryUpdate.Event.ARRIVED)
            line.date = update.date if update else line.promised_date  # None: unconfirmed
            if line.pk in deliveries:
                line.date = deliveries[line.pk]
                line.arrived = False
        # Confirmed lines first, by date; then unconfirmed ones, by requested date (D-131).
        for line in sorted(po_lines, key=lambda p: (
            p.date is None, p.date or p.requested_date, p.po_number, p.line_number
        )):
            self.po_lines[line.part_id].append([line, line.quantity_open])
        self.pending = defaultdict(list)
        pending = Receipt.objects.filter(verification=Receipt.Verification.PENDING)
        for receipt in pending.select_related("po_line").order_by(
            "received_date", "receipt_number"
        ):
            self.pending[receipt.po_line.part_id].append([receipt, receipt.quantity_received])

    def claim(self, bom_line, as_of):
        coverage = LineCoverage(
            line_number=bom_line.line_number,
            part=bom_line.part.part_number,
            quantity_required=bom_line.quantity_required,
        )
        needed = bom_line.quantity_required
        if bom_line.job.status == Job.Status.RELEASED:  # it already has these (D-150)
            needed -= bom_line.quantity_issued  # zero or less claims nothing
        part_id = bom_line.part_id

        taken = min(needed, self.stock.get(part_id, ZERO))
        if taken > 0:
            self.stock[part_id] -= taken
            needed -= taken
            coverage.sources.append(Source(SourceKind.STOCK, None, taken, as_of))

        for entry in self.po_lines[part_id]:
            if needed <= 0:
                break
            po_line, left = entry
            taken = min(needed, left)
            if taken <= 0:
                continue
            entry[1] -= taken
            needed -= taken
            coverage.sources.append(Source(
                SourceKind.PURCHASE_ORDER, reference(po_line), taken, po_line.date,
                po_line.requested_date,
            ))
            if po_line.date is None:  # no date confirmed by the supplier (D-129)
                coverage.reasons.append(
                    f"Needs {_plain(taken)} from {reference(po_line)}, which has no date "
                    "confirmed by the supplier (requested "
                    f"{po_line.requested_date.isoformat()})."
                )
            elif po_line.arrived:  # at the dock, not yet verified by receiving (D-124)
                coverage.reasons.append(
                    f"Needs {_plain(taken)} from {reference(po_line)}, which arrived on "
                    f"{po_line.date.isoformat()} and is waiting for receiving."
                )
            elif po_line.date < as_of:
                coverage.reasons.append(
                    f"{reference(po_line)} was promised for {po_line.date.isoformat()}, "
                    "which has passed. Confirm a new date with the supplier."
                )

        for entry in self.pending[part_id]:
            if needed <= 0:
                break
            receipt, left = entry
            taken = min(needed, left)
            if taken <= 0:
                continue
            entry[1] -= taken
            needed -= taken
            coverage.sources.append(
                Source(SourceKind.PENDING_RECEIPT, receipt.receipt_number, taken, None)
            )
            coverage.reasons.append(
                f"Needs {_plain(taken)} from receipt {receipt.receipt_number}, "
                "which is still waiting on verification."
            )

        if needed > 0:
            coverage.short_quantity = needed
            coverage.status = LineStatus.SHORT
            coverage.reasons.append(f"Short {_plain(needed)} of {coverage.part}.")
        elif coverage.reasons:
            coverage.status = LineStatus.NEEDS_REVIEW
        else:
            # No sources: a released job that has been issued everything.
            coverage.covered_date = max((s.date for s in coverage.sources), default=as_of)
        return coverage


def _jobs():
    """Jobs that claim parts: released ones first, then open ones, each in allocation order
    (D-025, D-136). Complete and cancelled jobs claim nothing."""
    claiming = Job.objects.filter(status__in=[Job.Status.RELEASED, Job.Status.OPEN])
    return claiming.order_by(
        Case(When(status=Job.Status.RELEASED, then=0), default=1),
        "priority", "promised_ship_date", "job_number",
    ).prefetch_related(
        Prefetch(
            "bomline_set",
            queryset=BomLine.objects.select_related("part").order_by("line_number"),
        ),
        Prefetch("routingstep_set", queryset=RoutingStep.objects.order_by("sequence")),
    )


def _cover(job, supply, as_of, substitutions):
    bom = [line for line in job.bomline_set.all() if line.revision == job.revision]
    deviations.apply(bom, substitutions)
    routing = [step for step in job.routingstep_set.all() if step.revision == job.revision]
    lines = [supply.claim(line, as_of) for line in bom]

    reasons = []
    if not bom:
        reasons.append(f"No bill of materials lines at revision {job.revision}.")
    if not routing:
        reasons.append(f"No routing at revision {job.revision}.")
    days = production_days(sum(step.hours for step in routing)) if routing else None

    start = ship = None
    statuses = {line.status for line in lines}
    if LineStatus.SHORT in statuses:
        status = Status.SHORT
    elif reasons or LineStatus.NEEDS_REVIEW in statuses:
        status = Status.NEEDS_REVIEW
    else:
        start = next_working_day(max(line.covered_date for line in lines))
        ship = add_working_days(start, days)
        status = Status.AT_RISK if ship > job.promised_ship_date else Status.ON_TIME

    return JobCoverage(
        job_number=job.job_number,
        priority=job.priority,
        promised_ship_date=job.promised_ship_date,
        status=status,
        start_date=start,
        production_days=days,
        ship_date=ship,
        lines=lines,
        reasons=reasons,
    )


def _evaluate_all(as_of, substitutions=None, deliveries=None):
    """(job, coverage) for every job that claims parts, released jobs first (D-136)."""
    substitutions = deviations.approved() if substitutions is None else substitutions
    supply = _Supply(deliveries or {})
    return [(job, _cover(job, supply, as_of, substitutions)) for job in _jobs()]


def evaluate(as_of, substitutions=None, deliveries=None):
    """Every open job's coverage, in allocation order (D-025); released jobs claim first
    (D-136). Approved substitutes take the place of the original parts, or those of the given
    overlay (D-053). A supplier's latest delivery update
    replaces the ERP promised date (D-109), and deliveries gives some purchase-order lines, by id,
    another date on top (D-104)."""
    covered = _evaluate_all(as_of, substitutions, deliveries)
    return [result for job, result in covered if job.status == Job.Status.OPEN]


def job_coverage(job_number, as_of):
    """One job's coverage. Every job ahead of it claims first, so the whole order is evaluated."""
    for result in evaluate(as_of):
        if result.job_number == job_number:
            return result
    raise missing(job_number)


def _counted(lines):
    """What the lines claim from purchase orders and pending receipts, one entry for each."""
    found = {}
    for source in (s for line in lines for s in line.sources if s.kind != SourceKind.STOCK):
        key = (source.kind, source.reference)
        so_far = found[key].quantity if key in found else ZERO
        found[key] = replace(source, quantity=so_far + source.quantity)
    return list(found.values())


def shortages(as_of):
    """One entry per part that a released or open job is short of (D-154). Parts that a released
    job is short of come first, then the most urgent priority (D-034, D-155)."""
    lines_by_part = defaultdict(list)
    by_part = defaultdict(list)
    for job, result in _evaluate_all(as_of):
        short = defaultdict(lambda: ZERO)
        for line in result.lines:
            lines_by_part[line.part].append(line)
            short[line.part] += line.short_quantity
        for part, quantity in short.items():
            if quantity > 0:
                by_part[part].append((job, quantity))
    lead_times = dict(
        # A substitute can be short after the ERP drops it from its files (D-191).
        Component.all_records.filter(part_number__in=by_part).values_list(
            "part_number", "lead_time_days"
        )
    )

    def order(part):
        jobs = [job for job, _ in by_part[part]]
        on_the_floor = any(job.status == Job.Status.RELEASED for job in jobs)
        return not on_the_floor, min(job.priority for job in jobs), part

    return [
        Shortage(
            part=part,
            total_short=sum((quantity for _, quantity in by_part[part]), ZERO),
            lead_time_days=lead_times[part],
            estimated_arrival=as_of + datetime.timedelta(days=lead_times[part]),
            most_urgent_priority=min(job.priority for job, _ in by_part[part]),
            jobs=[ShortJob(job.job_number, qty, job.status) for job, qty in by_part[part]],
            counted=_counted(lines_by_part[part]),
        )
        for part in sorted(by_part, key=order)
    ]
