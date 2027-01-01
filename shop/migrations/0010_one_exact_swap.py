"""A substitution request records the part it was made for (D-174), and an approval can be
retired (D-196)."""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def record_originals(apps, schema_editor):
    """The audit trail holds the part each request was made for. Without an entry, or if that part
    is not stored, the part now on the line is all that is known."""
    Request = apps.get_model("shop", "SubstitutionRequest")
    parts = dict(apps.get_model("shop", "Component").objects.values_list("part_number", "pk"))
    asked = {
        event.target: event.details.get("original")
        for event in apps.get_model("shop", "AuditEvent").objects.filter(
            action="substitution_requested"
        )
    }
    for request in Request.objects.select_related("bom_line"):
        original = parts.get(asked.get(f"substitution {request.pk}"))
        request.original_part_id = original or request.bom_line.part_id
        request.save(update_fields=["original_part"])


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("shop", "0009_last_import"),
    ]

    operations = [
        migrations.AddField(
            model_name="substitutionrequest",
            name="original_part",
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+",
                to="shop.component",
            ),
        ),
        migrations.RunPython(record_originals, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="substitutionrequest",
            name="original_part",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name="+", to="shop.component",
            ),
        ),
        migrations.AddField(
            model_name="substitutionrequest",
            name="confirmed_part",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="+", to="shop.component",
            ),
        ),
        migrations.AddField(
            model_name="substitutionrequest",
            name="retired_by",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="+", to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="substitutionrequest",
            name="retired_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="substitutionrequest",
            name="retirement_reason",
            field=models.TextField(blank=True),
        ),
        migrations.AlterField(
            model_name="substitutionrequest",
            name="status",
            field=models.CharField(
                choices=[
                    ("requested", "Requested"), ("approved", "Approved"),
                    ("rejected", "Rejected"), ("retired", "Retired"),
                ],
                default="requested", max_length=10,
            ),
        ),
        migrations.RemoveConstraint(
            model_name="substitutionrequest", name="one_active_substitution_per_line",
        ),
        migrations.AddConstraint(
            model_name="substitutionrequest",
            constraint=models.UniqueConstraint(
                condition=models.Q(("status__in", ["requested", "approved"])),
                fields=("bom_line", "original_part"), name="one_active_substitution_per_swap",
            ),
        ),
        migrations.AddConstraint(
            model_name="substitutionrequest",
            constraint=models.UniqueConstraint(
                condition=models.Q(("status", "approved")), fields=("bom_line",),
                name="one_approved_substitution_per_line",
            ),
        ),
    ]
