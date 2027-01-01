"""Slice 22 cases 13 to 16: the capacity and hours-worked files (D-201). All data is synthetic."""

import datetime
from decimal import Decimal

import pytest

from shop import import_contract
from shop.capacity import Calendar
from shop.models import Capacity, HoursWorked, RoutingStep
from tests.shop_files import NO_JOB_DETAILS, ROWS, changed, import_set, refusal

pytestmark = pytest.mark.django_db


def period(first, last="", people="3", hours="8", work_center="Wiring"):
    return {"work_center": work_center, "first_day": first, "last_day": last, "people": people,
            "hours_per_person": hours}


def spent(date, hours="2", finished="no", sequence="10"):
    return {"job": "J-1", "revision": "A", "sequence": sequence, "work_date": date,
            "hours_worked": hours, "step_finished": finished}


STANDING = period("2026-01-01")


def test_case_13_both_files_are_stored(tmp_path):
    reports = import_set(tmp_path, capacity=[STANDING, period("2027-01-06", "2027-01-06", "0")])
    assert reports["capacity"].created == 2
    assert reports["hours_worked"].created == 1
    day = HoursWorked.objects.get()
    assert (day.step.job.job_number, day.step.sequence) == ("J-1", 10)
    assert (day.work_date, day.hours_worked) == (datetime.date(2027, 1, 4), Decimal("2.50"))
    assert day.step_finished is False
    calendar = Calendar.load()
    assert calendar.on("Wiring", datetime.date(2027, 1, 5)) == (3, 8)
    assert calendar.on("Wiring", datetime.date(2027, 1, 6))[0] == 0
    assert calendar.on("Wiring", datetime.date(2027, 1, 9))[0] == 0  # Saturday
    again = import_set(tmp_path, capacity=[STANDING, period("2027-01-06", "2027-01-06", "0")])
    assert (again["capacity"].unchanged, again["hours_worked"].unchanged) == (2, 1)


@pytest.mark.parametrize("name", ["capacity", "hours_worked"])
def test_case_13_both_files_are_required(tmp_path, name):
    assert refusal(tmp_path, **{name: None}) == [
        f"{name}: the file is missing. Add {name}.csv or {name}.json."
    ]


def test_case_13_capacity_needs_rows_but_hours_worked_does_not(tmp_path):
    assert refusal(tmp_path, capacity=[]) == [
        "capacity.csv: the file has no rows. The ERP's export has probably failed; export it again."
    ]
    assert refusal(tmp_path, hours_worked=[]) == []


def test_case_14_capacity_is_the_complete_list(tmp_path):
    import_set(tmp_path, capacity=[STANDING, period("2027-01-06", "2027-01-06", "0")])
    report = import_set(tmp_path, capacity=[STANDING])["capacity"]
    assert report.gone == ["Wiring from 2027-01-06 to 2027-01-06"]
    assert Capacity.objects.count() == 1


@pytest.mark.parametrize(("change", "problem"), [
    ({"people": "-1"}, "people: "),
    ({"hours_per_person": "0"}, "hours_per_person: Give a number more than 0."),
    ({"last_day": "2025-12-31"},
     "last_day: Give a date on or after first_day, or leave it empty."),
])
def test_case_14_wrong_capacity_rows_are_refused(tmp_path, change, problem):
    (found,) = refusal(tmp_path, capacity=changed("capacity", **change))
    assert found.startswith(f"capacity.csv row 2: {problem}")


@pytest.mark.parametrize(("first", "second", "shared"), [
    (("2027-01-04", "2027-01-08"), ("2027-01-08", "2027-01-12"), "2027-01-08"),
    (("2027-01-04", "2027-01-15"), ("2027-01-09", "2027-01-11"), "2027-01-11"),
    (("2027-01-09", "2027-01-10"), ("2027-01-10", "2027-01-10"), "2027-01-10"),
    (("2027-01-04", "2027-01-08"), ("2027-01-11", "2027-01-12"), None),
    # Weekdays only, and one Saturday inside them: no day in common.
    (("2027-01-04", "2027-01-15"), ("2027-01-09", "2027-01-09"), None),
    (("2027-01-09", "2027-01-09"), ("2027-01-16", "2027-01-16"), None),
])
def test_case_14_two_exceptions_cannot_cover_the_same_day(tmp_path, first, second, shared):
    found = refusal(tmp_path, capacity=[STANDING, period(*first), period(*second)])
    assert found == ([] if shared is None else [
        f"capacity.csv row 4: row 3 also covers Wiring on {shared}. Change the dates so only one "
        "of them does."
    ])


def test_case_14_other_work_centers_and_standing_rows_do_not_clash(tmp_path):
    assert refusal(tmp_path, capacity=[
        STANDING, period("2027-02-01", people="4"), period("2027-01-04", "2027-01-08"),
        period("2027-01-04", "2027-01-08", work_center="Test"),
    ]) == []


def test_case_14_a_repeated_row_is_refused(tmp_path):
    assert refusal(tmp_path, capacity=[STANDING, STANDING]) == [
        "capacity.csv row 3: work_center, first_day, last_day: same as row 2."
    ]


def test_case_15_earlier_days_stay(tmp_path):
    import_set(tmp_path, hours_worked=[spent("2027-01-04"), spent("2027-01-05", "3")])
    report = import_set(tmp_path, hours_worked=[spent("2027-01-05", "4", "yes")])["hours_worked"]
    assert (report.created, report.updated, report.gone) == (0, 1, [])
    assert list(HoursWorked.objects.order_by("work_date").values_list(
        "hours_worked", "step_finished"
    )) == [(2, False), (4, True)]


def test_case_15_hours_stay_when_the_job_leaves_the_files(tmp_path):
    import_set(tmp_path)
    other = [{**ROWS["jobs"][0], "job_number": "J-9"}]
    import_set(tmp_path, jobs=other, **NO_JOB_DETAILS)
    assert HoursWorked.objects.count() == 1
    assert not RoutingStep.objects.exists()


@pytest.mark.parametrize(("row", "problem"), [
    (spent("2027-01-04", "-1"), "hours_worked: "),
    (spent("2027-01-04", finished=""), "step_finished: This field is required."),
    (spent("2027-01-04", finished="maybe"), "step_finished: "),
    (spent("2027-01-04", sequence="20"),
     "sequence: No routing step 20 for J-1 revision A."),
])
def test_case_15_wrong_hours_rows_are_refused(tmp_path, row, problem):
    (found,) = refusal(tmp_path, hours_worked=[row])
    assert found.startswith(f"hours_worked.csv row 2: {problem}")


def test_case_15_a_repeated_day_is_refused(tmp_path):
    assert refusal(tmp_path, hours_worked=[spent("2027-01-04"), spent("2027-01-04")]) == [
        "hours_worked.csv row 3: job, revision, sequence, work_date: same as row 2."
    ]


def test_case_16_the_contract_describes_both_files():
    files = import_contract.build()["$defs"]
    assert files["capacity"]["required"] == [
        "work_center", "first_day", "people", "hours_per_person",
    ]
    assert files["capacity"]["x-needs-rows"] is True
    assert files["hours_worked"]["x-key"] == ["job", "revision", "sequence", "work_date"]
    assert [name for name, file in files.items() if file["x-keeps-earlier-rows"]] == [
        "hours_worked"
    ]
    page = import_contract.as_markdown(import_contract.build())
    assert "Records that a later file leaves out stay in use." in page
    assert "x-keeps" not in page
