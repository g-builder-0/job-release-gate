"""Supply coverage and dates (Slice 2). All data is synthetic.

Allocates stock, open purchase-order lines and pending receipts to every job's bill of materials
lines in allocation order. Each job's start and ship dates then come from the schedule, which
gives jobs their time at the work centers in the same order (Slice 22).
The rules are numbered in docs/slices/slice-2_spec.md and slice-22_spec.md.
"""

import datetime
from collections import defaultdict
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import NamedTuple

from django.db.models import Case, Prefetch, When

from shop import deviations, schedule
from shop.capacity import Calendar, is_weekend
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
    parts_date: datetime.date | None  # when every part can be used
    start_date: datetime.date | None  # the first day of work
    production_days: int | None  # days on which the job is worked on
    ship_date: datetime.date | None
    lines: list[LineCoverage]
    steps: list[schedule.StepDates]
    reasons: list[str]

    def waits_at(self):
        """The work centers where the job waits for others, each named once."""
        return list(dict.fromkeys(step.work_center for step in self.steps if step.waits))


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


def _next_weekday(date):
    """Jobs ship, and deliveries are verified, Monday to Friday, even around a working Saturday
    (D-026, D-222)."""
    date += datetime.timedelta(days=1)
    while is_weekend(date):
        date += datetime.timedelta(days=1)
    return date


def _usable(source):
    """The first day a job can use these parts. Receiving normally verifies a delivery on the
    working day after it arrives (D-221); stock is already verified."""
    if source.kind == SourceKind.PURCHASE_ORDER:
        return _next_weekday(source.date)
    return source.date


def reference(po_line):
    return f"{po_line.po_number} line {po_line.line_number}"


class Records:
    """Every record coverage reads, so that one answer can evaluate many trial dates (whatif.py)
    without reading them again."""

    def __init__(self, as_of):
        self.jobs = list(_jobs())
        self.stock = {s.part_id: s.quantity_on_hand for s in Stock.objects.all()}
        self.po_lines = list(PurchaseOrderLine.objects.filter(quantity_open__gt=0))
        self.updates = DeliveryUpdate.latest_applied()
        self.pending = list(
            Receipt.objects.filter(verification=Receipt.Verification.PENDING)
            .select_related("po_line").order_by("received_date", "receipt_number")
        )
        self.calendar = Calendar.load()
        self.progress = schedule.progress(as_of)


class _Supply:
    """What is left to claim per part: stock, PO lines, then pending receipts (D-025, D-029)."""

    def __init__(self, records, deliveries):
        self.stock = dict(records.stock)
        self.po_lines = defaultdict(list)
        po_lines, updates = records.po_lines, records.updates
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
        for receipt in records.pending:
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
            coverage.covered_date = max(map(_usable, coverage.sources), default=as_of)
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
    lines = [supply.claim(line, as_of) for line in bom]

    reasons = []
    if not bom:
        reasons.append(f"No bill of materials lines at revision {job.revision}.")
    if not _routing(job):
        reasons.append(f"No routing at revision {job.revision}.")
    statuses = {line.status for line in lines}
    status, parts_date = Status.NEEDS_REVIEW, None
    if LineStatus.SHORT in statuses:
        status = Status.SHORT
    elif bom and LineStatus.NEEDS_REVIEW not in statuses:
        parts_date = max(line.covered_date for line in lines)
    return JobCoverage(
        job_number=job.job_number,
        priority=job.priority,
        promised_ship_date=job.promised_ship_date,
        status=status,
        parts_date=parts_date,
        start_date=None,
        production_days=None,
        ship_date=None,
        lines=lines,
        steps=[],
        reasons=reasons,
    )


def _routing(job):
    return [step for step in job.routingstep_set.all() if step.revision == job.revision]


def _add_dates(result, steps, reasons):
    """Date a job from its steps. Without them its status stays as it is: short or in review."""
    result.reasons += reasons
    if not steps:
        return
    days = {day for step in steps for day in step.days}
    result.steps = steps
    result.start_date, result.production_days = min(days), len(days)
    result.ship_date = _next_weekday(max(days))
    late = result.ship_date > result.promised_ship_date
    result.status = Status.AT_RISK if late else Status.ON_TIME


def _evaluate_all(as_of, substitutions=None, deliveries=None, records=None, unfixed=None):
    """(job, coverage) for every job that claims parts, released jobs first (D-136)."""
    from shop import compliance  # it reads this module's results, so it is imported late

    substitutions = deviations.approved() if substitutions is None else substitutions
    unfixed = compliance.unfixed(substitutions) if unfixed is None else unfixed
    records = records or Records(as_of)
    supply = _Supply(records, deliveries or {})
    covered = [(job, _cover(job, supply, as_of, substitutions)) for job in records.jobs]
    planned = schedule.plan(as_of, [
        (job.job_number, _routing(job), result.parts_date)
        for job, result in covered
    ], records.calendar, records.progress, unfixed)
    for job, result in covered:
        _add_dates(result, *planned[job.job_number])
    return covered


def evaluate(as_of, substitutions=None, deliveries=None, records=None, unfixed=None):
    """Every open job's coverage, in allocation order (D-025); released jobs claim first
    (D-136). Approved substitutes take the place of the original parts, or those of the given
    overlay (D-053). A supplier's latest delivery update
    replaces the ERP promised date (D-109), and deliveries gives some purchase-order lines, by id,
    another date on top (D-104). records can be passed back in for the same substitutions.
    unfixed names the jobs with an unfixed compliance problem, if the caller already knows."""
    covered = _evaluate_all(as_of, substitutions, deliveries, records, unfixed)
    return [result for job, result in covered if job.status == Job.Status.OPEN]


def work_on(day):
    """The work planned for released jobs on that day, in the order it starts: (job number, step
    number, hours)."""
    found = [
        (start, job.job_number, step.sequence, end - start)
        for job, result in _evaluate_all(day) if job.status == Job.Status.RELEASED
        for step in result.steps
        for date, start, end in step.spans if date == day
    ]
    return [(number, sequence, hours) for _, number, sequence, hours in sorted(found)]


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
