from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from shop.importers import ENTITIES, ImportFileError, import_file
from shop.management.commands.import_erp import write_report


class Command(BaseCommand):
    help = (
        "Load a folder of ERP-shaped files (synthetic data), one per entity, named "
        "<entity>.csv or <entity>.json, in dependency order."
    )

    def add_arguments(self, parser):
        parser.add_argument("folder")

    def handle(self, *args, **options):
        folder = Path(options["folder"])
        if not folder.is_dir():
            raise CommandError(f"No folder at {folder}. Give the folder that holds the files.")
        rejected = 0
        for entity in ENTITIES:
            files = [p for p in (folder / f"{entity}.csv", folder / f"{entity}.json") if p.exists()]
            if len(files) > 1:
                raise CommandError(f"Both {entity}.csv and {entity}.json exist. Keep one.")
            if not files:
                continue
            try:
                report = import_file(entity, files[0])
            except ImportFileError as exc:
                raise CommandError(str(exc)) from exc
            write_report(self, report)
            rejected += len(report.rejected)
        if rejected:
            plural = "s" if rejected != 1 else ""
            raise CommandError(
                f"{rejected} row{plural} rejected. Fix them and run the seed again."
            )
