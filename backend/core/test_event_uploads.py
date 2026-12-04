import base64
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import Event

PNG = 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'x' * 5000).decode()


class EventUploadsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user('event-manager', is_staff=True))
        self.payload = {'title':'Local event', 'location':'Café', 'description':'Event details',
                        'street':'Rua Um', 'number':'10', 'city':'Araraquara', 'state':'SP',
                        'action_url':'https://example.com/tickets', 'image_url':PNG,
                        'gallery_images':[PNG, PNG, PNG], 'is_published':True}

    def test_upload_serve_edit_and_preserve_images(self):
        response = self.client.post('/api/backoffice/events/', self.payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        identifier = response.data['id']
        path = f'/api/backoffice/events/{identifier}/'
        row = self.client.get(path).data
        self.assertNotIn(b'data:image', self.client.get('/api/backoffice/events/').content)
        response = self.client.patch(path, {'title':'Renamed', 'image_url':row['image_url'], 'gallery_images':row['gallery_images'][::-1]}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        event = Event.objects.get(pk=identifier)
        self.assertEqual(event.image_url, PNG)
        self.assertEqual(event.gallery_images, [PNG]*3)
        public = APIClient().get(f'/api/events/{identifier}/')
        self.assertEqual(public.status_code, 200)
        self.assertNotIn(b'data:image', public.content)
        self.assertIn('Rua Um', public.data['address'])
        for url in [public.data['image_url'], *public.data['gallery_images']]:
            parsed = urlsplit(url)
            self.assertEqual(APIClient().get(parsed.path+'?'+parsed.query).content, base64.b64decode(PNG.split(',')[1]))
        self.client.patch(path, {'is_published':False}, format='json')
        self.assertEqual(APIClient().get(f'/api/events/{identifier}/cover/').status_code, 404)
        parsed = urlsplit(row['image_url'])
        self.assertIn(APIClient().get(parsed.path).status_code, (401,403))
        self.assertEqual(self.client.get(parsed.path).status_code, 200)

    def test_gallery_limit_invalid_upload_and_image_removal(self):
        for payload in [dict(self.payload, gallery_images=[PNG]*4), dict(self.payload, image_url='data:image/png;base64,aW52YWxpZA==')]:
            self.assertEqual(self.client.post('/api/backoffice/events/', payload, format='json').status_code,400)
        row = self.client.post('/api/backoffice/events/', self.payload, format='json').data
        self.assertEqual(self.client.patch(f"/api/backoffice/events/{row['id']}/", {'image_url':'','gallery_images':[]}, format='json').status_code,200)
        event = Event.objects.get(pk=row['id'])
        self.assertEqual(event.image_url,'')
        self.assertEqual(event.gallery_images,[])
