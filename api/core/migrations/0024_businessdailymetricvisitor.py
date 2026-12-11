from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0023_event_address_and_action"),
    ]

    operations = [
        migrations.CreateModel(
            name="BusinessDailyMetricVisitor",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField()),
                ("visitor_hash", models.CharField(max_length=64)),
                ("business", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="daily_metric_visitors", to="core.business")),
            ],
            options={
                "constraints": [models.UniqueConstraint(fields=("business", "day", "visitor_hash"), name="unique_business_daily_metric_visitor")],
                "indexes": [models.Index(fields=("day",), name="metric_visitor_day_idx")],
            },
        ),
    ]

