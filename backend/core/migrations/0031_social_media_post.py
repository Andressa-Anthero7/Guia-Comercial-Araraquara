from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0030_social_media_share_text")]

    operations = [
        migrations.CreateModel(
            name="SocialMediaPost",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("caption", models.TextField(blank=True)),
                ("cta_text", models.CharField(max_length=100)),
                ("cta_url", models.URLField(blank=True, max_length=500)),
                ("image_data", models.TextField()),
                ("share_count", models.PositiveIntegerField(default=0)),
                ("last_shared_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-updated_at", "-pk"]},
        ),
    ]
