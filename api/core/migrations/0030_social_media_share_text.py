from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0029_guide_social_media_settings")]

    operations = [
        migrations.AddField(
            model_name="guidesocialmediasettings",
            name="share_text",
            field=models.CharField(
                default="Encontre comércios, empresas e serviços em Araraquara no Guia Comercial Araraquara.",
                max_length=300,
            ),
        ),
    ]
