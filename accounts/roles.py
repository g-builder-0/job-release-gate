"""Roles are named groups (D-051). Any signed-in user can read; each write needs its role."""

from django.db import models


class Role(models.TextChoices):
    DATA_TECHNICIAN = "data_technician", "Manufacturing data technician"
    BUYER = "buyer", "Buyer"
    ENGINEER = "engineer", "Electrical engineer"
    PRODUCTION_SUPERVISOR = "production_supervisor", "Production supervisor"
    WAREHOUSE = "warehouse", "Warehouse"
    PLANNER = "planner", "Planner"
    RULE_APPROVER = "rule_approver", "Rule approver"


def has_role(user, role):
    return bool(user and user.is_authenticated and user.groups.filter(name=role).exists())
