import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, MagicMock

from django.core.cache.backends.filebased import FileBasedCache
from django.test import TestCase, override_settings

from .business_map import locate
from .models import Business


class BusinessMapTests(TestCase):
    def setUp(self):
        self.business = Business.objects.create(name='Mapa teste', status='active', street='Rua São Bento', number='100', city='Araraquara', state='SP')
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cache = FileBasedCache(self.directory.name, {})

    def provider(self, city='Araraquara', precision='ROOFTOP'):
        return {'status': 'OK', 'results': [{'address_components': [{'long_name': city, 'types': ['administrative_area_level_2']}], 'geometry': {'location_type': precision, 'location': {'lat': -21.79, 'lng': -48.17}}}]}

    def mock_response(self, data):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(data).encode()
        return response

    @patch('core.business_map.urlopen')
    def test_address_cache_reused_and_invalidated_by_address_edit(self, call):
        call.return_value = self.mock_response(self.provider())
        self.assertEqual(locate(self.business, 'test', self.cache)['lat'], -21.79)
        locate(self.business, 'test', self.cache)
        self.assertEqual(call.call_count, 1)
        self.business.number = '200'
        locate(self.business, 'test', self.cache)
        self.assertEqual(call.call_count, 2)

    @patch('core.business_map.urlopen')
    def test_wrong_city_and_city_center_are_not_used_as_business_positions(self, call):
        for data in [self.provider(city='São Paulo'), self.provider(precision='APPROXIMATE')]:
            self.cache.clear()
            call.return_value = self.mock_response(data)
            self.assertIsNone(locate(self.business, 'test', self.cache))

    @patch('core.business_map.urlopen')
    def test_address_without_number_does_not_call_google(self, call):
        self.business.number = 's/n'
        self.assertIsNone(locate(self.business, 'test', self.cache))
        call.assert_not_called()

    @patch('core.business_map.configuration', return_value={'GOOGLE_MAPS_API_KEY': 'browser-key', 'GOOGLE_MAPS_MAP_ID': ''})
    @patch('core.business_map.locate', return_value={'lat': -21.79, 'lng': -48.17})
    def test_only_published_businesses_can_be_geocoded(self, locate_mock, config):
        draft = Business.objects.create(name='Rascunho', status='draft')
        response = self.client.get('/api/map/locations/', {'ids': f'{self.business.pk},{draft.pk}'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.json()['locations']), [str(self.business.pk)])
        self.assertEqual(locate_mock.call_count, 1)

    def test_batch_is_bounded_and_rejects_arbitrary_queries(self):
        for ids in ['', 'abc', ','.join(str(i) for i in range(101)), '9' * 20]:
            self.assertEqual(self.client.get('/api/map/locations/', {'ids': ids}).status_code, 400)

    @patch('core.business_map.configuration', return_value={'GOOGLE_MAPS_API_KEY': '', 'GOOGLE_MAPS_MAP_ID': ''})
    def test_missing_configuration_has_graceful_service_error(self, config):
        self.assertEqual(self.client.get('/api/map/locations/', {'ids': self.business.pk}).status_code, 503)
