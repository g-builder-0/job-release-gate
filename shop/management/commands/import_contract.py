"""Write the ERP import files' contract (Slice 15, D-144). All data is synthetic."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from shop import import_contract


class Command(BaseCommand):
    help = "Write import_contract.json and docs/import_format.md from the import's own rules."

    def add_arguments(self, parser):
        parser.add_argument("--out", default=str(settings.BASE_DIR), help="Project folder.")

    def handle(self, *args, out, **options):
        contract = import_contract.build()
        root = Path(out)
        (root / "docs").mkdir(parents=True, exist_ok=True)
        written = {
            "import_contract.json": import_contract.as_json(contract),
            "docs/import_format.md": import_contract.as_markdown(contract),
        }
        for name, text in written.items():
            (root / name).write_text(text, encoding="utf-8", newline="\n")
            self.stdout.write(f"Wrote {name}.")
