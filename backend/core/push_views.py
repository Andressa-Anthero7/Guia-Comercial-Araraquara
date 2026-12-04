"""A user-triggered delivery check, restricted to the current staff device."""
from types import SimpleNamespace
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from .models import PushSubscription
from .push import send_notification_push


class PushTestThrottle(UserRateThrottle):
    scope = 'push_test'
    rate = '5/minute'


@api_view(['POST'])
@permission_classes([IsAdminUser])
@throttle_classes([PushTestThrottle])
def push_test(request):
    endpoint = request.data.get('endpoint')
    if not isinstance(endpoint, str) or not endpoint:
        return Response({'detail': 'Ative as notificações neste dispositivo primeiro.'}, status=400)
    if not PushSubscription.objects.filter(user=request.user, endpoint=endpoint, is_active=True).exists():
        return Response({'detail': 'Este dispositivo não está ativo para sua conta. Ative novamente.'}, status=400)
    notification = SimpleNamespace(recipient_id=request.user.pk, title='Teste de notificações',
        message='O push do Guia Comercial Araraquara está chegando neste dispositivo.',
        url='/backoffice', unique_key='gca-push-test')
    result = send_notification_push(notification, endpoint=endpoint)
    if result['sent']:
        return Response({'detail': 'Teste enviado. Confirme se a notificação apareceu no dispositivo.', 'sent': True})
    message = ('A inscrição expirou. Desative e ative novamente neste dispositivo.' if result['expired'] else
               'O serviço de push não aceitou o teste agora. Tente novamente mais tarde.' if result['configured'] else
               'O push ainda não foi configurado no servidor.')
    return Response({'detail': message, 'sent': False}, status=503)
