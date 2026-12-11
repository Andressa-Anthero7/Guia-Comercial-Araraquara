from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0032_add_business_hourly_metric"),
    ]

    operations = [
        migrations.AddField(
            model_name="guidevisit",
            name="visitor_hash",
            field=models.CharField(blank=True, db_index=True, default="", max_length=64),
        ),
    ]
