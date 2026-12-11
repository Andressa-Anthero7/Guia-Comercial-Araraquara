import uuid
from core.db_defaults import RandomUUIDDefault

from django.db import migrations, models


def assign_route_uuids(apps, schema_editor):
    for name in ("Business", "Advertisement"):
        rows = apps.get_model("core", name).objects.using(schema_editor.connection.alias)
        while batch := list(rows.filter(route_uuid__isnull=True).only("pk").order_by("pk")[:500]):
            for row in batch:
                row.route_uuid = uuid.uuid4()
            rows.bulk_update(batch, ["route_uuid"])


class Migration(migrations.Migration):
    dependencies = [("core", "0035_advertisement_draft_before_business")]
    operations = [
        migrations.AddField(model_name=name, name="route_uuid", field=models.UUIDField(null=True))
        for name in ("business", "advertisement")
    ] + [
        migrations.RunPython(assign_route_uuids, migrations.RunPython.noop),
    ] + [
        migrations.AlterField(
            model_name=name, name="route_uuid",
            field=models.UUIDField(default=uuid.uuid4, db_default=RandomUUIDDefault(), unique=True, editable=False),
        )
        for name in ("business", "advertisement")
    ]
