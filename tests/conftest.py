"""Shared fixtures. All data is synthetic."""

import pytest

from shop import compliance
from tests.compliance_data import write_rules_with_r09_unreviewed


@pytest.fixture
def r09_unreviewed(tmp_path, monkeypatch):
    """Use the rules with R-09 unreviewed, for tests of in-app rule approval (D-078)."""
    path = write_rules_with_r09_unreviewed(tmp_path / "rules.json")
    monkeypatch.setattr(compliance, "RULE_FILE", path)
    return path
