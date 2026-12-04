import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0027_business_audience_survey"),
    ]

    operations = [
        migrations.CreateModel(
            name="FeaturedDirectoryRotation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("selection_key", models.CharField(max_length=64, unique=True)),
                ("business_ids", models.JSONField(default=list)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "indexes": [models.Index(fields=["created_at"], name="featured_rotation_created_idx")],
            },
        ),
        migrations.CreateModel(
            name="BusinessFeaturedExposure",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField()),
                ("count", models.PositiveIntegerField(default=0)),
                ("business", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="featured_exposures", to="core.business")),
            ],
            options={
                "indexes": [models.Index(fields=["day", "business"], name="featured_exp_day_biz_idx")],
                "constraints": [models.UniqueConstraint(fields=("business", "day"), name="unique_business_featured_exposure_day")],
            },
        ),
    ]
