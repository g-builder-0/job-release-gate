"""Slice 22 cases 1 to 12: ship dates that allow for limited capacity. Examples 1 to 5 are the ones
Graham approved in docs/slices/slice-22_spec.md (D-204). All data is synthetic."""

import datetime
from decimal import Decimal

import pytest

from accounts.models import User
from shop import coverage
from shop.capacity import DAY, is_weekend
from shop.models import AddedDays, HoursWorked, RoutingStep
from tests.coverage_data import AS_OF, capacity, day, job, part, po_line

pytestmark = pytest.mark.django_db

FAR = datetime.date(2027, 6, 1)


@pytest.fixture
def stocked():
    return part("P-1", stock=1000)


def wiring(number, priority, hours, component, promised=FAR, **more):
    return job(number, priority, promised, [(component, 1)], hours=[("Wiring", hours)], **more)


def usable_from(number, date):
    """A part that can be used from this date: in stock, or delivered the working day before
    (Slice 27)."""
    if date <= AS_OF:
        return part(f"P-{number}", stock=1)
    component = part(f"P-{number}")
    delivered = date - DAY
    while is_weekend(delivered):
        delivered -= DAY
    po_line(f"PO-{number}", component, 1, delivered)
    return component


def results(as_of=AS_OF):
    return {result.job_number: result for result in coverage.evaluate(as_of)}


def ships(as_of=AS_OF):
    return {number: result.ship_date for number, result in results(as_of).items()}


def days(result):
    return [[date.day for date in step.days] for step in result.steps]


def worked(record, date, hours, finished=False, sequence=10):
    return HoursWorked.objects.create(
        step=RoutingStep.objects.get(job=record, sequence=sequence), work_date=date,
        hours_worked=Decimal(hours), step_finished=finished,
    )


def added(record, count, from_date, sequence=10):
    user, _ = User.objects.get_or_create(username="supervisor")
    return AddedDays.objects.create(
        step=RoutingStep.objects.get(job=record, sequence=sequence), days=count,
        from_date=from_date, reason="Synthetic reason", set_by=user,
    )


def test_example_1_waiting_for_a_turn(stocked):
    capacity("Wiring", 1)
    wiring("J-1", 1, 16, stocked)
    wiring("J-2", 2, 16, stocked, promised=day(7))
    found = results()
    assert ships() == {"J-1": day(6), "J-2": day(8)}
    assert days(found["J-1"]) == [[4, 5]]
    assert days(found["J-2"]) == [[6, 7]]
    assert (found["J-1"].waits_at(), found["J-2"].waits_at()) == ([], ["Wiring"])
    assert found["J-2"].status == "at_risk"
    assert found["J-2"].promised_ship_date == day(7)


def test_example_1_with_two_people(stocked):
    capacity("Wiring", 2)
    wiring("J-1", 1, 16, stocked)
    wiring("J-2", 2, 16, stocked, promised=day(7))
    assert ships() == {"J-1": day(6), "J-2": day(6)}
    assert results()["J-2"].status == "on_time"


def test_example_2_filling_a_gap(stocked):
    capacity("Wiring", 1)
    wiring("J-1", 1, 16, usable_from("LATE", day(6)))
    wiring("J-2", 2, 24, stocked)
    wiring("J-3", 3, 8, stocked)
    assert ships() == {"J-1": day(8), "J-2": day(13), "J-3": day(5)}
    found = results()
    assert days(found["J-2"]) == [[8, 11, 12]]
    assert days(found["J-3"]) == [[4]]


def test_example_3_steps_that_share_a_day(stocked):
    for name in ("Panel layout", "Wiring", "Test"):
        capacity(name, 1)
    job("J-1", 1, FAR, [(stocked, 1)],
        hours=[("Panel layout", 4), ("Wiring", 12), ("Test", 4)])
    wiring("J-2", 2, 4, stocked)
    assert ships() == {"J-1": day(7), "J-2": day(5)}
    found = results()
    assert days(found["J-1"]) == [[4], [4, 5], [6]]
    assert days(found["J-2"]) == [[4]]
    assert found["J-1"].production_days == 3


@pytest.mark.parametrize(("parts_here", "change", "expected_days", "ship"), [
    (4, None, [4, 5, 6], 7),
    (4, (6, 0), [4, 5, 7], 8),
    (7, None, [7, 8, 11], 12),
    (7, (9, 1), [7, 8, 9], 11),
])
def test_example_4_a_closed_day_and_a_working_saturday(parts_here, change, expected_days, ship):
    capacity("Wiring", 1)
    if change:
        date, people = change
        capacity("Wiring", people, first_day=day(date), last_day=day(date))
    wiring("J-1", 1, 24, usable_from("X", day(parts_here)))
    found = results()["J-1"]
    assert days(found) == [expected_days]
    assert found.ship_date == day(ship)
    assert (found.parts_date, found.start_date) == (day(parts_here), day(parts_here))


LAST_WEEK = datetime.date(2026, 12, 31)


def example_5(stocked, hours, finished=False):
    capacity("Wiring", 1)
    floor = wiring("J-1", 1, 16, stocked, status="released")
    wiring("J-2", 2, 8, stocked)
    worked(floor, LAST_WEEK, hours, finished)
    return floor


def test_example_5_twelve_hours_worked(stocked):
    example_5(stocked, 12)
    assert days(results()["J-2"]) == [[4, 5]]
    assert ships() == {"J-2": day(6)}  # a released job gets no date of its own


def test_example_5_finished(stocked):
    example_5(stocked, 12, finished=True)
    assert ships() == {"J-2": day(5)}


def test_example_5_ran_over(stocked):
    example_5(stocked, 16)
    assert ships() == {"J-2": day(6)}


def test_example_5_the_supervisor_sets_three_days(stocked):
    added(example_5(stocked, 16), 3, AS_OF)
    assert days(results()["J-2"]) == [[7]]
    assert ships() == {"J-2": day(8)}


@pytest.mark.parametrize(("today", "starts"), [
    (4, 7),  # 3 days left: Monday to Wednesday
    (5, 7),  # 2 left
    (6, 7),  # 1 left
    (7, 8),  # used up, so one day again
    (8, 11),
])
def test_case_7_the_supervisors_days_count_down(stocked, today, starts):
    added(example_5(stocked, 16), 3, AS_OF)
    assert results(day(today))["J-2"].start_date == day(starts)


def test_case_7_closed_days_do_not_use_up_the_days(stocked):
    capacity("Wiring", 0, first_day=day(5), last_day=day(5))
    added(example_5(stocked, 16), 3, AS_OF)
    assert results(day(6))["J-2"].start_date == day(8)  # 2 left: Wednesday and Thursday


def test_case_7_the_latest_setting_counts_and_later_ones_do_not(stocked):
    floor = example_5(stocked, 16)
    added(floor, 5, AS_OF)
    added(floor, 2, AS_OF)
    added(floor, 9, day(5))  # not set yet on the as-of date
    assert results()["J-2"].start_date == day(6)


def test_case_6_hours_worked_today_count_from_tomorrow(stocked):
    floor = example_5(stocked, 8)
    worked(floor, AS_OF, 4)
    assert results()["J-2"].start_date == day(5)  # still 8 hours left today, not 4
    worked(floor, day(5), 1, finished=True)
    assert results()["J-2"].start_date == day(5)  # nothing from a later day counts
    assert results(day(5))["J-2"].start_date == day(5)


def test_case_6_work_after_a_finish_reopens_the_step(stocked):
    floor = example_5(stocked, 8, finished=True)
    worked(floor, day(1), 2)
    assert results()["J-2"].start_date == AS_OF + datetime.timedelta(days=0)
    assert days(results()["J-2"]) == [[4, 5]]  # 16 - 10 = 6 hours left


def test_case_6_a_cancelled_day_does_not_start_or_reopen_a_step(stocked):
    floor = example_5(stocked, 8, finished=True)
    worked(floor, day(1), 0)
    assert ships() == {"J-2": day(5)}


def test_case_8_a_started_step_goes_before_a_more_urgent_released_job(stocked):
    capacity("Wiring", 1)
    wiring("J-1", 1, 8, stocked, status="released")
    started = wiring("J-2", 2, 16, stocked, status="released")
    wiring("J-3", 3, 8, stocked)
    worked(started, LAST_WEEK, 8)
    assert results()["J-3"].start_date == day(6)  # J-2 today, J-1 tomorrow


def test_case_9_a_job_without_a_date_takes_no_time(stocked):
    capacity("Wiring", 1)
    wiring("J-1", 1, 16, part("P-SHORT", stock=0))
    unfinished = wiring("J-2", 2, 16, part("P-SHORT-2", stock=0), status="released")
    wiring("J-3", 3, 8, stocked)
    assert ships() == {"J-1": None, "J-3": day(5)}
    worked(unfinished, LAST_WEEK, 8)  # but a step under way is still taking time
    assert ships() == {"J-1": None, "J-3": day(6)}


def test_case_10_no_capacity_recorded_needs_review(stocked):
    capacity("Wiring", 1)
    job("J-1", 1, FAR, [(stocked, 1)], hours=[("Wiring", 8), ("Painting", 8), ("Painting", 2)])
    wiring("J-2", 2, 8, stocked)
    found = results()["J-1"]
    assert (found.status, found.ship_date, found.steps) == ("needs_review", None, [])
    assert found.reasons == [
        "No capacity is recorded for Painting, so this job has no earliest ship date. Add the "
        "work center's people and hours in the ERP."
    ]
    assert ships()["J-2"] == day(5)  # and it took no Wiring time


def test_case_10_no_people_needs_review(stocked):
    capacity("Wiring", 1)
    capacity("Painting", 0)
    job("J-1", 1, FAR, [(stocked, 1)], hours=[("Wiring", 8), ("Painting", 8)])
    wiring("J-2", 2, 8, stocked)
    found = results()["J-1"]
    assert (found.status, found.ship_date) == ("needs_review", None)
    assert found.reasons == [
        "Painting has no time for this job in the next 5 years. Check its people and hours in "
        "the ERP."
    ]
    assert ships()["J-2"] == day(5)


def test_case_10_a_released_job_at_a_closed_work_center_does_not_stop_the_rest(stocked):
    capacity("Wiring", 1)
    capacity("Painting", 0)
    floor = job("J-1", 1, FAR, [(stocked, 1)], hours=[("Painting", 8)], status="released")
    worked(floor, LAST_WEEK, 8)
    wiring("J-2", 2, 8, stocked)
    assert ships() == {"J-2": day(5)}


def test_case_11_one_person_per_job_and_longer_days(stocked):
    capacity("Wiring", 2, hours=10)
    wiring("J-1", 1, 20, stocked)
    assert days(results()["J-1"]) == [[4, 5]]  # two people do not halve it


def test_case_11_a_hire_and_an_exception(stocked):
    capacity("Wiring", 1)
    capacity("Wiring", 2, first_day=day(6))  # until further notice
    capacity("Wiring", 0, first_day=day(7), last_day=day(8))
    for number in range(1, 5):
        wiring(f"J-{number}", number, 8, stocked)
    assert {k: v.start_date for k, v in results().items()} == {
        "J-1": day(4), "J-2": day(5), "J-3": day(6), "J-4": day(6),
    }
    wiring("J-5", 5, 8, stocked)
    assert results()["J-5"].start_date == day(11)


def test_case_11_a_long_closure_does_not_cover_its_weekends(stocked):
    """A row covers a weekend only if all of its dates are on one (D-201)."""
    capacity("Wiring", 0, first_day=day(4), last_day=day(15))
    capacity("Wiring", 1, first_day=day(9), last_day=day(9))
    wiring("J-1", 1, 8, stocked)
    assert days(results()["J-1"]) == [[9]]


def test_case_12_a_step_waits_rather_than_split_when_people_are_away(stocked):
    """Two jobs side by side, then one person away: the less urgent one waits for an unbroken
    run."""
    capacity("Wiring", 2)
    capacity("Wiring", 1, first_day=day(5), last_day=day(5))
    wiring("J-1", 1, 16, stocked)
    wiring("J-2", 2, 16, stocked)
    assert days(results()["J-2"]) == [[6, 7]]


def test_case_12_a_step_must_fit_before_a_job_that_starts_later_that_day(stocked):
    """J-1 is in Wiring from the 5th hour on Monday to the end of Tuesday. J-2's 6 hours do not fit
    in the first 4."""
    for name in ("Panel layout", "Wiring"):
        capacity(name, 1)
    job("J-1", 1, FAR, [(stocked, 1)], hours=[("Panel layout", 4), ("Wiring", 12)])
    wiring("J-2", 2, 6, stocked)
    assert days(results()["J-2"]) == [[6]]


def test_case_8_later_steps_of_a_released_job_wait_for_its_parts():
    """J-1's layout is under way, and its last part arrives on Wednesday. Test is free until
    then."""
    for name in ("Panel layout", "Test"):
        capacity(name, 1)
    floor = job("J-1", 1, FAR, [(usable_from("X", day(6)), 1)],
                hours=[("Panel layout", 8), ("Test", 8)], status="released")
    worked(floor, LAST_WEEK, 4)
    here = part("P-1", stock=10)
    for number in (2, 3, 4):
        job(f"J-{number}", number, FAR, [(here, 1)], hours=[("Test", 8)])
    assert [results()[f"J-{n}"].start_date for n in (2, 3, 4)] == [day(4), day(5), day(7)]


def test_queries_do_not_grow_with_jobs(stocked, django_assert_max_num_queries):
    capacity("Wiring", 3)
    for number in range(30):
        wiring(f"J-{number}", number, 8, stocked)
    with django_assert_max_num_queries(17):  # 5 of them check compliance (Slice 28)
        coverage.evaluate(AS_OF)
