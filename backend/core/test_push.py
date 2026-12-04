import os
from types import SimpleNamespace
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from pywebpush import WebPushException
from requests.exceptions import Timeout
from rest_framework.test import APIClient
from .models import BackofficeNotification, Business, PushSubscription, Review
from .push import send_notification_push


class PushTests(TestCase):
    def setUp(self):
        cache.clear()
        self.staff = get_user_model().objects.create_user('push-staff', is_staff=True)
        self.other = get_user_model().objects.create_user('push-other', is_staff=True)
        self.client = APIClient()
        self.client.force_authenticate(self.staff)
        self.payload = {'endpoint': 'https://push.example.com/device', 'p256dh': 'key', 'auth': 'auth'}
        self.subscription = PushSubscription.objects.create(user=self.staff, **self.payload)
        self.notification = SimpleNamespace(recipient_id=self.staff.pk, title='Teste', message='Teste', url='/backoffice', unique_key='test')

    def test_registration_can_repeat_reactivate_and_disable_only_owned_device(self):
        self.subscription.is_active = False
        self.subscription.save()
        for _ in range(2):
            response = self.client.post('/api/backoffice/push/subscription/', self.payload, format='json')
            self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(PushSubscription.objects.count(), 1)
        self.subscription.refresh_from_db()
        self.assertTrue(self.subscription.is_active)
        self.client.force_authenticate(self.other)
        self.client.delete('/api/backoffice/push/subscription/', {'endpoint': self.payload['endpoint']}, format='json')
        self.subscription.refresh_from_db()
        self.assertTrue(self.subscription.is_active)
        self.client.force_authenticate(self.staff)
        self.client.delete('/api/backoffice/push/subscription/', {'endpoint': self.payload['endpoint']}, format='json')
        self.subscription.refresh_from_db()
        self.assertFalse(self.subscription.is_active)

    @patch.dict(os.environ, {'WEBPUSH_VAPID_PRIVATE_KEY': 'test'})
    @patch('core.push.webpush')
    def test_delivery_targets_active_staff_and_uses_timeout(self, send):
        PushSubscription.objects.create(user=self.other, endpoint='https://push.example.com/other', p256dh='key', auth='auth')
        self.assertEqual(send_notification_push(self.notification)['sent'], 1)
        self.assertEqual(send.call_args.kwargs['timeout'], 10)
        self.other.is_active = False
        self.other.save()
        self.notification.recipient_id = None
        send.reset_mock()
        self.assertEqual(send_notification_push(self.notification)['sent'], 1)
        self.assertEqual(send.call_count, 1)

    @patch.dict(os.environ, {'WEBPUSH_VAPID_PRIVATE_KEY': 'test'})
    @patch('core.push.webpush')
    def test_expired_subscription_is_disabled_but_transient_failure_is_not(self, send):
        send.side_effect = Timeout('provider timeout')
        self.assertEqual(send_notification_push(self.notification)['failed'], 1)
        self.subscription.refresh_from_db()
        self.assertTrue(self.subscription.is_active)
        send.side_effect = WebPushException('expired', response=SimpleNamespace(status_code=410))
        self.assertEqual(send_notification_push(self.notification)['expired'], 1)
        self.subscription.refresh_from_db()
        self.assertFalse(self.subscription.is_active)

    @patch('core.push_views.send_notification_push')
    def test_test_message_cannot_target_another_user_and_does_not_create_feed_item(self, send):
        send.return_value = {'sent': 1, 'failed': 0, 'expired': 0, 'configured': True}
        body = {'endpoint': self.payload['endpoint']}
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post('/api/backoffice/push/test/', body, format='json').status_code, 400)
        send.assert_not_called()
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.post('/api/backoffice/push/test/', body, format='json').status_code, 200)
        self.assertEqual(send.call_args.kwargs['endpoint'], self.payload['endpoint'])
        self.assertEqual(BackofficeNotification.objects.count(), 0)
        send.return_value = {'sent': 0, 'failed': 1, 'expired': 0, 'configured': True}
        self.assertEqual(self.client.post('/api/backoffice/push/test/', body, format='json').status_code, 503)

    def test_customer_cannot_register_or_test_push(self):
        user = get_user_model().objects.create_user('push-customer')
        self.client.force_authenticate(user)
        for path in ['subscription', 'test']:
            self.assertEqual(self.client.post(f'/api/backoffice/push/{path}/', self.payload, format='json').status_code, 403)

    @patch.dict(os.environ, {'WEBPUSH_VAPID_PRIVATE_KEY': 'test'})
    @patch('core.push.webpush', side_effect=Timeout('unavailable'))
    def test_review_persists_when_push_provider_times_out(self, send):
        business = Business.objects.create(name='Push test', status='inactive')
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/api/backoffice/reviews/', {
                'business': business.pk, 'author_name': 'Teste', 'rating': 4, 'comment': 'Teste'}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Review.objects.filter(pk=response.data['id']).exists())
        self.assertEqual(BackofficeNotification.objects.get().url, f"/backoffice/gestao/reviews/{response.data['id']}")

    def test_notification_read_state_is_private_to_each_staff_user(self):
        common = BackofficeNotification.objects.create(title='Todos', message='Teste', unique_key='all')
        private = BackofficeNotification.objects.create(title='Privado', message='Teste', unique_key='private', recipient=self.other)
        self.assertEqual(self.client.post(f'/api/backoffice/notifications/{private.pk}/read/').status_code, 404)
        self.assertEqual(self.client.post('/api/backoffice/notifications/read-all/').status_code, 200)
        self.assertTrue(common.read_by.filter(pk=self.staff.pk).exists())
        self.assertFalse(common.read_by.filter(pk=self.other.pk).exists())

    def test_review_moderation_updates_public_rating_and_deletion(self):
        business = Business.objects.create(name='Avaliações', status='active')
        response = self.client.post('/api/backoffice/reviews/', {'business': business.pk, 'author_name': 'Teste', 'rating': 4, 'comment': 'Inicial'}, format='json')
        url = f"/api/backoffice/reviews/{response.data['id']}/"
        self.assertEqual(business.reviews_count, 0)
        self.assertEqual(self.client.patch(url, {'rating': 6}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'rating': 5, 'is_approved': True, 'comment': 'Revisado'}, format='json').status_code, 200)
        self.assertEqual((business.average_rating, business.reviews_count), (5, 1))
        self.client.patch(url, {'is_approved': False}, format='json')
        self.assertEqual((business.average_rating, business.reviews_count), (0, 0))
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(business.reviews.exists())
