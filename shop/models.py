"""ERP-shaped records the release check reads. All data is synthetic.

These mirror what an ERP holds; the tool never edits them except through the import adapter.
Ratings are whole amperes or volts, named with an _a or _v suffix so kA and A cannot be mixed up.
Quantities and hours are decimals.
"""

from django.db import models

QTY = {"max_digits": 12, "decimal_places": 3}


class AssemblyFamily(models.Model):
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


class Component(models.Model):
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


class Job(models.Model):
    job_number = models.CharField(max_length=40, unique=True)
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


class BomLine(models.Model):
    class CircuitRole(models.TextChoices):
        POWER = "power", "Power circuit"
        CONTROL = "control", "Control circuit"

    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    revision = models.CharField(max_length=10)
    line_number = models.PositiveIntegerField()
    part = models.ForeignKey(Component, on_delete=models.PROTECT)
    quantity = models.DecimalField(**QTY)
    circuit_role = models.CharField(max_length=10, choices=CircuitRole.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["job", "revision", "line_number"], name="unique_bom_line"
            )
        ]

    def __str__(self):
        return f"{self.job} rev {self.revision} line {self.line_number}"


class RoutingStep(models.Model):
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


class Stock(models.Model):
    part = models.OneToOneField(Component, on_delete=models.PROTECT)
    quantity_on_hand = models.DecimalField(**QTY)

    def __str__(self):
        return f"{self.part} on hand"


class PurchaseOrderLine(models.Model):
    po_number = models.CharField(max_length=40)
    line_number = models.PositiveIntegerField()
    part = models.ForeignKey(Component, on_delete=models.PROTECT)
    quantity_open = models.DecimalField(**QTY)
    promise_date = models.DateField()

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
    quantity = models.DecimalField(**QTY)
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
