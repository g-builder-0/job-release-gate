"""Import adapter: the only way ERP-shaped records get into the database.

The ERP sends a complete set: a folder with one file for each entity, as CSV (headings first) or
JSON (a list of objects). Either the whole set is imported, in one transaction, or nothing is
(D-181). Each file is the complete list of its records, so a record that is no longer in the files
is no longer used (D-175, D-190), except for the days in hours_worked (D-201). Importing the same
set twice changes nothing.

Row numbers match what a spreadsheet shows: in a CSV file the headings are row 1, and in a JSON
file the first object is row 1.
"""

import csv
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction
from rest_framework import serializers

from shop import capacity
from shop import models as m

MAX_WHOLE_NUMBER = 2**63 - 1  # the largest the database column holds


class ImportRefused(Exception):
    """Nothing was imported. `problems` says everything that has to change."""

    def __init__(self, problems):
        super().__init__("\n".join(problems))
        self.problems = problems


class _BadFile(Exception):
    """One file cannot be read. The message says what to change."""


@dataclass
class ImportReport:
    entity: str
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    gone: list[str] = field(default_factory=list)  # no longer in the files
    stored: set[int] = field(default_factory=set)  # the ids of the records in this file

    def summary(self):
        counts = f"{self.created} new, {self.updated} changed, {self.unchanged} unchanged"
        if self.gone:
            names = ", ".join(self.gone)
            counts += f", {len(self.gone)} no longer in the files: {names}"
        return counts


class AboveZeroField(serializers.DecimalField):
    """A decimal that must be more than 0 (D-176, D-178)."""

    default_error_messages = {"not_above_zero": "Give a number more than 0."}

    def validate_precision(self, value):
        value = super().validate_precision(value)
        if value <= 0:
            self.fail("not_above_zero")
        return value


class NumberOrNoneField(serializers.Field):
    """A whole number, or the word `none` where there is no such limit or rating. A blank could
    mean either "none" or "forgotten", so it is refused (D-179, D-186)."""

    WANTED = "Give a whole number, 0 or more, or the word none."
    default_error_messages = {"required": WANTED, "null": WANTED, "invalid": WANTED}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.number = serializers.IntegerField(min_value=0, max_value=MAX_WHOLE_NUMBER)

    def to_internal_value(self, data):
        if data == "none":
            return None
        try:
            return self.number.run_validation(data)
        except serializers.ValidationError:
            self.fail("invalid")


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


def _validate_capacity(self, attrs):
    last_day = attrs.get("last_day")
    if last_day is not None and last_day < attrs["first_day"]:
        raise serializers.ValidationError(
            {"last_day": "Give a date on or after first_day, or leave it empty."}
        )
    return attrs


def _overlapping_periods(rows):
    """Two dated rows for one work center may not both cover the same day (D-201)."""
    problems, earlier = [], {}
    for number, row in rows:
        if row.get("last_day") is None:
            continue
        period = capacity.Period(**row)
        for other_number, other in earlier.setdefault(row["work_center"], []):
            if day := period.shared_day(other):
                problems.append((
                    number,
                    f"row {other_number} also covers {row['work_center']} on {day.isoformat()}. "
                    "Change the dates so only one of them does.",
                ))
                break
        earlier[row["work_center"]].append((number, period))
    return problems


def _validate_hours_worked(self, attrs):
    job, revision, sequence = (attrs.pop(name) for name in ("job", "revision", "sequence"))
    step = m.RoutingStep.objects.filter(job=job, revision=revision, sequence=sequence).first()
    if step is None:
        raise serializers.ValidationError(
            {"sequence": f"No routing step {sequence} for {job} revision {revision}."}
        )
    attrs["step"] = step
    return attrs


@dataclass(frozen=True)
class Entity:
    model: type
    serializer: type
    key: tuple[str, ...]  # names of model fields
    # Checks beyond each column's own: (columns, plain rule), for the contract (D-144).
    rules: tuple[tuple[tuple[str, ...], str], ...] = ()
    # No rows at all almost certainly means the export failed (D-183).
    needs_rows: bool = False
    # Entities its rows name through more than one column, which no single column shows.
    also_names: tuple[str, ...] = ()
    # Model fields that a row gives as several columns.
    spelled_as: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # A check across all of a file's rows: [(row number, values)] -> [(row number, reason)].
    check_rows: Callable | None = None
    # Records that a later file leaves out stay in use: the one exception to D-175 (D-201).
    keeps_earlier: bool = False

    def key_columns(self):
        return [column for name in self.key for column in self.spelled_as.get(name, (name,))]

    def names(self):
        """The models that this entity's rows refer to."""
        fields = self.serializer().fields.values()
        found = {f.queryset.model for f in fields if hasattr(f, "queryset")}
        return found | {ENTITIES[name].model for name in self.also_names}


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
            extra={
                "envelope_max_voltage_v": NumberOrNoneField(),
                "envelope_max_sccr_a": NumberOrNoneField(),
            },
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
            extra={
                "combination_rated": serializers.BooleanField(default=False),
                "interrupting_rating_a": NumberOrNoneField(),
            },
            validate=_validate_component,
        ),
        ("part_number",),
        ((("sccr_a", "sccr_basis"),
          "sccr_a is empty when sccr_basis is unknown, and given otherwise."),),
        needs_rows=True,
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
        needs_rows=True,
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
                "quantity_required": AboveZeroField(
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
            m.RoutingStep, ["job", "revision", "sequence", "work_center", "hours"], refs=_JOB,
            extra={"hours": AboveZeroField(max_digits=8, decimal_places=2)},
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
                **m.QTY, min_value=0,
                help_text="One total per part, counting only parts a job could use right now. "
                "Leave out parts that are rejected, quarantined, scrapped, already issued to a "
                "job, or received but not yet verified. Keep parts reserved for a job in the "
                "total: this tool decides which job gets them. The import cannot check this.",
            )},
        ),
        ("part",),
        needs_rows=True,
    ),
    "po_lines": Entity(
        m.PurchaseOrderLine,
        _serializer(
            m.PurchaseOrderLine,
            ["po_number", "line_number", "part", "quantity_open", "requested_date",
             "promised_date"],
            refs=_PART,
            extra={"quantity_open": serializers.DecimalField(
                **m.QTY, min_value=0,
                help_text="Still to be delivered. A line left out of the file is closed. Keep a "
                "fully delivered line, at 0, for as long as receipts names it.",
            )},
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
                "quantity_received": AboveZeroField(
                    **m.QTY, help_text="How many arrived on this receipt."
                ),
            },
            validate=_validate_receipt,
        ),
        ("receipt_number",),
        ((("po_number", "po_line_number"),
          "po_number and po_line_number name a row in po_lines."),),
        also_names=("po_lines",),
        spelled_as={"po_line": ("po_number", "po_line_number")},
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
    "capacity": Entity(
        m.Capacity,
        _serializer(
            m.Capacity,
            ["work_center", "first_day", "last_day", "people", "hours_per_person"],
            extra={
                "first_day": serializers.DateField(
                    help_text="The first day the row applies. The row covers Monday to Friday; it "
                    "covers a Saturday or Sunday only if all of its dates are on a weekend.",
                ),
                "last_day": serializers.DateField(
                    required=False, allow_null=True,
                    help_text="The last day it applies. Missing means until further notice. A row "
                    "with a last day replaces the until-further-notice row on its dates. Keep "
                    "each row until 4 weeks after its last day: the capacity check looks back "
                    "that far.",
                ),
                "people": serializers.IntegerField(
                    min_value=0, max_value=MAX_WHOLE_NUMBER,
                    help_text="How many people work there each day. 0 means closed. Send numbers "
                    "only, never who is away or why.",
                ),
                "hours_per_person": AboveZeroField(
                    max_digits=5, decimal_places=2,
                    help_text="The hours each person works per day.",
                ),
            },
            validate=_validate_capacity,
        ),
        ("work_center", "first_day", "last_day"),
        ((("first_day", "last_day"), "last_day is missing, or is on or after first_day."),
         (("work_center", "first_day", "last_day"),
          "Two rows that both have a last_day cannot cover the same day at one work center.")),
        needs_rows=True,
        check_rows=_overlapping_periods,
    ),
    "hours_worked": Entity(
        m.HoursWorked,
        _serializer(
            m.HoursWorked,
            ["job", "revision", "sequence", "work_date", "hours_worked", "step_finished"],
            extra={
                "job": _ref(m.Job, "job_number"),
                "revision": serializers.CharField(max_length=10),
                "sequence": serializers.IntegerField(min_value=0, max_value=MAX_WHOLE_NUMBER),
                "hours_worked": serializers.DecimalField(
                    max_digits=6, decimal_places=2, min_value=0,
                    help_text="All the hours worked on the step that day. To cancel a day sent "
                    "before, send it again with 0.",
                ),
                "step_finished": serializers.BooleanField(
                    help_text="yes if the step was finished that day, otherwise no.",
                ),
            },
            validate=_validate_hours_worked,
        ),
        ("step", "work_date"),
        ((("job", "revision", "sequence"),
          "job, revision and sequence name a row in routing_steps."),),
        also_names=("routing_steps",),
        spelled_as={"step": ("job", "revision", "sequence")},
        keeps_earlier=True,
    ),
}


def _find_files(folder):
    """{entity: its file}. Every entity must have exactly one."""
    if not folder.is_dir():
        raise ImportRefused([f"No folder at {folder}. Give the folder that holds the files."])
    files, problems = {}, []
    for name in ENTITIES:
        found = [path for path in (folder / f"{name}.csv", folder / f"{name}.json")
                 if path.is_file()]
        if len(found) == 1:
            files[name] = found[0]
        elif found:
            problems.append(f"{name}: both {name}.csv and {name}.json are there. Keep one.")
        else:
            problems.append(f"{name}: the file is missing. Add {name}.csv or {name}.json.")
    if problems:
        raise ImportRefused(problems)
    return files


def _read(entity, path):
    """[(row number, row)]. Empty strings and nulls count as missing values."""
    try:
        rows = _read_csv(entity, path) if path.suffix == ".csv" else _read_json(path)
    except UnicodeDecodeError:
        raise _BadFile("save the file as UTF-8 text.") from None
    except csv.Error as exc:
        raise _BadFile(f"the file cannot be read as CSV: {exc}.") from None
    if entity.needs_rows and not rows:
        raise _BadFile(
            "the file has no rows. The ERP's export has probably failed; export it again."
        )
    return rows


def _read_csv(entity, path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headings = reader.fieldnames
        if not headings:
            raise _BadFile("the file has no column headings. Export it again.")
        required = [name for name, column in entity.serializer().fields.items() if column.required]
        absent = [name for name in required if name not in headings]
        if absent:
            columns = "column" if len(absent) == 1 else "columns"
            raise _BadFile(f"add the {columns} {', '.join(absent)}.")
        return [(number, _drop_empty(row)) for number, row in enumerate(reader, start=2)]


def _read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise _BadFile(f"the file is not valid JSON: {exc}.") from None
    if not isinstance(data, list):
        raise _BadFile("the file must be a list of objects, one for each row.")
    return [
        (number, _drop_empty(row) if isinstance(row, dict) else row)
        for number, row in enumerate(data, start=1)
    ]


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


def import_folder(folder):
    """Import a complete set of ERP files and return one report for each. If anything is wrong,
    raise ImportRefused with every problem and leave the stored data as it was."""
    files = _find_files(Path(folder))
    rows, problems = {}, []
    for name, path in files.items():
        try:
            rows[name] = _read(ENTITIES[name], path)
        except _BadFile as exc:
            problems.append(f"{path.name}: {exc}")
    if problems:
        raise ImportRefused(problems)

    with transaction.atomic():
        # Writing first takes the database's one write lock before anything is read.
        m.ErpImport.objects.create()
        kept = [e.model for e in ENTITIES.values() if issubclass(e.model, m.KeptRecord)]
        in_use = {model: set(model.objects.values_list("pk", flat=True)) for model in kept}
        for model in kept:  # so a row can only name a record that is in this set
            model.objects.update(in_last_import=False)
        reports, wrong = [], {}
        for name, entity in ENTITIES.items():
            causes = set().union(*(wrong.get(model, set()) for model in entity.names()))
            if causes:
                wrong[entity.model] = causes  # so files that depend on this one are skipped too
                problems.append(
                    f"{files[name].name}: not checked, because {' and '.join(sorted(causes))} "
                    f"{'has' if len(causes) == 1 else 'have'} wrong rows."
                )
                continue
            report, found = _import_rows(name, rows[name], in_use.get(entity.model))
            problems += [f"{files[name].name} row {number}: {reason}" for number, reason in found]
            if found:
                wrong[entity.model] = {files[name].name}
            reports.append(report)
        if problems:
            raise ImportRefused(problems)  # and undo everything above
        for report in reports:
            _drop_the_rest(report, in_use)
    return reports


def _import_rows(entity_name, rows, in_use):
    """Store one file's rows. Returns the report and the wrong rows, as (number, reason)."""
    entity = ENTITIES[entity_name]
    report, problems, seen, accepted = ImportReport(entity_name), [], {}, []
    for number, row in rows:
        if not isinstance(row, dict):
            problems.append((number, "each row must be an object."))
            continue
        checker = entity.serializer(data=row)
        if not checker.is_valid():
            problems.append((number, _reason(checker.errors)))
            continue
        values = dict(checker.validated_data)
        key = {name: values.pop(name, None) for name in entity.key}
        key_tuple = tuple(_key_value(v) for v in key.values())
        if key_tuple in seen:
            columns = ", ".join(entity.key_columns())
            problems.append((number, f"{columns}: same as row {seen[key_tuple][0]}."))
            continue
        accepted.append((number, {**key, **values}))
        seen[key_tuple] = number, _upsert(entity, key, values, report, in_use)
    if entity.check_rows:
        problems += entity.check_rows(accepted)
    report.stored = {pk for _, pk in seen.values()}
    if in_use is not None:
        entity.model.all_records.filter(pk__in=report.stored).update(in_last_import=True)
    return report, problems


def _drop_the_rest(report, in_use):
    """Name the records that are no longer in the files, and delete those nothing points to."""
    model = ENTITIES[report.entity].model
    if ENTITIES[report.entity].keeps_earlier:
        return
    if model in in_use:
        gone = model.all_records.filter(pk__in=in_use[model] - report.stored)
    else:
        gone = model.objects.exclude(pk__in=report.stored)
    report.gone = [str(record) for record in gone.select_related().order_by("pk")]
    if model not in in_use:
        gone.delete()


def _upsert(entity, key, values, report, in_use):
    """Store one row and return its record's id. A record that comes back counts as new."""
    columns = {column for spelled in entity.spelled_as.values() for column in spelled}
    fields = [*entity.serializer.Meta.fields, *entity.spelled_as]
    fields = [name for name in fields if name not in columns and name not in entity.key]
    values = {name: values.get(name) for name in fields}
    obj = entity.model._base_manager.filter(**key).first()
    if obj is None:
        report.created += 1
        return entity.model.objects.create(**key, **values).pk
    changed = {name: v for name, v in values.items() if getattr(obj, name) != v}
    if in_use is not None and obj.pk not in in_use:
        report.created += 1
    elif changed:
        report.updated += 1
    else:
        report.unchanged += 1
    for name, v in changed.items():
        setattr(obj, name, v)
    if changed:
        obj.save(update_fields=list(changed))
    return obj.pk
