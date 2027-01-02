"""Slice 26, examples 1 to 4: the tool's verdicts against what happens in the simulated shop.
Expected values come from docs/slices/slice-26_spec.md. All data is synthetic."""

import datetime
from decimal import Decimal

import pytest

from shop import coverage, verdict
from shop.importers import import_folder
from simulated_erp.erp import Problems
from simulated_erp.shop_days import run
from tests.simulation_data import erp_with, jan

pytestmark = pytest.mark.django_db
PO_303 = ("PO-303", 1)


def until(erp, folder, last):
    """Run up to and including this day. {day: what happened}"""
    days = {}
    for found in run(erp, folder, 30):
        days[found.day] = found
        if found.day == last:
            return days


def worked(days, job):
    return [day.day for day, found in days.items() if job in [name for name, _ in found.worked]]


def event(days, kind, job):
    return [day.day for day, found in days.items() if job in getattr(found, kind)]


def ships(days, job):
    """The next weekday after the day it was completed."""
    done, = event(days, "completed", job)
    return coverage._next_weekday(jan(done)).day


def said(days, job, day):
    found = days[jan(day)].verdicts[job]
    return found.verdict, found.ship_date


def test_example_1_from_delivery_to_completion(tmp_path):
    erp = erp_with("J-218")
    days = until(erp, tmp_path, jan(14))
    assert {said(days, "J-218", day) for day in (4, 14)} == {("ready", jan(25))}
    assert erp.on_hand("BB-25") == 0

    until(erp, tmp_path, jan(15))
    assert erp.on_hand("BB-25") == 0
    assert erp.rows("receipts")[-1]["verification"] == "pending"
    import_folder(tmp_path)
    that_evening = verdict.job_verdict("J-218", jan(15))  # it plans on PO-304 instead (D-029)
    assert (that_evening.verdict, that_evening.ship_date) == ("at_risk", datetime.date(2027, 2, 8))

    days = until(erp, tmp_path, jan(18))
    assert said(days, "J-218", 18) == ("ready", jan(25))
    assert days[jan(18)].released == ["J-218"]
    assert erp.on_hand("BB-25") == 1  # 2 arrived and 1 was issued
    import_folder(tmp_path)
    assert verdict.evaluate(jan(18)) == []

    days |= until(erp, tmp_path, jan(22))
    assert worked(days, "J-218") == [18, 19, 20, 21, 22]
    assert ships(days, "J-218") == 25
    assert erp.status("J-218") == "complete"
    import_folder(tmp_path)
    assert verdict.evaluate(jan(22)) == []


@pytest.mark.parametrize(("problems", "released", "on", "shipped"), [
    (Problems(deliveries={PO_303: [(jan(19), 2)]}), 20, [20, 21, 22, 25, 26], 27),
    (Problems(deliveries={PO_303: [(jan(16), 2)]}), 18, [18, 19, 20, 21, 22], 25),
    (Problems(verified_same_day={PO_303}), 15, [15, 18, 19, 20, 21], 22),
    (Problems(deliveries={PO_303: [(jan(15), 2)]}, verified_same_day={PO_303}),
     15, [15, 18, 19, 20, 21], 22),
    (Problems(extra_hours={("J-218", 20): 8}), 18, [18, 19, 20, 21, 22, 25], 26),
], ids=[
    "late delivery", "Saturday delivery", "verified the same day",
    "verified the same day, with its date named", "slow step",
])
def test_example_2_one_named_problem(tmp_path, problems, released, on, shipped):
    days = until(erp_with("J-218", problems=problems), tmp_path, jan(27))
    assert event(days, "released", "J-218") == [released]
    assert worked(days, "J-218") == on
    assert ships(days, "J-218") == shipped
    if released == 20:
        assert [said(days, "J-218", day)[0] for day in (18, 19)] == ["needs_review"] * 2


def test_example_2_the_slow_step_gets_one_more_day(tmp_path):
    problems = Problems(extra_hours={("J-218", 20): 8})
    erp = erp_with("J-218", problems=problems)
    days = until(erp, tmp_path, jan(25))
    on = {day.day: [step for _, step in found.worked] for day, found in days.items()}
    assert (on[21], on[22], on[25]) == ([20], [20], [30])
    assert erp.hours_worked("J-218", 20) == Decimal(24)


def test_example_3_a_delivery_in_two_parts(tmp_path):
    problems = Problems(deliveries={PO_303: [(jan(15), 1), (jan(19), 1)]})
    days = until(erp_with("J-218", "J-224", problems=problems), tmp_path, jan(27))
    assert worked(days, "J-218") == [18, 19, 20, 21, 22]
    assert ships(days, "J-218") == 25
    assert [said(days, "J-224", day)[0] for day in (18, 19, 20)] == [
        "needs_review", "needs_review", "ready"]
    assert worked(days, "J-224") == [20, 21, 22, 25, 26]
    assert ships(days, "J-224") == 27


def test_a_job_the_tool_says_is_blocked_is_not_released(tmp_path):
    """J-104 has all its parts, but a compliance rule fails."""
    days = until(erp_with("J-104"), tmp_path, jan(5))
    assert said(days, "J-104", 5)[0] == "blocked"
    assert [found.released for found in days.values()] == [[], []]


def test_example_4_a_job_released_by_mistake(tmp_path):
    problems = Problems(
        released_by_mistake={"J-121": jan(6)}, deliveries={("PO-121", 1): [(jan(11), 1)]}
    )
    erp = erp_with("J-121", problems=problems)
    days = until(erp, tmp_path, jan(11))
    assert said(days, "J-121", 6)[0] == "needs_review"
    assert event(days, "released", "J-121") == [6]
    assert worked(days, "J-121") == []
    assert erp.still_to_issue("J-121") == {"PS-21": 1}
    days |= until(erp, tmp_path, jan(14))
    assert worked(days, "J-121") == [12, 13, 14]
    assert event(days, "completed", "J-121") == [14]
