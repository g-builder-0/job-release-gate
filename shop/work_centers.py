"""Are the capacity numbers still right? (Slice 22, D-160, D-172). All data is synthetic.

For each work center, over the last 4 weeks: planned against real hours on the steps that were
finished, and the hours people were available against the hours worked. The tool only warns; a
person changes the numbers in the ERP.
"""

import datetime
from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

from django.conf import settings

from shop import schedule
from shop.capacity import DAY, Calendar
from shop.models import HoursWorked, Job, RoutingStep

ZERO = Decimal(0)


@dataclass
class Check:
    expected: Decimal
    worked: Decimal
    percent: Decimal | None  # None if nothing was expected
    warning: str | None


@dataclass
class WorkCenter:
    name: str
    people: int | None  # None: no capacity recorded
    hours_per_person: Decimal | None
    routing_check: Check | None
    capacity_check: Check | None


def _plain(number):
    """112.00 -> 112, 7.50 -> 7.5."""
    return f"{number.normalize():f}"


def _off(expected, worked):
    """How far worked is from expected, in percent, and its size rounded down for a sentence."""
    exact = (worked - expected) / expected * 100
    return exact, _plain(abs(exact).quantize(Decimal("0.1"), ROUND_DOWN))


def _routing_check(planned, worked):
    if not planned:
        return None
    exact, size = _off(planned, worked)
    warning = None
    if abs(exact) >= settings.ROUTING_CHECK_PERCENT:
        warning = (
            f"Steps finished in the last 4 weeks took {size}% {'more' if exact > 0 else 'fewer'} "
            f"hours than planned ({_plain(worked)} against {_plain(planned)}). Check the routing "
            "hours."
        )
    return Check(planned, worked, exact.quantize(Decimal("0.1"), ROUND_DOWN), warning)


def _capacity_check(available, worked):
    too_low = "The people or hours in the ERP may be too low."
    if not available:
        warning = (
            f"{_plain(worked)} hours were worked in the last 4 weeks, but the ERP says nobody was "
            f"available. {too_low}"
        )
        return Check(available, worked, None, warning if worked else None)
    exact, size = _off(available, worked)
    warning = None
    if abs(exact) >= settings.CAPACITY_CHECK_PERCENT:
        cause = (
            too_low if exact > 0
            else "A quiet month or a wrong number in the ERP could be the cause."
        )
        warning = (
            f"{size}% {'more' if exact > 0 else 'fewer'} hours were worked than were available in "
            f"the last 4 weeks ({_plain(worked)} against {_plain(available)}). {cause}"
        )
    return Check(available, worked, exact.quantize(Decimal("0.1"), ROUND_DOWN), warning)


def _finished_steps(as_of, first):
    """{work center: [planned hours, real hours]} for steps finished in the 4 weeks, including
    those of jobs the ERP no longer sends."""
    days = defaultdict(list)
    for day in HoursWorked.objects.filter(work_date__lt=as_of).order_by("work_date"):
        if day.hours_worked or day.step_finished:
            days[day.step_id].append(day)
    finished = {
        step: sum(day.hours_worked for day in worked)
        for step, worked in days.items()
        if worked[-1].step_finished and worked[-1].work_date >= first
    }
    totals = defaultdict(lambda: [ZERO, ZERO])
    for step in RoutingStep.all_records.filter(pk__in=finished):
        totals[step.work_center][0] += step.hours
        totals[step.work_center][1] += finished[step.pk]
    return totals


def work_centers(as_of):
    """Every work center with capacity or with work to do, by name."""
    calendar = Calendar.load()
    first = as_of - datetime.timedelta(days=settings.CAPACITY_CHECK_DAYS)
    finished = _finished_steps(as_of, first)
    worked = defaultdict(list)
    for name, date, hours in HoursWorked.objects.filter(
        work_date__gte=first, work_date__lt=as_of
    ).values_list("step__work_center", "work_date", "hours_worked"):
        worked[name].append((date, hours))

    known = set(calendar.work_centers())
    in_use = RoutingStep.objects.filter(
        job__status__in=[Job.Status.OPEN, Job.Status.RELEASED], job__in_last_import=True
    ).values_list("work_center", flat=True)
    rows = []
    for name in sorted(known | set(in_use)):
        routing_check = _routing_check(*finished[name])
        if name not in known:
            rows.append(WorkCenter(name, None, None, routing_check, None))
            continue
        # Hours from before the ERP sent any capacity have nothing to be compared with.
        day = start = max(first, calendar.first_day(name))
        available = ZERO
        while day < as_of:
            people, hours = calendar.on(name, day)
            available += people * hours
            day += DAY
        total = sum((hours for date, hours in worked[name] if date >= start), ZERO)
        check = _capacity_check(available, total) if start < as_of else None
        rows.append(WorkCenter(name, *calendar.on(name, as_of), routing_check, check))
    return rows, schedule.running_over(as_of, calendar)
