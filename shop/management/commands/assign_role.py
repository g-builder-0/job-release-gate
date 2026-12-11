from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.roles import Role
from shop import audit


class Command(BaseCommand):
    help = "Give a user a role, or take it away with --remove (D-051). Recorded in the audit trail."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("role")
        parser.add_argument("--remove", action="store_true", help="Take the role away.")

    def handle(self, *args, **options):
        username, role = options["username"], options["role"]
        user = get_user_model().objects.filter(username=username).first()
        if user is None:
            raise CommandError(f"No user named {username}.")
        if role not in Role.values:
            raise CommandError(f"No role named {role}. Use one of: {', '.join(Role.values)}.")
        group = Group.objects.get(name=role)
        with transaction.atomic():
            if options["remove"]:
                user.groups.remove(group)
                audit.record("manage.py", "role_removed", f"user {username}", {"role": role})
                self.stdout.write(f"{username} no longer has the {role} role.")
            else:
                user.groups.add(group)
                audit.record("manage.py", "role_assigned", f"user {username}", {"role": role})
                self.stdout.write(f"{username} now has the {role} role.")
