"""Issue/revoke an expiring SOL audit session; capture prepare output privately."""
import json
import os
from pathlib import Path
import shlex
import sys

os.umask(0o077)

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

from django.contrib.auth import get_user_model, SESSION_KEY, BACKEND_SESSION_KEY, HASH_SESSION_KEY
from django.contrib.sessions.backends.db import SessionStore
from django.core.serializers.json import DjangoJSONEncoder
from core.models import Advertiser
from core.serializers import AdvertiserSerializer, BackofficeBusinessSerializer
state_path=Path.home()/'deploy-backups/sol-portal-audit-session.json'
if sys.argv[1]=='prepare':
 assert not state_path.exists(), 'Previous audit session requires cleanup'
 user=get_user_model().objects.get(username='sol.automotivo',is_active=True,is_staff=False)
 profile=Advertiser.objects.get(user=user,status='active')
 session=SessionStore()
 session[SESSION_KEY]=str(user.pk)
 session[BACKEND_SESSION_KEY]='django.contrib.auth.backends.ModelBackend'
 session[HASH_SESSION_KEY]=user.get_session_auth_hash()
 session.set_expiry(3600)
 session.save()
 state={'session':session.session_key,'profile':dict(Advertiser.objects.filter(pk=profile.pk).values().get()),'password_hash':user.password}
 state_path.write_text(json.dumps(state,cls=DjangoJSONEncoder))
 state_path.chmod(0o600)
 print(json.dumps({'session':session.session_key,'advertiser':AdvertiserSerializer(profile).data,'businesses':BackofficeBusinessSerializer(profile.businesses.all(),many=True).data},cls=DjangoJSONEncoder))
elif sys.argv[1]=='cleanup':
 state=json.loads(state_path.read_text())
 SessionStore(session_key=state['session']).delete()
 user=get_user_model().objects.get(username='sol.automotivo')
 current=json.loads(json.dumps(Advertiser.objects.filter(pk=state['profile']['id']).values().get(),cls=DjangoJSONEncoder))
 assert current==state['profile'], 'Profile changed during audit'
 assert user.password==state['password_hash'], 'Password changed'
 state_path.unlink()
 print(json.dumps({'temporary_session_removed':True,'profile_unchanged':True,'password_unchanged':True}))
