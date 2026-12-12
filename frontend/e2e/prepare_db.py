"""Build a throwaway database for the browser walk-through (D-071). All data is synthetic.

Usage: python e2e/prepare_db.py, with JRG_DATABASE set to the file to (re)create,
JRG_E2E_PASSWORD set to the test password every demo user gets, and optionally
JRG_RULE_FILE set to where to write the rules with R-09 unreviewed (D-078). With --seed, the
database holds the shop's seed data instead, for the recorded demonstration (D-084).
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

database = Path(os.environ["JRG_DATABASE"])
if database.exists():
    database.unlink()

import django  # noqa: E402

django.setup()

from django.core.management import call_command  # noqa: E402

from shop import workflow  # noqa: E402
from tests import demo_shop  # noqa: E402
from tests.compliance_data import write_rules_with_r09_unreviewed  # noqa: E402

if os.environ.get("JRG_RULE_FILE"):
    write_rules_with_r09_unreviewed(os.environ["JRG_RULE_FILE"])

call_command("migrate", verbosity=0)
if "--seed" in sys.argv:
    call_command("seed_shop", str(ROOT / "seed_data" / "synthetic_shop"))
    demo_shop.add_role_users(os.environ["JRG_E2E_PASSWORD"])
else:
    demo_shop.build()
    users = demo_shop.add_role_users(os.environ["JRG_E2E_PASSWORD"])
    # Task E-3 needs a request that compliance will refuse: OL-5 for J-81 line 3 (Example U).
    workflow.request_substitution(
        users["buyer"], job_number="J-81", line_number=3, substitute="OL-5",
        reason="OL-10 is late; OL-5 is in stock.",
    )
print(f"Demo database ready at {database}")
