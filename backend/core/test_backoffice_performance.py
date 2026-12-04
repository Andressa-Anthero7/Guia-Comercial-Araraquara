import base64
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from .models import Business, BusinessImage, Review


IMAGE = 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'x' * 10000).decode()


class BackofficePerformanceTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user('performance-manager', is_staff=True)
        self.client = APIClient()
        self.client.force_authenticate(self.staff)
        self.business = Business.objects.create(name='Private draft', status='pending', plan_type='paid', image_url=IMAGE, logo_image=IMAGE)
        self.image = BusinessImage.objects.create(business=self.business, image=IMAGE)
        self.path = f'/api/backoffice/businesses/{self.business.slug}/'

    def test_compact_response_and_private_images(self):
        response = self.client.get('/api/backoffice/businesses/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b'data:image', response.content)
        self.assertLess(len(response.content), 6000)
        row = response.data[0]
        for url in [row['image_url'], row['logo_image'], row['gallery_images'][0]['image']]:
            parsed = urlsplit(url)
            path = parsed.path + '?' + parsed.query
            self.assertEqual(self.client.get(path).content, base64.b64decode(IMAGE.split(',')[1]))
            self.assertIn(APIClient().get(path).status_code, (401, 403))

    def test_edit_roundtrip_keeps_stored_images_and_allows_removal(self):
        row = self.client.get(self.path).data
        response = self.client.patch(self.path, {'name': 'Renamed', 'image_url': row['image_url'], 'logo_image': row['logo_image'], 'images': [row['gallery_images'][0]['image']]}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.business.refresh_from_db()
        self.assertEqual(self.business.image_url, IMAGE)
        self.assertEqual(self.business.logo_image, IMAGE)
        self.assertEqual(self.business.images.get().image, IMAGE)
        response = self.client.patch(self.path, {'image_url': '', 'logo_image': '', 'images': []}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.business.refresh_from_db()
        self.assertEqual(self.business.image_url, '')
        self.assertEqual(self.business.logo_image, '')
        self.assertFalse(self.business.images.exists())

    def test_listing_queries_do_not_grow_with_business_count(self):
        Review.objects.create(business=self.business, author_name='Reader', rating=4, is_approved=True)
        with CaptureQueriesContext(connection) as first:
            response = self.client.get('/api/backoffice/businesses/')
        self.assertEqual(response.data[0]['rating'], 4)
        self.assertEqual(response.data[0]['reviews_count'], 1)
        for index in range(20):
            Business.objects.create(name=f'Business {index}')
        with CaptureQueriesContext(connection) as larger:
            response = self.client.get('/api/backoffice/businesses/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(first), len(larger))
        self.assertLessEqual(len(larger), 8)
