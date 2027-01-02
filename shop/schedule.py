"""When each job's work gets done, given each work center's people and hours (Slice 22).

Jobs take their time in the order they get parts, and each step takes the earliest time that fits
(D-169). One person works on a step at a time (D-161), and a step that has started runs to its end
(D-170). Worked out on request and not stored. All data is synthetic.

A moment is (date, hours since the work center opened that day).
"""

import datetime
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from shop.capacity import DAY, Calendar
from shop.models import AddedDays, HoursWorked, Job, RoutingStep

ZERO = Decimal(0)
# How far ahead to look for time before giving up, so a closed work center cannot loop forever.
FURTHEST = datetime.timedelta(days=5 * 365)


class NoTime(Exception):
    """A work center can never do the step. The message is the reason to show."""


@dataclass
class Progress:
    """What the ERP and the production supervisor say about one step of a released job."""

    hours_worked: Decimal = ZERO  # up to the day before the as-of date (D-203)
    started: bool = False
    finished: bool = False
    added: AddedDays | None = None

    def ran_over(self, step):
        return self.started and not self.finished and self.hours_worked >= step.hours


@dataclass
class StepDates:
    sequence: int
    work_center: str
    hours: Decimal  # still to do
    spans: list[tuple]  # when it is worked on: (date, from hour, to hour)
    waits: bool  # for other jobs at the work center

    @property
    def days(self):
        return [date for date, _, _ in self.spans]

    @property
    def first_day(self):
        return self.days[0]

    @property
    def last_day(self):
        return self.days[-1]


def progress(as_of):
    """{routing step id: its Progress}, for the steps of released jobs with hours reported by the
    as-of date."""
    on_floor = {"step__job__status": Job.Status.RELEASED, "step__job__in_last_import": True}
    found = defaultdict(Progress)
    days = HoursWorked.objects.filter(work_date__lte=as_of, **on_floor).order_by("work_date")
    added = AddedDays.objects.filter(from_date__lte=as_of, **on_floor).select_related("set_by")
    for day in days:
        if not day.hours_worked and not day.step_finished:
            continue  # a cancelled day
        state = found[day.step_id]
        state.started = True
        state.finished = day.step_finished  # work after a finish means it was reopened
        if day.work_date < as_of:
            state.hours_worked += day.hours_worked
    for record in added.order_by("pk"):
        found[record.step_id].added = record
    return found


def added_days_left(calendar, step, state, as_of):
    """What is left of the working days the production supervisor set (D-167)."""
    if state.added is None:
        return 0
    day, used = state.added.from_date, 0
    while day < as_of and used < state.added.days:
        used += calendar.is_open(step.work_center, day)
        day += DAY
    return state.added.days - used


def days_left(calendar, step, state, as_of):
    """Working days still expected for a step that has run over: the supervisor's, or one
    (D-166)."""
    return max(added_days_left(calendar, step, state, as_of), 1)


class Floor:
    """The shop's work centers, filling up as jobs take their time."""

    def __init__(self, as_of, calendar):
        self.as_of = as_of
        self.calendar = calendar
        self._taken = defaultdict(list)  # (work center, date): [(from, to)]
        self.log = []  # each of those, in the order they were taken

    def hours_left(self, step, state):
        if state is None:
            return step.hours
        if state.finished:
            return ZERO
        if not state.ran_over(step):
            return step.hours - state.hours_worked
        days, day, hours = days_left(self.calendar, step, state, self.as_of), self.as_of, ZERO
        while days and day < self.as_of + FURTHEST:
            if self.calendar.is_open(step.work_center, day):
                hours += self.calendar.on(step.work_center, day)[1]
                days -= 1
            day += DAY
        return hours

    def undo(self, mark):
        """Give back everything taken since len(self.log) was mark."""
        for key, span in self.log[mark:]:
            self._taken[key].remove(span)
        del self.log[mark:]

    def _full_until(self, work_center, date, people, start, end):
        """The first moment from start to end when everyone is busy, as (from, until), or None."""
        taken = self._taken[work_center, date]
        for moment in sorted({start, *(s for s, _ in taken if start < s < end)}):
            busy = [e for s, e in taken if s <= moment < e]
            if len(busy) >= people:
                return min(busy)
        return None

    def _opening(self, work_center, ready):
        """The first moment from ready on when the work center is open."""
        date, hour = ready
        while date < self.as_of + FURTHEST:
            people, hours = self.calendar.on(work_center, date)
            if people and hour < hours:
                return date, hour
            date, hour = date + DAY, ZERO
        raise NoTime(
            f"{work_center} has no time for this job in the next 5 years. Check its people and "
            "hours in the ERP."
        )

    def fit(self, work_center, hours, ready):
        """The earliest unbroken run of this many hours from ready on, as [(date, from, to)].
        Nights and closed days do not break a run; another job does."""
        start = self._opening(work_center, ready)
        while True:
            run, (date, hour), left = [], start, hours
            while left > 0:
                date, hour = self._opening(work_center, (date, hour))
                people, open_hours = self.calendar.on(work_center, date)
                end = min(open_hours, hour + left)
                if free_again := self._full_until(work_center, date, people, hour, end):
                    start = self._opening(work_center, (date, free_again))
                    break
                run.append((date, hour, end))
                left -= end - hour
                date, hour = date, end
            else:
                return run

    def take(self, step, hours, ready):
        """Give a step its time. Returns its dates and the moment it ends."""
        run = self.fit(step.work_center, hours, ready)
        for date, start, end in run:
            self._taken[step.work_center, date].append((start, end))
            self.log.append(((step.work_center, date), (start, end)))
        (first_day, start, _), (last_day, _, end) = run[0], run[-1]
        waits = (first_day, start) > self._opening(step.work_center, ready)
        return StepDates(step.sequence, step.work_center, hours, run, waits), (last_day, end)


def unknown_work_centers(routing, calendar):
    """Why a job can have no date: work centers in its routing with no capacity (D-164)."""
    known = set(calendar.work_centers())
    return [
        f"No capacity is recorded for {name}, so this job has no earliest ship date. Add the "
        "work center's people and hours in the ERP."
        for name in dict.fromkeys(step.work_center for step in routing)
        if name not in known
    ]


def plan(as_of, jobs, calendar, states, unfixed=frozenset()):
    """{job number: (its steps' dates, reasons it has no date)}. jobs: (job number, routing,
    the day its parts can be used or None), in allocation order. states: progress(as_of).

    A step that has started carries on first, whoever else is waiting (D-170). Apart from that, a
    job with no parts date takes no time (D-202). Nor does a job in unfixed, whose compliance
    problem nobody has fixed: its dates say when it would be done if it were fixed today (D-224).
    """
    floor = Floor(as_of, calendar)
    today = (as_of, ZERO)
    started = {}
    for _, routing, _ in jobs:
        for step in routing:
            state = states.get(step.pk)
            if state and state.started and not state.finished:
                try:
                    started[step.pk] = floor.take(step, floor.hours_left(step, state), today)
                except NoTime:
                    pass  # said below, for the job itself

    planned = {}
    for job_number, routing, parts_date in jobs:
        reasons = unknown_work_centers(routing, calendar)
        planned[job_number] = [], reasons
        if parts_date is None or reasons or not routing:
            continue
        mark, ready, steps = len(floor.log), (parts_date, ZERO), []
        try:
            for step in routing:
                if step.pk in started:
                    dates, end = started[step.pk]
                else:
                    hours = floor.hours_left(step, states.get(step.pk))
                    if not hours:
                        continue
                    dates, end = floor.take(step, hours, ready)
                steps.append(dates)
                ready = max(ready, end)
        except NoTime as exc:
            floor.undo(mark)
            reasons.append(str(exc))
            continue
        planned[job_number] = steps, reasons
        if job_number in unfixed:
            floor.undo(mark)
    return planned


@dataclass
class RunningOver:
    """A step of a released job that has used all its routing hours and is not finished."""

    step: RoutingStep
    hours_worked: Decimal
    days_left: int
    added: AddedDays | None  # while it still counts


def running_over(as_of, calendar=None):
    """Every such step, most urgent job first (D-166)."""
    calendar = calendar or Calendar.load()
    states = progress(as_of)
    steps = RoutingStep.objects.filter(pk__in=states).select_related("job").order_by(
        "job__priority", "job__promised_ship_date", "job__job_number", "sequence"
    )
    found = []
    for step in steps:
        state = states[step.pk]
        if step.revision == step.job.revision and state.ran_over(step):
            left = added_days_left(calendar, step, state, as_of)
            found.append(RunningOver(
                step, state.hours_worked, max(left, 1), state.added if left else None
            ))
    return found
