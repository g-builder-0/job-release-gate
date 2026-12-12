"""Slice 6: the documents stay in step with the code. All data is synthetic."""

import json
import re

import pytest
from django.conf import settings

from accounts.roles import Role
from shop import compliance

ROOT = settings.BASE_DIR
DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
TRACEABILITY = ROOT / "docs" / "traceability.md"


def read(path):
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.relative_to(ROOT).as_posix())
def test_relative_links_resolve(path):
    targets = re.findall(r"\]\(([^)\s]+)\)", read(path))
    local = [t.split("#")[0] for t in targets if not re.match(r"https?://|#", t)]
    assert [t for t in local if not (path.parent / t).exists()] == []


def test_traceability_matches_the_rules():
    rows = {
        cells[0]: cells
        for line in read(TRACEABILITY).splitlines()
        if line.startswith("| R-")
        for cells in [[c.strip() for c in line.strip("|").split("|")]]
    }
    records = json.loads(read(ROOT / "shop" / "rules.json"))["rules"]
    assert list(rows) == [r["id"] for r in records]
    for record in records:
        _, title, source, proposed_by, review, function, tests, _ = rows[record["id"]]
        assert title == record["title"]
        assert source == record["source"]
        assert proposed_by == record["proposed_by"]
        assert review == f"{record['reviewer']}, {record['reviewed_on']}"
        assert function == f"`{compliance.CHECKS[record['id']].__name__}`"
        assert "::" in tests


def test_tests_named_in_traceability_exist():
    named = re.findall(r"`(test_\w+\.py)::(test_\w+)`", read(TRACEABILITY))
    assert named
    missing = [
        f"{file}::{name}"
        for file, name in named
        if not re.search(rf"^def {name}\(", read(ROOT / "tests" / file), re.MULTILINE)
    ]
    assert missing == []


def test_role_guides_cover_every_role():
    headings = re.findall(r"^## (.+)$", read(ROOT / "docs" / "role_guides.md"), re.MULTILINE)
    assert [role.label for role in Role if role.label not in headings] == []
