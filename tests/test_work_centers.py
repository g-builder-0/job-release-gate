"""Slice 22 cases 17 to 22: steps that run over, the supervisor's days, and the capacity check
(D-166 to D-168, D-172). Expected numbers are worked out in the spec. All data is synthetic."""

import datetime

import pytest

from accounts.models import User
from shop.models import AddedDays, AuditEvent, Capacity, Job, RoutingStep
from tests import compliance_data
from tests.coverage_data import AS_OF, capacity, day, job, part
from tests.test_schedule import added, wiring, worked
from tests.workflow_data import AS_OF_QUERY, post, signed_in

pytestmark = pytest.mark.django_db

DEC = lambda d: datetime.date(2026, 12, d)  # noqa: E731


@pytest.fixture
def stocked():
    return part("P-1", stock=1000)


@pytest.fixture
def over(stocked):
    """J-1 is released and has used all 16 hours of its Wiring step."""
    capacity("Wiring", 1)
    record = wiring("J-1", 1, 16, stocked, status="released")
    worked(record, DEC(31), 17)
    return record


def read(client=None, query=AS_OF_QUERY):
    client = client or signed_in(f"reader-{User.objects.count()}")
    response = client.get(f"/api/work-centers/{query}")
    assert response.status_code == 200, response.content
    return response.json()


def set_days(client, days=3, reason="Rework on two terminals.", job_number="J-1", sequence=10):
    return post(client, f"/api/running-over/{AS_OF_QUERY}", {
        "job_number": job_number, "sequence": sequence, "days": days, "reason": reason,
    })


def center(body, name="Wiring"):
    return next(row for row in body["work_centers"] if row["name"] == name)


def test_case_17_a_step_that_runs_over_is_listed(over):
    assert read()["running_over"] == [{
        "job_number": "J-1", "sequence": 10, "work_center": "Wiring",
        "routing_hours": "16.00", "hours_worked": "17.00", "days_left": 1, "added": None,
    }]


def test_case_17_only_unfinished_steps_of_released_jobs_are_listed(over, stocked):
    for number, status, hours, finished in [
        ("J-2", "released", 15, False), ("J-3", "released", 16, True), ("J-4", "open", 16, False),
        ("J-5", "complete", 16, False),
    ]:
        worked(wiring(number, 2, 16, stocked, status=status), DEC(31), hours, finished)
    moved_on = wiring("J-6", 2, 16, stocked, status="released")
    worked(moved_on, DEC(31), 16)
    Job.objects.filter(pk=moved_on.pk).update(revision="B")
    assert [row["job_number"] for row in read()["running_over"]] == ["J-1"]


def test_case_18_the_supervisor_sets_the_days(over):
    response = set_days(signed_in("super-1", "production_supervisor"))
    assert response.status_code == 201, response.content
    assert response.json()["days_left"] == 3
    (row,) = read()["running_over"]
    assert row["days_left"] == 3
    assert row["added"] == {
        "days": 3, "from_date": "2027-01-04", "reason": "Rework on two terminals.",
        "set_by": "super-1",
    }
    event = AuditEvent.objects.get()
    assert (event.actor, event.action, event.target) == (
        "super-1", "extra_days_set", "J-1 step 10"
    )
    assert event.details == {
        "work_center": "Wiring", "days": 3, "from_date": "2027-01-04",
        "reason": "Rework on two terminals.",
    }


def test_case_18_expired_days_are_not_shown_as_still_set(over):
    added(over, 2, DEC(28))
    (row,) = read()["running_over"]
    assert (row["days_left"], row["added"]) == (1, None)


@pytest.mark.parametrize("role", [
    "planner", "buyer", "engineer", "warehouse", "data_technician", "rule_approver",
])
def test_case_19_no_other_role_can(over, role):
    response = set_days(signed_in("someone", role))
    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Only a user with the production_supervisor role can do this."
    )
    assert not AddedDays.objects.exists()
    assert not AuditEvent.objects.exists()


@pytest.mark.parametrize(("change", "field", "message"), [
    ({"days": 1}, "days", "Give 2 to 60 working days. Without a setting, the tool assumes 1."),
    ({"days": 61}, "days", "Give 2 to 60 working days. Without a setting, the tool assumes 1."),
    ({"reason": "  "}, "reason", "Say why the step needs more time."),
    ({"job_number": "J-9"}, "job_number", "No job J-9."),
    ({"sequence": 20}, "sequence", "J-1 has no step 20 at revision A."),
])
def test_case_19_wrong_values_are_refused(over, change, field, message):
    response = set_days(signed_in("super-1", "production_supervisor"), **change)
    assert response.status_code == 400
    assert response.json() == {field: [message]}
    assert not AddedDays.objects.exists()


def test_case_19_a_step_that_has_not_run_over_is_refused(stocked):
    capacity("Wiring", 1)
    worked(wiring("J-1", 1, 16, stocked, status="released"), DEC(31), 15)
    response = set_days(signed_in("super-1", "production_supervisor"))
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "J-1 step 10 has not run over its routing hours, so there is nothing to set."
    )


def finish(number, component, planned, real, date=None, work_center="Wiring"):
    record = job(number, 1, day(29), [(component, 1)], hours=[(work_center, planned)],
                 status="complete")
    worked(record, date or DEC(30), real, finished=True)
    return record


@pytest.mark.parametrize(("real", "percent", "warns"), [
    (109, "9.0", False), (110, "10.0", True), (91, "-9.0", False), (90, "-10.0", True),
])
def test_case_20_planned_against_real_hours(stocked, real, percent, warns):
    capacity("Wiring", 1)
    finish("J-1", stocked, 60, real - 40)
    finish("J-2", stocked, 40, 40, date=DEC(29))
    check = center(read())["routing_check"]
    assert check == {
        "expected": "100.00", "worked": f"{real}.00", "percent": percent,
        "warning": check["warning"],
    }
    assert bool(check["warning"]) == warns


def test_case_20_what_the_warning_says(stocked):
    capacity("Wiring", 1)
    finish("J-1", stocked, 100, 112)
    assert center(read())["routing_check"]["warning"] == (
        "Steps finished in the last 4 weeks took 12% more hours than planned (112 against 100). "
        "Check the routing hours."
    )


def test_case_20_which_steps_count(stocked):
    """Finished 2026-12-07 to 2027-01-03, the 28 days before the as-of date, with all of the
    step's hours, whenever they were worked."""
    capacity("Wiring", 1)
    finish("J-1", stocked, 10, 10, date=DEC(6))
    record = finish("J-2", stocked, 20, 15, date=DEC(7))
    worked(record, DEC(1), 5)
    finish("J-3", stocked, 40, 40, date=day(3))
    finish("J-4", stocked, 80, 80, date=AS_OF)
    worked(wiring("J-5", 1, 160, stocked, status="released"), DEC(30), 8)
    Job.objects.filter(job_number="J-2").update(in_last_import=False)
    RoutingStep.objects.filter(job=record).update(in_last_import=False)
    check = center(read())["routing_check"]
    assert (check["expected"], check["worked"]) == ("60.00", "60.00")


@pytest.mark.parametrize(("real", "percent", "warns"), [
    (145, "-9.3", False), (144, "-10.0", True), (176, "10.0", True), (175, "9.3", False),
])
def test_case_21_available_against_worked(stocked, real, percent, warns):
    """One person for 8 hours on the 20 weekdays from 2026-12-07 to 2027-01-01 is 160 hours."""
    capacity("Wiring", 1)
    record = wiring("J-1", 1, 500, stocked, status="released")
    worked(record, DEC(7), 40)
    worked(record, day(3), real - 40)
    worked(record, DEC(6), 30)  # the day before the 4 weeks
    worked(record, AS_OF, 30)  # today is not over
    check = center(read())["capacity_check"]
    assert (check["expected"], check["worked"]) == ("160.00", f"{real}.00")
    assert check["percent"] == percent
    assert bool(check["warning"]) == warns


def test_case_21_what_the_warnings_say(stocked):
    capacity("Wiring", 1)
    record = wiring("J-1", 1, 500, stocked, status="released")
    worked(record, DEC(30), 80)
    assert center(read())["capacity_check"]["warning"] == (
        "50% fewer hours were worked than were available in the last 4 weeks (80 against 160). "
        "A quiet month or a wrong number in the ERP could be the cause."
    )
    worked(record, DEC(29), 120)
    assert center(read())["capacity_check"]["warning"] == (
        "25% more hours were worked than were available in the last 4 weeks (200 against 160). "
        "The people or hours in the ERP may be too low."
    )


def test_case_21_days_before_the_first_capacity_row_do_not_count(stocked):
    capacity("Wiring", 1, first_day=DEC(28))
    record = wiring("J-1", 1, 500, stocked, status="released")
    worked(record, DEC(24), 40)
    worked(record, DEC(30), 40)
    check = center(read())["capacity_check"]
    assert (check["expected"], check["worked"], check["warning"]) == ("40.00", "40.00", None)


def test_case_21_capacity_that_starts_today_has_nothing_to_compare(stocked):
    capacity("Wiring", 1, first_day=AS_OF)
    assert center(read())["capacity_check"] is None


def test_case_21_hours_at_a_closed_work_center_warn(stocked):
    capacity("Wiring", 0)
    worked(wiring("J-1", 1, 500, stocked, status="released"), DEC(30), 8)
    assert center(read())["capacity_check"] == {
        "expected": "0.00", "worked": "8.00", "percent": None,
        "warning": "8 hours were worked in the last 4 weeks, but the ERP says nobody was "
        "available. The people or hours in the ERP may be too low.",
    }


def test_case_21_the_limit_is_a_setting(stocked, settings):
    capacity("Wiring", 1)
    finish("J-1", stocked, 100, 115)
    settings.ROUTING_CHECK_PERCENT = 20
    assert center(read())["routing_check"]["warning"] is None


def test_case_22_the_list_of_work_centers(stocked):
    capacity("Wiring", 3, hours=7.5)
    capacity("Assembly", 2)
    capacity("Assembly", 0, first_day=AS_OF, last_day=AS_OF)
    job("J-1", 1, day(29), [(stocked, 1)], hours=[("Painting", 8)])
    job("J-2", 1, day(29), [(stocked, 1)], hours=[("Engraving", 8)], status="complete")
    body = read()
    assert [(row["name"], row["people"], row["hours_per_person"]) for row in body["work_centers"]
            ] == [("Assembly", 0, "8.00"), ("Painting", None, None), ("Wiring", 3, "7.50")]
    assert center(body, "Painting")["routing_check"] is None
    assert center(body, "Painting")["capacity_check"] is None


def test_case_22_signed_out_sees_nothing(client):
    assert client.get("/api/work-centers/").status_code == 403
    assert post(client, "/api/running-over/").status_code == 403


def test_case_22_coverage_shows_each_steps_dates(stocked):
    capacity("Wiring", 1)
    wiring("J-1", 1, 16, stocked)
    wiring("J-2", 2, 16, stocked, promised=day(7))
    client = signed_in("reader")
    coverage = client.get(f"/api/jobs/J-2/coverage/{AS_OF_QUERY}").json()["job"]
    assert coverage["parts_date"] == "2027-01-04"
    assert coverage["steps"] == [{
        "sequence": 10, "work_center": "Wiring", "hours": "16.00", "first_day": "2027-01-06",
        "last_day": "2027-01-07", "waits": True,
    }]


def test_case_22_the_verdict_names_the_wait():
    cb, mc, ol = compliance_data.tennant_parts("OL-10")
    first = compliance_data.job("J-1", [cb, mc, ol], promised=day(20))
    compliance_data.job("J-2", [cb, mc, ol], promised=day(5), priority=2)
    Capacity.objects.update(people=1)
    assert first.routingstep_set.get().hours == 8
    reasons = signed_in("reader").get(f"/api/jobs/J-2/verdict/{AS_OF_QUERY}").json()["job"]
    assert (reasons["verdict"], reasons["reasons"]) == ("at_risk", [
        "Ships 2027-01-06, after the promised 2027-01-05.",
        "It waits for other jobs at Synthetic work center.",
    ])
