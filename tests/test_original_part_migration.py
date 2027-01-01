"""Slice 25 case 12: requests stored before the original part was recorded
(docs/slices/slice-25_spec.md). All data is synthetic."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

BEFORE = [("shop", "0009_last_import")]
AFTER = [("shop", "0010_one_exact_swap")]


@pytest.mark.django_db(transaction=True)
def test_case_12_the_original_comes_from_the_audit_trail():
    executor = MigrationExecutor(connection)
    latest = [key for key in executor.loader.graph.leaf_nodes() if key[0] == "shop"]
    executor.migrate(BEFORE)
    old = executor.loader.project_state(BEFORE).apps
    try:
        numbers = _requests(old)
        executor = MigrationExecutor(connection)
        executor.migrate(AFTER)
        new = executor.loader.project_state(AFTER).apps.get_model("shop", "SubstitutionRequest")
        found = {r.pk: r.original_part.part_number for r in new.objects.all()}
        # The audit trail says CB-16, though the ERP lists CB-10 by now. With no usable audit
        # entry, all that is known is the part on the line.
        assert found == {numbers[0]: "CB-16", numbers[1]: "CB-10", numbers[2]: "CB-10"}
        new.objects.all().delete()
    finally:
        MigrationExecutor(connection).migrate(latest)


def _requests(apps):
    def get(name):
        return apps.get_model("shop", name)

    parts = {
        number: get("Component").objects.create(
            part_number=number, manufacturer="Synthetic Mfg", catalog_number=f"SYN-{number}",
            category="circuit breaker", ul_status="listed", sccr_basis="unknown",
            lead_time_days=1,
        )
        for number in ("CB-16", "CB-25", "CB-10")
    }
    family = get("AssemblyFamily").objects.create(code="CP", name="Synthetic", standard="UL 508A")
    job = get("Job").objects.create(
        job_number="J-90", customer="Synthetic Customer", family=family, required_voltage_v=100,
        required_sccr_a=10000, promised_ship_date="2027-02-01", priority=1, revision="A",
        drawing_revision="A",
    )
    user = apps.get_model("accounts", "User").objects.create(username="buyer-1")
    numbers = []
    for line_number, details in enumerate((
        {"original": "CB-16"}, None, {"original": "a part that is not stored"},
    ), start=1):
        line = get("BomLine").objects.create(
            job=job, revision="A", line_number=line_number, part=parts["CB-10"],
            quantity_required=1, circuit_role="power",
        )
        request = get("SubstitutionRequest").objects.create(
            bom_line=line, substitute=parts["CB-25"], reason="r", requested_by=user,
        )
        numbers.append(request.pk)
        if details:
            get("AuditEvent").objects.create(
                actor="buyer-1", action="substitution_requested",
                target=f"substitution {request.pk}", details=details,
            )
    return numbers
