from django.db import migrations, models


def create_global_settings(apps, schema_editor):
    settings = apps.get_model("core", "GuideSocialMediaSettings")
    settings.objects.using(schema_editor.connection.alias).get_or_create(
        pk=1,
        defaults={
            "facebook_enabled": True,
            "instagram_enabled": True,
            "instagram_url": "https://www.instagram.com/guiacomararaquara/",
            "cover_image": "",
        },
    )


class Migration(migrations.Migration):
    dependencies = [("core", "0028_featured_directory_rotation")]

    operations = [
        migrations.CreateModel(
            name="GuideSocialMediaSettings",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("facebook_enabled", models.BooleanField(default=True)),
                ("instagram_enabled", models.BooleanField(default=True)),
                ("instagram_url", models.URLField(default="https://www.instagram.com/guiacomararaquara/", max_length=500)),
                ("cover_image", models.TextField(blank=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "configuração de mídias sociais do guia",
                "verbose_name_plural": "configurações de mídias sociais do guia",
            },
        ),
        migrations.RunPython(create_global_settings, migrations.RunPython.noop),
    ]
