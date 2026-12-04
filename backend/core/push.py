import json
import os
import logging

from pywebpush import WebPushException, webpush
from requests.exceptions import RequestException

from .models import PushSubscription


logger = logging.getLogger(__name__)


def send_notification_push(notification, *, endpoint=None):
    result = {'sent': 0, 'failed': 0, 'expired': 0, 'configured': False}
    private_key = os.environ.get("WEBPUSH_VAPID_PRIVATE_KEY", "")
    subject = os.environ.get(
        "WEBPUSH_VAPID_SUBJECT", "mailto:admin@guiacomararaquara.com.br"
    )
    if not private_key:
        return result
    result['configured'] = True

    subscriptions = PushSubscription.objects.filter(is_active=True, user__is_active=True, user__is_staff=True)
    if notification.recipient_id:
        subscriptions = subscriptions.filter(user_id=notification.recipient_id)
    if endpoint is not None:
        subscriptions = subscriptions.filter(endpoint=endpoint)

    payload = json.dumps(
        {
            "title": notification.title,
            "body": notification.message,
            "url": notification.url or "/backoffice",
            "tag": notification.unique_key,
            "icon": "/assets/brand-logo.png",
        }
    )
    for subscription in subscriptions.iterator():
        try:
            webpush(
                subscription_info={
                    "endpoint": subscription.endpoint,
                    "keys": {
                        "p256dh": subscription.p256dh,
                        "auth": subscription.auth,
                    },
                },
                data=payload,
                vapid_private_key=private_key,
                vapid_claims={"sub": subject},
                ttl=86400,
                timeout=10,
            )
            result['sent'] += 1
        except (WebPushException, RequestException, ValueError, TypeError) as error:
            result['failed'] += 1
            # Do not log the endpoint, subscription keys or provider response.
            logger.warning('Push delivery failed: %s', type(error).__name__)
            response = getattr(error, "response", None)
            if response is not None and response.status_code in {404, 410}:
                subscription.is_active = False
                subscription.save(update_fields=("is_active", "updated_at"))
                result['expired'] += 1
    return result
