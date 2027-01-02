"""Work-center capacity: how many people, for how many hours, on which days (Slice 22, D-161,
D-162, D-171). The ERP owns the numbers. All data is synthetic."""

import datetime
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from shop.models import Capacity

DAY = datetime.timedelta(days=1)


def is_weekend(date):
    return date.weekday() >= 5


@dataclass(frozen=True)
class Period:
    """One row of the capacity file. It covers Monday to Friday, and a weekend day only if all of
    its dates are on a weekend (D-201)."""

    work_center: str
    first_day: datetime.date
    last_day: datetime.date | None  # None: until further notice
    people: int
    hours_per_person: Decimal

    def _weekend_only(self):
        if self.last_day is None or (self.last_day - self.first_day).days > 1:
            return False
        return is_weekend(self.first_day) and is_weekend(self.last_day)

    def covers(self, date):
        if date < self.first_day or (self.last_day is not None and date > self.last_day):
            return False
        return not is_weekend(date) or self._weekend_only()

    def shared_day(self, other):
        """The first day both rows cover, or None. Both must have a last day."""
        day = max(self.first_day, other.first_day)
        last = min(self.last_day, other.last_day, day + 7 * DAY)  # a week holds every weekday
        while day <= last:
            if self.covers(day) and other.covers(day):
                return day
            day += DAY
        return None


class Calendar:
    """Each work center's people and hours on any day."""

    def __init__(self, periods):
        self._exceptions = defaultdict(list)
        self._standing = defaultdict(list)
        for period in periods:
            kind = self._standing if period.last_day is None else self._exceptions
            kind[period.work_center].append(period)
        for rows in self._standing.values():
            rows.sort(key=lambda period: period.first_day, reverse=True)
        self._days = {}

    @classmethod
    def load(cls):
        fields = ("work_center", "first_day", "last_day", "people", "hours_per_person")
        return cls(Period(*row) for row in Capacity.objects.values_list(*fields))

    def work_centers(self):
        return sorted({*self._standing, *self._exceptions})

    def first_day(self, work_center):
        """The first day with any capacity recorded."""
        rows = [*self._standing[work_center], *self._exceptions[work_center]]
        return min((row.first_day for row in rows), default=None)

    def on(self, work_center, date):
        """(people, hours each works) that day; no people means it is closed."""
        key = work_center, date
        if key not in self._days:
            rows = [*self._exceptions.get(work_center, ()), *self._standing.get(work_center, ())]
            row = next((row for row in rows if row.covers(date)), None)
            self._days[key] = (row.people, row.hours_per_person) if row else (0, Decimal(0))
        return self._days[key]

    def is_open(self, work_center, date):
        return self.on(work_center, date)[0] > 0
