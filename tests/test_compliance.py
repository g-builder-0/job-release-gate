"""Slice 3 compliance rules. Expected values come from the worked examples in
docs/slices/slice-3_spec.md, where the arithmetic is shown. All data is synthetic."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from shop import compliance
from shop.models import BomLine, PurchaseOrderLine
from tests.compliance_data import (
    REQUIRED_VOLTAGE_V,
    family,
    job,
    part,
    reviewed_rules,
    tennant_parts,
    unreviewed_rules,
    write_rules_with_r09_unreviewed,
)
from tests.coverage_data import AS_OF, receipt

pytestmark = pytest.mark.django_db

RULE_FILE = Path(__file__).resolve().parent.parent / "shop" / "rules.json"


def check(job_number="J-80", rules=None):
    return compliance.job_compliance(job_number, AS_OF, rules=rules or reviewed_rules())


def result(outcome, rule_id):
    return next(r for r in outcome.results if r.rule_id == rule_id)


def statuses(outcome):
    return {r.rule_id: r.status for r in outcome.results}


def test_example_h_tennant_fails_at_5000():
    job(lines=tennant_parts("OL-5"))

    outcome = check()

    assert outcome.computed_sccr_a == 5_000
    assert outcome.required_sccr_a == 10_000
    assert result(outcome, "R-01").status == "pass"
    assert any("OL-5" in reason for reason in result(outcome, "R-01").reasons)
    assert result(outcome, "R-03").status == "fail"
    assert outcome.status == "fail"


def test_example_i_10ka_relay_passes():
    job(lines=tennant_parts("OL-10"))

    outcome = check()

    assert outcome.computed_sccr_a == 10_000
    assert statuses(outcome) == {
        "R-01": "pass", "R-02": "pass", "R-03": "pass", "R-04": "pass",
        "R-05": "not_applicable", "R-06": "pass", "R-07": "pass", "R-08": "pass",
        "R-09": "not_applicable",
    }
    assert outcome.status == "pass"


def test_example_j_unreviewed_rules_never_pass():
    job(lines=tennant_parts("OL-10"))

    outcome = compliance.job_compliance("J-80", AS_OF, rules=unreviewed_rules())

    assert outcome.computed_sccr_a == 10_000
    assert "pass" not in statuses(outcome).values()
    assert result(outcome, "R-05").status == "not_applicable"
    for rule_id in ("R-01", "R-02", "R-03", "R-04", "R-06", "R-07", "R-08"):
        r = result(outcome, rule_id)
        assert r.status == "needs_review"
        assert r.reviewed is False
        assert f"Rule {rule_id} has not been reviewed, so it cannot pass a job." in r.reasons
    assert outcome.status == "needs_review"


def test_unreviewed_rule_still_fails():
    job(lines=tennant_parts("OL-5"))

    outcome = compliance.job_compliance("J-80", AS_OF, rules=unreviewed_rules())

    assert result(outcome, "R-03").status == "fail"
    assert outcome.status == "fail"


def test_example_k_unknown_rating_needs_review():
    cb, _, ol = tennant_parts("OL-10")
    mc = part("MC-11", basis="unknown")
    job(lines=[cb, mc, ol])

    outcome = check()

    assert outcome.computed_sccr_a is None
    assert result(outcome, "R-01").status == "needs_review"
    assert result(outcome, "R-02").status == "needs_review"
    assert any("MC-11" in reason for reason in result(outcome, "R-02").reasons)
    assert result(outcome, "R-03").status == "needs_review"
    assert outcome.status == "needs_review"


def test_unknown_basis_ignores_a_stored_value():
    cb, _, ol = tennant_parts("OL-10")
    mc = part("MC-13", sccr_a=10_000, basis="unknown")
    job(lines=[cb, mc, ol])

    outcome = check()

    assert outcome.computed_sccr_a is None
    assert result(outcome, "R-02").status == "needs_review"


def test_example_k_known_rating_below_requirement_still_fails():
    cb, _, ol = tennant_parts("OL-5")
    mc = part("MC-11", basis="unknown")
    job(lines=[cb, mc, ol])

    outcome = check()

    assert result(outcome, "R-02").status == "needs_review"
    assert result(outcome, "R-03").status == "fail"
    assert outcome.status == "fail"


def test_example_l_defaulted_rating_counts_and_is_flagged():
    cb, _, ol = tennant_parts("OL-10")
    mc = part("MC-12", sccr_a=10_000, basis="defaulted")
    job(lines=[cb, mc, ol])

    outcome = check()

    assert outcome.computed_sccr_a == 10_000
    r02 = result(outcome, "R-02")
    assert r02.status == "pass"
    assert "MC-12 uses a defaulted rating of 10000 A, not a marked one." in r02.reasons
    assert outcome.status == "pass"


def test_example_m_lower_device_rating_and_control_parts():
    _, mc, ol = tennant_parts("OL-10")
    cb = part("CB-26", sccr_a=8_000, interrupting_a=25_000)
    relay = part("CR-1", sccr_a=1_000)
    job(lines=[cb, mc, ol, (relay, "control")])

    outcome = check()

    assert outcome.computed_sccr_a == 8_000
    assert result(outcome, "R-03").status == "fail"
    assert outcome.status == "fail"


def test_other_revisions_do_not_count():
    record = job(lines=tennant_parts("OL-10"))
    low = part("OL-1", sccr_a=1_000)
    BomLine.objects.create(
        job=record, revision="B", line_number=1, part=low, quantity_required=Decimal(1),
        circuit_role="power",
    )

    assert check().computed_sccr_a == 10_000


@pytest.mark.parametrize("ul_status", ["classified", "none"])
def test_example_n_ul_status(ul_status):
    cb, mc, _ = tennant_parts()
    ol = part("OL-11", sccr_a=10_000, ul_status=ul_status)
    job(lines=[cb, mc, ol])

    outcome = check()

    r04 = result(outcome, "R-04")
    assert r04.status == "fail"
    assert any("OL-11" in reason for reason in r04.reasons)


def test_example_n_control_part_status_not_checked():
    relay = part("CR-2", sccr_a=1_000, ul_status="none")
    job(lines=[*tennant_parts("OL-10"), (relay, "control")])

    assert result(check(), "R-04").status == "pass"


def test_example_o_envelope_within_limits():
    fam = family("SB", "UL 891", max_voltage_v=REQUIRED_VOLTAGE_V, max_sccr_a=10_000)
    job(lines=tennant_parts("OL-10"), fam=fam)

    outcome = check()

    assert result(outcome, "R-05").status == "pass"
    assert outcome.status == "pass"


@pytest.mark.parametrize("max_voltage_v, max_sccr_a", [
    (REQUIRED_VOLTAGE_V, 9_999),
    (REQUIRED_VOLTAGE_V - 1, 10_000),
])
def test_example_o_envelope_exceeded(max_voltage_v, max_sccr_a):
    fam = family("SB", "UL 891", max_voltage_v=max_voltage_v, max_sccr_a=max_sccr_a)
    job(lines=tennant_parts("OL-10"), fam=fam)

    outcome = check()

    assert result(outcome, "R-05").status == "fail"
    assert outcome.status == "fail"


@pytest.mark.parametrize("max_voltage_v, max_sccr_a", [
    (None, 10_000),
    (REQUIRED_VOLTAGE_V, None),
])
def test_example_o_empty_switchboard_envelope(max_voltage_v, max_sccr_a):
    fam = family("SB", "UL 891", max_voltage_v=max_voltage_v, max_sccr_a=max_sccr_a)
    job(lines=tennant_parts("OL-10"), fam=fam)

    assert result(check(), "R-05").status == "needs_review"


def test_example_o_no_envelope_not_applicable():
    job(lines=tennant_parts("OL-10"), fam=family("CP", "UL 508A"))

    r05 = result(check(), "R-05")
    assert r05.status == "not_applicable"
    assert r05.reasons


def test_example_o_partial_envelope_on_other_family_within_limit():
    fam = family("PB", "UL 67", max_sccr_a=10_000)
    job(lines=tennant_parts("OL-10"), fam=fam)

    assert result(check(), "R-05").status == "pass"


def test_example_o_partial_envelope_on_other_family_is_checked():
    fam = family("PB", "UL 67", max_sccr_a=9_999)
    job(lines=tennant_parts("OL-10"), fam=fam)

    assert result(check(), "R-05").status == "fail"


def _pending_only(component):
    line = PurchaseOrderLine.objects.create(
        po_number="PO-1", line_number=1, part=component, quantity_open=Decimal(0),
        requested_date=AS_OF,
        promised_date=AS_OF,
    )
    receipt("RC-1", line, 1, "pending")


def test_example_p_pending_receipt_on_power_line():
    cb, mc, _ = tennant_parts()
    ol = part("OL-12", sccr_a=10_000, stock=None)
    _pending_only(ol)
    job(lines=[cb, mc, ol])

    outcome = check()

    r06 = result(outcome, "R-06")
    assert r06.status == "needs_review"
    assert any("OL-12" in reason for reason in r06.reasons)
    assert outcome.status == "needs_review"


def test_example_p_pending_receipt_on_control_line():
    relay = part("CR-3", sccr_a=1_000, stock=None)
    _pending_only(relay)
    job(lines=[*tennant_parts("OL-10"), (relay, "control")])

    assert result(check(), "R-06").status == "pass"


@pytest.mark.parametrize("changes, words", [
    ({"drawing_revision": "B"}, "drawing"),
    ({"design_revision": False}, "design revision"),
    ({"design_revision": "B"}, "design revision"),
    ({"routing": False}, "routing"),
])
def test_example_q_revision_mismatches(changes, words):
    job(lines=tennant_parts("OL-10"), **changes)

    r07 = result(check(), "R-07")
    assert r07.status == "fail"
    assert any(words in reason.lower() for reason in r07.reasons)


def test_example_q_no_bill_of_materials():
    job(lines=[])

    outcome = check()

    r07 = result(outcome, "R-07")
    assert r07.status == "fail"
    assert any("bill of materials" in reason.lower() for reason in r07.reasons)
    assert outcome.status == "fail"


def test_example_r_combination_rated():
    _, mc, ol = tennant_parts("OL-10")
    cb = part("CB-27", basis="unknown", interrupting_a=25_000, combination_rated=True)
    job(lines=[cb, mc, ol])

    outcome = check()

    r08 = result(outcome, "R-08")
    assert r08.status == "needs_review"
    assert any("CB-27" in reason for reason in r08.reasons)
    assert outcome.status == "needs_review"


def test_example_r_combination_rated_control_part_ignored():
    relay = part("CR-4", sccr_a=1_000, combination_rated=True)
    job(lines=[*tennant_parts("OL-10"), (relay, "control")])

    assert result(check(), "R-08").status == "pass"


def test_no_power_circuit_parts_needs_review():
    relay = part("CR-5", sccr_a=1_000)
    job(lines=[(relay, "control")])

    outcome = check()

    assert outcome.computed_sccr_a is None
    assert result(outcome, "R-01").status == "needs_review"
    assert result(outcome, "R-03").status == "needs_review"


def test_every_result_has_reasons():
    job("J-80", lines=tennant_parts("OL-10"))
    job("J-81", lines=[])

    for outcome in compliance.evaluate(AS_OF, rules=reviewed_rules()):
        for r in outcome.results:
            assert r.reasons, f"{outcome.job_number} {r.rule_id} has no reasons"


def test_job_status_precedence():
    # Fail beats needs review: R-03 fails and R-08 needs review.
    cb = part("CB-28", basis="unknown", interrupting_a=25_000, combination_rated=True)
    mc = part("MC-10", sccr_a=10_000)
    ol = part("OL-5", sccr_a=5_000)
    job(lines=[cb, mc, ol])

    outcome = check()

    assert result(outcome, "R-08").status == "needs_review"
    assert result(outcome, "R-03").status == "fail"
    assert outcome.status == "fail"


def test_evaluate_covers_every_job_in_allocation_order():
    job("J-80", lines=[], priority=2)
    job("J-81", lines=tennant_parts("OL-10"), priority=1)

    assert [o.job_number for o in compliance.evaluate(AS_OF)] == ["J-81", "J-80"]


def test_unknown_job_raises():
    with pytest.raises(compliance.UnknownJob):
        compliance.job_compliance("J-404", AS_OF)


def test_rule_file_matches_engine():
    job(lines=tennant_parts("OL-10"))
    file_ids = [rule["id"] for rule in json.loads(RULE_FILE.read_text())["rules"]]

    assert list(compliance.CHECKS) == file_ids
    assert [rule.id for rule in compliance.load_rules()] == file_ids
    assert [r.rule_id for r in check().results] == file_ids


def test_rules_reviewed_by_graham():
    rules = json.loads(RULE_FILE.read_text())["rules"]

    assert [rule["id"] for rule in rules] == [f"R-0{n}" for n in range(1, 10)]
    for rule in rules:
        assert set(rule) == {
            "id", "title", "statement", "source", "proposed_by", "reviewer", "reviewed_on",
            "status",
        }
        assert rule["statement"] and rule["source"] and rule["title"]
        # Graham approved R-01 to R-08 (D-049) and R-09 (D-077) on 2026-12-11.
        assert rule["status"] == "reviewed"
        assert rule["reviewer"] == "Graham" and rule["reviewed_on"] == "2026-12-11"

    # Who proposed each rule (D-060): Graham's decisions, or defaults the agent chose.
    assert [rule["proposed_by"] for rule in rules] == [
        "Graham", "Graham", "Graham", "Agent default", "Agent default", "Agent default",
        "Agent default", "Graham", "Agent default",
    ]


def test_walkthrough_copy_has_only_r09_unreviewed(tmp_path):
    copy = json.loads(write_rules_with_r09_unreviewed(tmp_path / "rules.json").read_text())

    committed = json.loads(RULE_FILE.read_text())
    assert [r["status"] for r in copy["rules"]] == ["reviewed"] * 8 + ["unreviewed"]
    assert [r["statement"] for r in copy["rules"]] == [r["statement"] for r in committed["rules"]]
