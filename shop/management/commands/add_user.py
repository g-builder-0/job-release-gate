import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.roles import Role
from shop import audit


class Command(BaseCommand):
    help = (
        "Add a user who signs in with a password, asked for at the prompt, and optionally "
        "give roles (D-066). Recorded in the audit trail."
    )

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument(
            "--role", action="append", default=[], help="A role to give; repeat for more."
        )

    def handle(self, *args, **options):
        username, roles = options["username"], options["role"]
        users = get_user_model().objects
        if users.filter(username=username).exists():
            raise CommandError(f"A user named {username} already exists.")
        for role in roles:
            if role not in Role.values:
                raise CommandError(
                    f"No role named {role}. Use one of: {', '.join(Role.values)}."
                )
        password = getpass.getpass("Password: ")
        if not password:
            raise CommandError("Type a password; it cannot be blank.")
        if getpass.getpass("Password again: ") != password:
            raise CommandError("The two passwords differ. Run the command again.")
        with transaction.atomic():
            user = users.create_user(username, password=password)
            user.groups.add(*Group.objects.filter(name__in=roles))
            audit.record("manage.py", "user_added", f"user {username}", {"roles": roles})
        self.stdout.write(f"Added {username}" + (f" with {', '.join(roles)}." if roles else "."))
