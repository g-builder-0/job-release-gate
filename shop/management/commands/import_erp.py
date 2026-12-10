from django.core.management.base import BaseCommand, CommandError

from shop.importers import ENTITIES, ImportFileError, import_file


def write_report(command, report):
    command.stdout.write(f"{report.entity}: {report.summary()}")
    for rejection in report.rejected:
        command.stdout.write(f"  row {rejection.row}: {rejection.reason}")


class Command(BaseCommand):
    help = "Import one CSV or JSON file of ERP-shaped records (synthetic data)."

    def add_arguments(self, parser):
        parser.add_argument("entity", choices=list(ENTITIES))
        parser.add_argument("file")

    def handle(self, *args, **options):
        try:
            report = import_file(options["entity"], options["file"])
        except ImportFileError as exc:
            raise CommandError(str(exc)) from exc
        write_report(self, report)
        if report.rejected:
            count = len(report.rejected)
            raise CommandError(
                f"{count} row{'s' if count != 1 else ''} rejected. Fix them and import again."
            )
