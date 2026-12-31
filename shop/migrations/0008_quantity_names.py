"""Slice 20: quantity columns that say what they count (D-156). Stored values are kept."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0007_quantity_issued"),
    ]

    operations = [
        migrations.RenameField("bomline", "quantity", "quantity_required"),
        migrations.RenameField("receipt", "quantity", "quantity_received"),
    ]
