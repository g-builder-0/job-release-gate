from django.core.management.base import BaseCommand, CommandError

from shop.importers import ImportRefused, import_folder


class Command(BaseCommand):
    help = (
        "Import a complete set of ERP-shaped files (synthetic data): a folder with one "
        "<entity>.csv or <entity>.json for each entity. If anything is wrong, nothing is imported."
    )

    def add_arguments(self, parser):
        parser.add_argument("folder")

    def handle(self, *args, **options):
        try:
            reports = import_folder(options["folder"])
        except ImportRefused as exc:
            for problem in exc.problems:
                self.stdout.write(problem)
            raise CommandError(
                f"Nothing was imported. {exc.problems[0]}" if len(exc.problems) == 1
                else f"Nothing was imported. Fix the {len(exc.problems)} problems above and "
                "import the whole set again."
            ) from None
        for report in reports:
            self.stdout.write(f"{report.entity}: {report.summary()}")
