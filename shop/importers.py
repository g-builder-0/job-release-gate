"""Import adapter: the only way ERP-shaped records get into the database.

Each file holds one entity, as CSV (header row first) or JSON (a list of objects). Rows are
upserted on the entity's natural key, so importing the same file twice changes nothing. A row
that fails validation is rejected with its row number and reason; the other rows still load.
Row numbers match what a spreadsheet shows: in a CSV file the header is row 1, and in a JSON
file the first object is row 1.
"""

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction
from rest_framework import serializers

from shop import models as m


class ImportFileError(Exception):
    """The file as a whole cannot be imported. The message says what to change."""


@dataclass
class Rejection:
    row: int
    reason: str


@dataclass
class ImportReport:
    entity: str
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    rejected: list[Rejection] = field(default_factory=list)

    def summary(self):
        return (
            f"{self.created} created, {self.updated} updated, {self.unchanged} unchanged, "
            f"{len(self.rejected)} rejected"
        )


def _ref(model, slug_field):
    return serializers.SlugRelatedField(slug_field=slug_field, queryset=model.objects.all())


def _serializer(model, fields, refs=None, extra=None, validate=None):
    """A model serializer that checks one row; uniqueness is handled by the upsert instead."""
    attrs = {name: _ref(*target) for name, target in (refs or {}).items()}
    attrs.update(extra or {})
    if validate:
        attrs["validate"] = validate
    attrs["Meta"] = type(
        "Meta",
        (),
        {
            "model": model,
            "fields": fields,
            "validators": [],
            "extra_kwargs": {name: {"validators": []} for name in fields},
        },
    )
    return type(f"{model.__name__}Row", (serializers.ModelSerializer,), attrs)


def _validate_component(self, attrs):
    has_value = attrs.get("sccr_a") is not None
    if attrs.get("sccr_basis") == m.Component.RatingBasis.UNKNOWN and has_value:
        raise serializers.ValidationError(
            {"sccr_a": "Leave this empty when sccr_basis is unknown."}
        )
    if attrs.get("sccr_basis") != m.Component.RatingBasis.UNKNOWN and not has_value:
        raise serializers.ValidationError(
            {"sccr_a": "Give the rating in amperes, or set sccr_basis to unknown."}
        )
    return attrs


def _validate_receipt(self, attrs):
    po_number, line_number = attrs.pop("po_number"), attrs.pop("po_line_number")
    po_line = m.PurchaseOrderLine.objects.filter(
        po_number=po_number, line_number=line_number
    ).first()
    if po_line is None:
        raise serializers.ValidationError(
            {"po_line_number": f"No purchase-order line {po_number} line {line_number}."}
        )
    attrs["po_line"] = po_line
    return attrs


@dataclass(frozen=True)
class Entity:
    model: type
    serializer: type
    key: tuple[str, ...]
    # Checks beyond each column's own: (columns, plain rule), for the contract (D-144).
    rules: tuple[tuple[tuple[str, ...], str], ...] = ()


_JOB = {"job": (m.Job, "job_number")}
_PART = {"part": (m.Component, "part_number")}

# In dependency order: each entity refers only to entities above it.
ENTITIES = {
    "families": Entity(
        m.AssemblyFamily,
        _serializer(
            m.AssemblyFamily,
            ["code", "name", "standard", "envelope_max_current_a", "envelope_max_voltage_v",
             "envelope_max_sccr_a"],
        ),
        ("code",),
    ),
    "components": Entity(
        m.Component,
        _serializer(
            m.Component,
            ["part_number", "manufacturer", "catalog_number", "category", "ul_status",
             "voltage_rating_v", "current_rating_a", "sccr_a", "sccr_basis",
             "interrupting_rating_a", "combination_rated", "lead_time_days"],
            # Optional column: absent or empty means not combination rated (D-047).
            extra={"combination_rated": serializers.BooleanField(default=False)},
            validate=_validate_component,
        ),
        ("part_number",),
        ((("sccr_a", "sccr_basis"),
          "sccr_a is empty when sccr_basis is unknown, and given otherwise."),),
    ),
    "jobs": Entity(
        m.Job,
        _serializer(
            m.Job,
            ["job_number", "customer", "family", "required_voltage_v", "required_sccr_a",
             "promised_ship_date", "priority", "revision", "drawing_revision", "status"],
            refs={"family": (m.AssemblyFamily, "code")},
            # Required in the file, though stored jobs default to open (D-136, D-140).
            # The tool trusts the status and cannot check it, so the contract says it (D-153).
            extra={"status": serializers.ChoiceField(
                choices=m.Job.Status.choices,
                help_text="The job's true state on the shop floor. Mark a job released before "
                "work starts on it, and only after someone has read this tool's verdict: a "
                "released job gets no verdict. The import cannot check this.",
            )},
        ),
        ("job_number",),
    ),
    "revisions": Entity(
        m.DesignRevision,
        _serializer(m.DesignRevision, ["job", "revision", "eco_number"], refs=_JOB),
        ("job", "revision"),
    ),
    "bom_lines": Entity(
        m.BomLine,
        _serializer(
            m.BomLine,
            ["job", "revision", "line_number", "part", "quantity_required",
             "quantity_issued", "circuit_role"],
            refs={**_JOB, **_PART},
            extra={
                "quantity_required": serializers.DecimalField(
                    **m.QTY,
                    help_text="How many of the part the whole job calls for. It does not go down "
                    "as parts are issued.",
                ),
                # A default here, not only on the model, so a later file without it resets it
                # (D-151).
                "quantity_issued": serializers.DecimalField(
                    **m.QTY, min_value=0, default=0,
                    help_text="Total already issued to the job for this line, less returns. These "
                    "parts are no longer in quantity_on_hand.",
                ),
            },
        ),
        ("job", "revision", "line_number"),
    ),
    "routing_steps": Entity(
        m.RoutingStep,
        _serializer(
            m.RoutingStep, ["job", "revision", "sequence", "work_center", "hours"], refs=_JOB
        ),
        ("job", "revision", "sequence"),
    ),
    "stock": Entity(
        m.Stock,
        _serializer(
            m.Stock,
            ["part", "quantity_on_hand"],
            refs=_PART,
            # The tool trusts this total and cannot check it, so the contract says it (D-152).
            extra={"quantity_on_hand": serializers.DecimalField(
                **m.QTY,
                help_text="One total per part, counting only parts a job could use right now. "
                "Leave out parts that are rejected, quarantined, scrapped, already issued to a "
                "job, or received but not yet verified. Keep parts reserved for a job in the "
                "total: this tool decides which job gets them. The import cannot check this.",
            )},
        ),
        ("part",),
    ),
    "po_lines": Entity(
        m.PurchaseOrderLine,
        _serializer(
            m.PurchaseOrderLine,
            ["po_number", "line_number", "part", "quantity_open", "requested_date",
             "promised_date"],
            refs=_PART,
        ),
        ("po_number", "line_number"),
    ),
    "receipts": Entity(
        m.Receipt,
        _serializer(
            m.Receipt,
            ["receipt_number", "po_number", "po_line_number", "quantity_received",
             "received_date", "verification"],
            extra={
                "po_number": serializers.CharField(),
                "po_line_number": serializers.IntegerField(min_value=1),
                "quantity_received": serializers.DecimalField(
                    **m.QTY, help_text="How many arrived on this receipt."
                ),
            },
            validate=_validate_receipt,
        ),
        ("receipt_number",),
        ((("po_number", "po_line_number"),
          "po_number and po_line_number name a row already in po_lines."),),
    ),
    "alternates": Entity(
        m.ApprovedAlternate,
        _serializer(
            m.ApprovedAlternate,
            ["part", "substitute", "family", "approved_by", "rationale"],
            refs={
                **_PART,
                "substitute": (m.Component, "part_number"),
                "family": (m.AssemblyFamily, "code"),
            },
        ),
        ("part", "substitute", "family"),
    ),
}


def _read_rows(path):
    """Yield (row number, row). Empty strings and nulls count as missing values."""
    path = Path(path)
    if path.suffix.lower() not in (".csv", ".json"):
        raise ImportFileError(f"{path.name}: use a .csv or .json file.")
    if not path.is_file():
        raise ImportFileError(f"No file at {path}.")
    if path.suffix.lower() == ".csv":
        with open(path, newline="", encoding="utf-8-sig") as f:
            for number, row in enumerate(csv.DictReader(f), start=2):
                yield number, _drop_empty(row)
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ImportFileError(f"{path.name} is not valid JSON: {exc}.") from exc
    if not isinstance(data, list):
        raise ImportFileError(f"{path.name}: the file must be a list of objects, one per row.")
    for number, row in enumerate(data, start=1):
        yield number, _drop_empty(row) if isinstance(row, dict) else row


def _drop_empty(row):
    return {k: v for k, v in row.items() if v not in ("", None)}


def _reason(errors):
    if isinstance(errors, list):
        return "; ".join(str(e) for e in errors)
    parts = []
    for name, messages in errors.items():
        text = " ".join(str(msg) for msg in messages)
        parts.append(text if name == "non_field_errors" else f"{name}: {text}")
    return "; ".join(parts)


def _key_value(value):
    return value.pk if hasattr(value, "pk") else value


def import_file(entity_name, path):
    """Import one file of one entity and return the report."""
    entity = ENTITIES.get(entity_name)
    if entity is None:
        raise ImportFileError(
            f"Unknown entity '{entity_name}'. Use one of: {', '.join(ENTITIES)}."
        )
    report = ImportReport(entity_name)
    seen = {}
    with transaction.atomic():
        for number, row in _read_rows(path):
            if not isinstance(row, dict):
                report.rejected.append(Rejection(number, "Each row must be an object."))
                continue
            checker = entity.serializer(data=row)
            if not checker.is_valid():
                report.rejected.append(Rejection(number, _reason(checker.errors)))
                continue
            values = dict(checker.validated_data)
            key = {name: values.pop(name) for name in entity.key}
            key_tuple = tuple(_key_value(v) for v in key.values())
            if key_tuple in seen:
                report.rejected.append(
                    Rejection(number, f"{', '.join(entity.key)}: same as row {seen[key_tuple]}.")
                )
                continue
            seen[key_tuple] = number
            _upsert(entity, key, values, report)
    return report


def _upsert(entity, key, values, report):
    fields = [name for name in entity.serializer.Meta.fields if name not in entity.key]
    if entity.model is m.Receipt:
        fields = [f for f in fields if f not in ("po_number", "po_line_number")] + ["po_line"]
    values = {name: values.get(name) for name in fields}
    obj = entity.model.objects.filter(**key).first()
    if obj is None:
        entity.model.objects.create(**key, **values)
        report.created += 1
        return
    changed = {name: v for name, v in values.items() if getattr(obj, name) != v}
    if not changed:
        report.unchanged += 1
        return
    for name, v in changed.items():
        setattr(obj, name, v)
    obj.save(update_fields=list(changed))
    report.updated += 1
