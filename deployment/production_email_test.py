"""Production test account only; capture create output privately."""
import json
import os
from pathlib import Path
import secrets
import shlex
import sys

os.umask(0o077)
root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
state_path = Path.home() / 'operations/email-test-account.json'
for line in (root.parent/'.env').read_text().splitlines():
    key, sep, value = line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts = shlex.split(value, comments=True)
        if parts: os.environ[key.strip()] = parts[0]
os.environ['DJANGO_SETTINGS_MODULE'] = 'project.settings'
os.chdir(root)
sys.path.insert(0,str(root))
import django
django.setup()
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db import transaction
from core.models import Advertiser, TransactionalEmail
User = get_user_model()
action = sys.argv[1]
if action == 'create':
    assert not state_path.exists()
    email = 'alytha.corretora.graos+gca-teste@gmail.com'
    assert not User.objects.filter(email__iexact=email).exists()
    username = 'teste-email-' + secrets.token_hex(5)
    password = secrets.token_urlsafe(30)
    with transaction.atomic():
        user = User.objects.create_user(username=username,email=email,password=password)
        profile = Advertiser.objects.create(user=user,name='TESTE de e-mail GCA',contact_name='Conta de teste',email=email,status='active')
        state = dict(user_id=user.pk,profile_id=profile.pk,username=username,password=password,email=email)
        state_path.write_text(json.dumps(state))
    print(json.dumps(state))
elif action in ('status','cleanup'):
    state = json.loads(state_path.read_text())
    user = User.objects.get(pk=state['user_id'],username=state['username'],email=state['email'],is_staff=False)
    profile = Advertiser.objects.get(pk=state['profile_id'],user=user,name='TESTE de e-mail GCA')
    assert not profile.businesses.exists()
    messages = TransactionalEmail.objects.filter(recipient=state['email'])
    evidence = list(messages.values('kind','status','attempts','last_error'))
    if action == 'cleanup':
        assert not messages.filter(status='sending').exists(), 'Worker currently sending; retry cleanup later'
        with transaction.atomic():
            for session in Session.objects.iterator():
                if session.get_decoded().get('_auth_user_id') == str(user.pk): session.delete()
            messages.delete()
            profile.delete()
            user.delete()
        state_path.unlink()
    print(json.dumps({'action':action,'messages':evidence}))
