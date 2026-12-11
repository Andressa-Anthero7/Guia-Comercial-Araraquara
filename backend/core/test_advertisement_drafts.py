from datetime import date
import uuid
from contextlib import nullcontext
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from .models import Advertisement


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class DraftApiTests(TestCase):
    def test_staff_can_start_distinct_drafts_without_business(self):
        client = APIClient()
        self.assertIn(client.post('/api/backoffice/advertisements/iniciar/').status_code, (401, 403))
        client.force_authenticate(get_user_model().objects.create_user('draft-manager', is_staff=True))
        responses = [client.post('/api/backoffice/advertisements/iniciar/') for _ in range(2)]
        for response in responses:
            self.assertEqual(response.status_code, 201, response.data)
            self.assertIsNone(response.data['business'])
            uuid.UUID(response.data['route_uuid'])
        self.assertNotEqual(responses[0].data['route_uuid'], responses[1].data['route_uuid'])
        draft = Advertisement.objects.get(pk=responses[0].data['id'])
        self.assertEqual(draft.status, 'draft')
        result = client.patch(f'/api/backoffice/advertisements/{draft.pk}/', {'status':'published'}, format='json')
        self.assertEqual(result.status_code, 400)


class DraftMigrationTests(TransactionTestCase):
    def test_upgrade_preserves_every_existing_column_and_assigns_unique_routes(self):
        executor = MigrationExecutor(connection)
        executor.migrate([('core', '0034_guidevisit_hour')])
        try:
            old = executor.loader.project_state([('core', '0034_guidevisit_hour')]).apps
            business = old.get_model('core', 'Business')
            ad = old.get_model('core', 'Advertisement')
            for i in range(3):
                row = business.objects.create(name=f'Preserved {i}', slug=f'preserved-{i}', status='active')
                ad.objects.create(business=row, title=f'Advertisement {i}', starts_at=date(2026, 12, 10))
            before = {name: list(old.get_model('core', name).objects.order_by('pk').values()) for name in ('Business', 'Advertisement')}
            executor = MigrationExecutor(connection)
            batch = transaction.atomic() if connection.vendor == 'postgresql' else nullcontext()
            with batch:
                executor.migrate([('core', '0037_route_uuid_database_defaults')])
            latest = executor.loader.project_state([('core', '0037_route_uuid_database_defaults')]).apps
            for name, rows in before.items():
                after = list(latest.get_model('core', name).objects.order_by('pk').values())
                self.assertEqual([{k: row[k] for k in rows[0]} for row in after], rows)
                self.assertEqual(len({row['route_uuid'] for row in after}), len(rows))
                self.assertTrue(all(row['route_uuid'] for row in after))
            # After a code-only rollback, old ORM models omit the new column.
            # The database must still accept inserts and generate valid routes.
            legacy_business = business.objects.create(name='Legacy writer', slug='legacy-writer')
            legacy_ad = ad.objects.create(business=legacy_business, title='Legacy ad', starts_at=date(2026, 12, 10))
            for name, pk in [('Business', legacy_business.pk), ('Advertisement', legacy_ad.pk)]:
                row = latest.get_model('core', name).objects.get(pk=pk)
                self.assertEqual(row.route_uuid.version, 4)
        finally:
            MigrationExecutor(connection).migrate([('core', '0037_route_uuid_database_defaults')])

    @skipUnless(connection.vendor == 'postgresql', 'PostgreSQL transactional DDL check')
    def test_failed_postgresql_batch_restores_schema_and_migration_records(self):
        MigrationExecutor(connection).migrate([('core', '0034_guidevisit_hour')])
        try:
            with self.assertRaisesRegex(RuntimeError, 'simulated failure'):
                with transaction.atomic():
                    MigrationExecutor(connection).migrate([('core', '0037_route_uuid_database_defaults')])
                    raise RuntimeError('simulated failure')
            with connection.cursor() as cursor:
                columns = connection.introspection.get_table_description(cursor, 'core_business')
                self.assertNotIn('route_uuid', [column.name for column in columns])
                cursor.execute("SELECT name FROM django_migrations WHERE app='core' AND name IN (%s,%s,%s)", [
                    '0035_advertisement_draft_before_business', '0036_advertisement_route_uuids', '0037_route_uuid_database_defaults',
                ])
                self.assertEqual(cursor.fetchall(), [])
        finally:
            MigrationExecutor(connection).migrate([('core', '0037_route_uuid_database_defaults')])
