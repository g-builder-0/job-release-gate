"""Runs the simulated ERP and the Release Gate tool together, one day at a time (Slice 26).

This is the only place where the two meet. Each day the ERP exports its files, the tool imports
them, and the ERP acts on what the tool says, in place of the people who would. All data is
synthetic.
"""

import datetime
from dataclasses import dataclass, field

from shop import coverage, verdict
from shop.importers import import_folder
from simulated_erp.erp import DAY

MAY_RELEASE = (verdict.Verdict.READY, verdict.Verdict.READY_WITH_DEVIATIONS)


@dataclass
class ShopDay:
    """What the tool said that morning, and what happened in the shop."""

    day: datetime.date
    verdicts: dict  # {job number: the tool's verdict that morning, before any release}
    released: list = field(default_factory=list)
    worked: list = field(default_factory=list)  # (job number, step number)
    completed: list = field(default_factory=list)


def _tell_the_tool(erp, folder):
    erp.write(folder)
    import_folder(folder)


def run_day(erp, folder, day):
    """One day in the shop. Returns what happened, or None if the shop is closed."""
    if not erp.open_on(day):
        return None
    erp.start_day(day)
    _tell_the_tool(erp, folder)
    starts = {job.job_number: job.start_date for job in coverage.evaluate(day)}
    found = ShopDay(day, {v.job_number: v for v in verdict.evaluate(day)})
    for job_number, said in found.verdicts.items():
        its_turn = said.verdict in MAY_RELEASE and starts[job_number] == day
        if its_turn or erp.problems.released_by_mistake.get(job_number) == day:
            erp.release(job_number)
            found.released.append(job_number)
    if found.released:
        _tell_the_tool(erp, folder)
    for job_number, sequence, hours in coverage.work_on(day):
        erp.work(job_number, sequence, hours, day)
        found.worked.append((job_number, sequence))
        if erp.status(job_number) == "complete":
            found.completed.append(job_number)
    erp.end_day(day)
    _tell_the_tool(erp, folder)
    return found


def run(erp, folder, until):
    """Every open day after the ERP's last one, up to and including until."""
    days, day = [], erp.last_day + DAY
    while day <= until:
        if found := run_day(erp, folder, day):
            days.append(found)
        day += DAY
    return days
