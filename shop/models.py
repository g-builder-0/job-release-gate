"""ERP-shaped records the release check reads. All data is synthetic.

These mirror what an ERP holds; the tool never edits them except through the import adapter.
Ratings are whole amperes or volts, named with an _a or _v suffix so kA and A cannot be mixed up.
Quantities and hours are decimals.
"""

from django.conf import settings
from django.db import models

QTY = {"max_digits": 12, "decimal_places": 3}


class InLastImport(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(in_last_import=True)


class KeptRecord(models.Model):
    """An ERP record that substitutions or delivery updates can point to, so it is kept when the
    ERP's files no longer have it (D-190, D-191). `objects`, and every list of related records,
    leave such a record out, so no screen can use one by accident. `all_records` has them all."""

    in_last_import = models.BooleanField(default=True, editable=False)

    objects = InLastImport()
    all_records = models.Manager()  # noqa: DJ012 (ruff knows only `objects` as a manager)

    class Meta:
        abstract = True


class ErpImport(models.Model):
    """One successful import of a complete set of ERP files (D-181)."""

    imported_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Import {self.imported_at:%Y-%m-%d %H:%M}"


class AssemblyFamily(KeptRecord):
    class Standard(models.TextChoices):
        UL_508A = "UL 508A", "UL 508A control panel"
        UL_891 = "UL 891", "UL 891 switchboard"
        UL_67 = "UL 67", "UL 67 panelboard"

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    standard = models.CharField(max_length=10, choices=Standard.choices)
    # The rating envelope comes from the standard. Graham supplies the values; none is assumed.
    envelope_max_current_a = models.PositiveIntegerField(null=True, blank=True)
    envelope_max_voltage_v = models.PositiveIntegerField(null=True, blank=True)
    envelope_max_sccr_a = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self):
        return self.code


class Component(KeptRecord):
    class UlStatus(models.TextChoices):
        LISTED = "listed"
        RECOGNIZED = "recognized"
        CLASSIFIED = "classified"
        NONE = "none"

    class RatingBasis(models.TextChoices):
        MARKED = "marked", "Marked on the component"
        DEFAULTED = "defaulted", "Default value applied"
        UNKNOWN = "unknown", "Unknown"

    part_number = models.CharField(max_length=40, unique=True)
    manufacturer = models.CharField(max_length=100)
    catalog_number = models.CharField(max_length=60)
    category = models.CharField(max_length=60)
    ul_status = models.CharField(max_length=12, choices=UlStatus.choices)
    voltage_rating_v = models.PositiveIntegerField(null=True, blank=True)
    current_rating_a = models.PositiveIntegerField(null=True, blank=True)
    sccr_a = models.PositiveIntegerField(null=True, blank=True)
    sccr_basis = models.CharField(max_length=10, choices=RatingBasis.choices)
    # Set only for overcurrent protective devices.
    interrupting_rating_a = models.PositiveIntegerField(null=True, blank=True)
    # A current-limiting device or one of a series-rated pair: its effect on the assembly
    # rating depends on a tested combination, which an engineer must confirm (D-038).
    combination_rated = models.BooleanField(default=False)
    lead_time_days = models.PositiveIntegerField()

    def __str__(self):
        return self.part_number


class Job(KeptRecord):
    class Status(models.TextChoices):
        # D-136: open jobs wait for release; released ones are on the floor and claim parts
        # first; complete and cancelled ones are left out.
        OPEN = "open"
        RELEASED = "released"
        COMPLETE = "complete"
        CANCELLED = "cancelled"

    job_number = models.CharField(max_length=40, unique=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    customer = models.CharField(max_length=100)
    family = models.ForeignKey(AssemblyFamily, on_delete=models.PROTECT)
    required_voltage_v = models.PositiveIntegerField()
    required_sccr_a = models.PositiveIntegerField()
    promised_ship_date = models.DateField()
    priority = models.PositiveIntegerField()
    # The revision the job is to be built at, and the revision on its drawing.
    revision = models.CharField(max_length=10)
    drawing_revision = models.CharField(max_length=10)

    def __str__(self):
        return self.job_number


class DesignRevision(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    revision = models.CharField(max_length=10)
    eco_number = models.CharField(max_length=40)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["job", "revision"], name="unique_job_revision")
        ]

    def __str__(self):
        return f"{self.job} rev {self.revision}"


class BomLine(KeptRecord):
    class CircuitRole(models.TextChoices):
        POWER = "power", "Power circuit"
        CONTROL = "control", "Control circuit"

    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    revision = models.CharField(max_length=10)
    line_number = models.PositiveIntegerField()
    part = models.ForeignKey(Component, on_delete=models.PROTECT)
    # For the whole job; it does not go down as parts are issued (D-031, D-156).
    quantity_required = models.DecimalField(**QTY)
    # Already issued to the job, so no longer in on-hand stock (D-150).
    quantity_issued = models.DecimalField(**QTY, default=0)
    circuit_role = models.CharField(max_length=10, choices=CircuitRole.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["job", "revision", "line_number"], name="unique_bom_line"
            )
        ]

    def __str__(self):
        return f"{self.job} rev {self.revision} line {self.line_number}"


class RoutingStep(KeptRecord):
    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    revision = models.CharField(max_length=10)
    sequence = models.PositiveIntegerField()
    work_center = models.CharField(max_length=60)
    hours = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["job", "revision", "sequence"], name="unique_routing_step"
            )
        ]

    def __str__(self):
        return f"{self.job} rev {self.revision} step {self.sequence}"


class Capacity(models.Model):
    """How many people work at a work center on some dates, and for how long each (D-162, D-171).
    Numbers only: nothing about who they are or why anyone is away (D-163)."""

    work_center = models.CharField(max_length=60)
    first_day = models.DateField()
    last_day = models.DateField(
        null=True, blank=True, help_text="Empty means until further notice."
    )
    people = models.PositiveIntegerField()
    hours_per_person = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["work_center", "first_day", "last_day"], name="unique_capacity_period"
            ),
            models.UniqueConstraint(
                fields=["work_center", "first_day"],
                condition=models.Q(last_day__isnull=True),
                name="unique_standing_capacity",
            ),
        ]

    def __str__(self):
        return f"{self.work_center} from {self.first_day} to {self.last_day or 'further notice'}"


class HoursWorked(models.Model):
    """The hours worked on one routing step on one day. Days stay when a later file leaves them
    out (D-201), because the capacity check looks back over them (D-172)."""

    step = models.ForeignKey(RoutingStep, on_delete=models.PROTECT, related_name="days_worked")
    work_date = models.DateField()
    hours_worked = models.DecimalField(max_digits=6, decimal_places=2)
    step_finished = models.BooleanField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["step", "work_date"], name="unique_step_day")
        ]

    def __str__(self):
        return f"{self.step} on {self.work_date}"


class AddedDays(models.Model):
    """The working days a production supervisor expects a step that has run over to still need
    (D-166 to D-168). Not an ERP record. The latest one for a step counts, and it counts down
    from from_date."""

    step = models.ForeignKey(RoutingStep, on_delete=models.PROTECT, related_name="added_days")
    days = models.PositiveIntegerField()
    from_date = models.DateField()
    reason = models.TextField()
    set_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    set_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.step}: {self.days} days from {self.from_date}"


class Stock(models.Model):
    part = models.OneToOneField(Component, on_delete=models.PROTECT)
    quantity_on_hand = models.DecimalField(**QTY)

    def __str__(self):
        return f"{self.part} on hand"


class PurchaseOrderLine(KeptRecord):
    po_number = models.CharField(max_length=40)
    line_number = models.PositiveIntegerField()
    part = models.ForeignKey(Component, on_delete=models.PROTECT)
    quantity_open = models.DecimalField(**QTY)
    requested_date = models.DateField(help_text="The date the buyer asked the supplier for.")
    promised_date = models.DateField(
        null=True, blank=True, help_text="The date the supplier confirmed; blank until then."
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["po_number", "line_number"], name="unique_po_line")
        ]

    def __str__(self):
        return f"{self.po_number} line {self.line_number}"


class Receipt(models.Model):
    class Verification(models.TextChoices):
        VERIFIED = "verified"
        PENDING = "pending"
        FAILED = "failed"

    receipt_number = models.CharField(max_length=40, unique=True)
    po_line = models.ForeignKey(PurchaseOrderLine, on_delete=models.PROTECT)
    quantity_received = models.DecimalField(**QTY)
    received_date = models.DateField()
    verification = models.CharField(max_length=10, choices=Verification.choices)

    def __str__(self):
        return self.receipt_number


class ApprovedAlternate(models.Model):
    """An engineer-approved substitute for a component, within one assembly family."""

    part = models.ForeignKey(Component, on_delete=models.PROTECT, related_name="alternates")
    substitute = models.ForeignKey(Component, on_delete=models.PROTECT, related_name="+")
    family = models.ForeignKey(AssemblyFamily, on_delete=models.PROTECT)
    approved_by = models.CharField(max_length=100)
    rationale = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["part", "substitute", "family"], name="unique_alternate"
            )
        ]

    def __str__(self):
        return f"{self.substitute} for {self.part} in {self.family}"


class SubstitutionRequest(models.Model):
    """A proposed substitute for one bill of materials line. Once approved, it is the deviation
    record: the ERP bill of materials is not edited, but coverage and compliance use the
    substitute in place of the original (D-053). It covers that one swap: if the ERP puts a
    different part on the line, it stops applying (D-173). shop/deviations.py works that out."""

    class Status(models.TextChoices):
        REQUESTED = "requested"
        APPROVED = "approved"
        REJECTED = "rejected"
        RETIRED = "retired"  # approved once, then set aside for good (D-196, D-198)

    bom_line = models.ForeignKey(BomLine, on_delete=models.PROTECT, related_name="substitutions")
    # The part on the line when the request was made (D-174).
    original_part = models.ForeignKey(Component, on_delete=models.PROTECT, related_name="+")
    substitute = models.ForeignKey(Component, on_delete=models.PROTECT, related_name="+")
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="+",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_reason = models.TextField(blank=True)
    retired_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="+",
    )
    retired_at = models.DateTimeField(null=True, blank=True)
    retirement_reason = models.TextField(blank=True)
    # The ERP's part an engineer confirmed; empty if a new substitute retired the approval.
    confirmed_part = models.ForeignKey(
        Component, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["bom_line", "original_part"],
                condition=models.Q(status__in=["requested", "approved"]),
                name="one_active_substitution_per_swap",
            ),
            models.UniqueConstraint(
                fields=["bom_line"],
                condition=models.Q(status="approved"),
                name="one_approved_substitution_per_line",
            ),
        ]

    def __str__(self):
        swap = f"{self.substitute} for {self.original_part}"
        return f"Substitution {self.pk}: {swap}, {self.bom_line}"


class RuleApproval(models.Model):
    """An in-app approval of one rule's exact statement (D-052)."""

    rule_id = models.CharField(max_length=10)
    statement = models.TextField()
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    approved_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.rule_id} approved by {self.approved_by}"


class AuditEvent(models.Model):
    """One change, recorded once and never edited or deleted (D-057)."""

    at = models.DateTimeField(auto_now_add=True)
    actor = models.CharField(max_length=150)
    action = models.CharField(max_length=40)
    target = models.CharField(max_length=100)
    details = models.JSONField(default=dict)

    class Meta:
        ordering = ["at", "pk"]

    def __str__(self):
        return f"{self.at:%Y-%m-%d %H:%M} {self.actor} {self.action} {self.target}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("Audit records cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Audit records cannot be deleted.")


class DeliveryUpdate(models.Model):
    """A signed message from a supplier or carrier about one purchase-order line (Slice 11).

    Not an ERP record: the supplier's latest date takes the place of the ERP promised date in
    coverage (D-109), but the purchase-order line itself is never changed.
    """

    class Event(models.TextChoices):
        SHIPPED = "shipped"
        NEW_DATE = "new_date"
        ARRIVED = "arrived"

    class Result(models.TextChoices):
        APPLIED = "applied"
        IGNORED = "ignored"
        FAILED = "failed"

    message_id = models.CharField(max_length=100, unique=True)
    payload = models.JSONField()
    sender = models.CharField(max_length=100, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    reference = models.CharField(max_length=100, blank=True)
    po_line = models.ForeignKey(
        PurchaseOrderLine, null=True, blank=True, on_delete=models.SET_NULL
    )
    event = models.CharField(max_length=10, blank=True)
    date = models.DateField(null=True, blank=True)
    received_at = models.DateTimeField()
    result = models.CharField(max_length=10, choices=Result.choices)
    reason = models.TextField(blank=True)
    changes = models.JSONField(default=list)

    class Meta:
        ordering = ["-received_at", "-pk"]

    def __str__(self):
        return f"{self.message_id} {self.result}"

    @classmethod
    def latest_applied(cls):
        """{purchase-order line id: the applied update with the latest sent_at} (D-112)."""
        latest = {}
        applied = cls.objects.filter(result=cls.Result.APPLIED, po_line__isnull=False)
        for update in applied.order_by("sent_at", "pk"):
            latest[update.po_line_id] = update
        return latest
