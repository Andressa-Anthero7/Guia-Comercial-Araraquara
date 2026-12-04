"""Inspect push readiness, or send one explicitly requested admin test.

No endpoints, keys or recipient addresses are printed.
"""
import importlib.metadata
import json
import os
from pathlib import Path
import shlex
import sys
from types import SimpleNamespace

root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
for line in (root.parent/'.env').read_text().splitlines():
    key,sep,value=line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts=shlex.split(value,comments=True)
        if parts: os.environ[key.strip()]=parts[0]
for line in (root.parent/'etc/uwsgi/uwsgi.ini').read_text().splitlines():
    key,sep,value=line.strip().partition('=')
    if sep and key.strip()=='env':
        name,_,content=value.strip().partition('=')
        os.environ[name]=content.strip()
os.chdir(root)
sys.path.insert(0,str(root))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
import django
django.setup()
from django.contrib.auth import get_user_model
from core.models import PushSubscription
from core.push import send_notification_push

result={'pywebpush':importlib.metadata.version('pywebpush'),
        'public_key_configured':bool(os.environ.get('WEBPUSH_VAPID_PUBLIC_KEY')),
        'private_key_configured':bool(os.environ.get('WEBPUSH_VAPID_PRIVATE_KEY')),
        'active_staff_devices':PushSubscription.objects.filter(is_active=True,user__is_active=True,user__is_staff=True).count()}
if len(sys.argv)>1 and sys.argv[1]=='verify':
    admin=get_user_model().objects.get(username='admin',is_active=True,is_staff=True)
    result['delivery']=send_notification_push(SimpleNamespace(recipient_id=admin.pk,
        title='Push do backoffice pronto', message='Teste solicitado: avaliações e notificações do Guia Comercial Araraquara.',
        url='/backoffice/gestao/reviews', unique_key='gca-release-2.3.3-test'))
print(json.dumps(result))
