"""Runs the simulated ERP for some working days (Slice 26). All data is synthetic."""

import datetime
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from shop.importers import ImportRefused, import_folder
from simulated_erp.erp import LAST_DAY, Erp, Impossible
from simulated_erp.shop_days import run


class Command(BaseCommand):
    help = (
        "Run the simulated ERP (synthetic data) for some working days. Each day it exports its "
        "files to the folder and this tool imports them, which replaces the ERP records in this "
        "tool's database."
    )

    def add_arguments(self, parser):
        parser.add_argument("folder", help="Where the simulated ERP keeps its files.")
        parser.add_argument("--days", type=int, default=1, help="Working days to run (default 1).")
        parser.add_argument("--start-from", help="A complete set of ERP files to begin with.")
        parser.add_argument(
            "--first-day", type=datetime.date.fromisoformat,
            help="With --start-from: the first day to run, YYYY-MM-DD.",
        )

    def handle(self, *args, **options):
        folder = Path(options["folder"])
        if options["days"] < 1:
            raise CommandError("--days must be 1 or more.")
        try:
            erp = self._erp(folder, options["start_from"], options["first_day"])
            for found in run(erp, folder, options["days"]):
                self.stdout.write(f"{found.day}: {_what_happened(found)}")
            import_folder(folder)  # so the tool shows the end of the last day
        except (Impossible, OSError, ImportRefused) as exc:
            raise CommandError(str(exc)) from exc

    def _erp(self, folder, start_from, first_day):
        if not start_from:
            if first_day:
                raise CommandError("--first-day goes with --start-from.")
            if not (folder / LAST_DAY).is_file():
                raise CommandError(
                    f"{folder} holds no simulation yet. Begin one with --start-from and "
                    "--first-day."
                )
            return Erp.read(folder)
        if not first_day:
            raise CommandError("--start-from needs --first-day, the first day to run.")
        if folder.exists() and any(folder.iterdir()):
            raise CommandError(f"{folder} already has files in it. Choose a new folder.")
        return Erp.read(start_from, last_day=first_day - datetime.timedelta(days=1))


def _what_happened(found):
    parts = [
        f"{word} {', '.join(jobs)}"
        for word, jobs in (
            ("released", found.released),
            ("worked on", dict.fromkeys(job for job, _ in found.worked)),
            ("completed", found.completed),
        ) if jobs
    ]
    return "; ".join(parts) or "no work"
