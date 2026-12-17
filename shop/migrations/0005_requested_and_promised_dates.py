"""Slice 13: promise_date becomes promised_date and may be blank; requested_date is new (D-127).
A line already stored keeps its date as the promised date, and the same date becomes its
requested date (D-134)."""

from django.db import migrations, models


def copy_promised_to_requested(apps, schema_editor):
    Line = apps.get_model("shop", "PurchaseOrderLine")
    Line.objects.update(requested_date=models.F("promised_date"))


class Migration(migrations.Migration):
    dependencies = [("shop", "0004_delivery_update")]

    operations = [
        migrations.RenameField("purchaseorderline", "promise_date", "promised_date"),
        migrations.AddField(
            "purchaseorderline", "requested_date", models.DateField(null=True)
        ),
        migrations.RunPython(copy_promised_to_requested, migrations.RunPython.noop),
        migrations.AlterField(
            "purchaseorderline",
            "requested_date",
            models.DateField(help_text="The date the buyer asked the supplier for."),
        ),
        migrations.AlterField(
            "purchaseorderline",
            "promised_date",
            models.DateField(
                blank=True,
                help_text="The date the supplier confirmed; blank until then.",
                null=True,
            ),
        ),
    ]
