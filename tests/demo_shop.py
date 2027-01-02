"""Demo data for the Slice 5 browser walk-through and screenshots (D-071). All data is synthetic.

This is test data, not the shop's seed data. Every rating comes from the Slice 3 and 4 worked
examples: CB-25, MC-10, OL-5 and OL-10 are Tennant's (Machine Design, 2006); CB-25C copies
CB-25's rating. PB-1 is a control-circuit part with no rating. Dates and quantities are
illustrative and come from no standard. The expected verdicts are in the Slice 5 spec.
"""

from decimal import Decimal

from django.contrib.auth.models import Group

from accounts.models import User
from accounts.roles import Role
from shop.models import BomLine, ErpImport, HoursWorked, Job
from tests.compliance_data import family, job, part, tennant_parts
from tests.coverage_data import day, po_line, receipt
from tests.workflow_data import alternate

AS_OF = "2027-01-04"


def build():
    ErpImport.objects.create()  # so the screens show an import time
    fam = family("CP")
    cb, mc, ol5 = tennant_parts("OL-5")
    ol10 = part("OL-10", sccr_a=10_000)
    alternate("OL-5", "OL-10")
    cb_c = part("CB-25C", basis="unknown", interrupting_a=25_000, combination_rated=True)
    pb = part("PB-1", basis="unknown", stock=None)

    job("J-80", [cb, mc, ol5], fam, priority=1)
    job("J-81", [cb, mc, ol10], fam, priority=2)
    job("J-82", [cb, mc, ol10], fam, priority=3, promised=day(4))
    job("J-83", [cb_c, mc, ol10], fam, priority=4)
    j84 = job("J-84", [cb, mc, ol10, (pb, "control")], fam, priority=5)
    BomLine.objects.filter(job=j84, part=pb).update(quantity_required=Decimal(4))
    line = po_line("PO-40", pb, 2, day(15))
    receipt("REC-1", line, 1, "pending")
    job("J-85", [cb, mc, ol10], fam, priority=6, drawing_revision="B")
    # On the floor, and its 8-hour step has run over (Slice 22).
    j86 = job("J-86", [cb, mc, ol10], fam, priority=7)
    Job.objects.filter(pk=j86.pk).update(status=Job.Status.RELEASED)
    HoursWorked.objects.create(
        step=j86.routingstep_set.get(), work_date=day(31, year=2026, month=12),
        hours_worked=Decimal(9), step_finished=False,
    )


def add_role_users(password):
    """One user per role, named after it with '-1', all with the given test password."""
    users = {}
    for role in Role:
        user = User.objects.create_user(f"{role.value.replace('_', '-')}-1", password=password)
        user.groups.add(Group.objects.get(name=role.value))
        users[role.value] = user
    return users
