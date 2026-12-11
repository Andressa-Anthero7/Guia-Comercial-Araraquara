import uuid

from django.db import migrations, models
from core.db_defaults import RandomUUIDDefault


class Migration(migrations.Migration):
    dependencies = [('core', '0036_advertisement_route_uuids')]
    operations = [
        migrations.AlterField(
            model_name=name,
            name='route_uuid',
            field=models.UUIDField(default=uuid.uuid4, db_default=RandomUUIDDefault(), unique=True, editable=False),
        )
        for name in ('business', 'advertisement')
    ]
