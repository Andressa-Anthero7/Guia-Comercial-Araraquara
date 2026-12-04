"""Create/clean isolated CRUD audit records; snapshot existing rows for comparison.

Run over remote.py. prepare emits a credential: capture stdout privately.
Cleanup targets only the random prefix stored in the private server state.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import shlex
import sqlite3
import sys

ROOT = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
STATE = Path.home() / 'deploy-backups/crud-audit-20260929.json'
os.umask(0o077)
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
for line in (ROOT.parent / '.env').read_text().splitlines():
    key, sep, value = line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts = shlex.split(value, comments=True)
        if parts:
            os.environ[key.strip()] = parts[0]
os.environ['DJANGO_SETTINGS_MODULE'] = 'project.settings'
import django
django.setup()
from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from core.models import (Advertiser, Advertisement, AdvertisingPlan, AdvertisingSubscription, BackofficeNotification,
                         Business, Category, Coupon, Event, Invoice, Review, UsefulNumber)

User = get_user_model()
models = list(apps.get_app_config('core').get_models(include_auto_created=True)) + [User]

def snapshot():
    return {model._meta.label: {str(row['id']): hashlib.sha256(json.dumps(row, cls=DjangoJSONEncoder,
        sort_keys=True).encode()).hexdigest() for row in model.objects.values()} for model in models}

action = sys.argv[1]
if action == 'prepare':
    assert not STATE.exists(), 'Previous audit requires cleanup'
    prefix = 'qa-' + secrets.token_hex(6)
    backup = Path.home() / 'deploy-backups' / (prefix + '.sqlite3')
    with sqlite3.connect(settings.DATABASES['default']['NAME']) as source, sqlite3.connect(backup) as target:
        source.backup(target)
        assert target.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    state = {'prefix': prefix, 'before': snapshot(), 'backup': str(backup)}
    STATE.write_text(json.dumps(state))
    password = secrets.token_urlsafe(32)
    user = User.objects.create_superuser(username=prefix + '-admin', password=password)
    print(json.dumps({'prefix': prefix, 'username': user.username, 'password': password}))
elif action == 'cleanup':
    state = json.loads(STATE.read_text())
    prefix = state['prefix']
    assert prefix.startswith('qa-') and len(prefix) == 15
    businesses = Business.objects.filter(name__startswith=prefix + '-')
    profiles = Advertiser.objects.filter(name__startswith=prefix + '-')
    users = User.objects.filter(username__startswith=prefix + '-')
    business_ids = list(businesses.values_list('id', flat=True))
    profile_ids = list(profiles.values_list('id', flat=True))
    user_ids = list(users.values_list('id', flat=True))
    assert not businesses.exclude(status__in=['inactive', 'pending', 'draft']).exists()
    assert not profiles.exclude(email='', billing_email='').exists()
    assert not users.exclude(email='').exists()
    contracts = AdvertisingSubscription.objects.filter(business_id__in=business_ids)
    assert not contracts.exclude(advertiser_id__in=profile_ids).exists()
    assert not Invoice.objects.filter(subscription__in=contracts).exclude(description__startswith=prefix + '-').exists()
    with transaction.atomic():
        notifications = BackofficeNotification.objects.filter(message__contains=prefix)
        assert not notifications.filter(pk__in=state['before']['core.BackofficeNotification']).exists()
        notifications.delete()
        Invoice.objects.filter(subscription__in=contracts).delete()
        contracts.delete()
        Advertisement.objects.filter(business_id__in=business_ids).delete()
        Coupon.objects.filter(business_id__in=business_ids).delete()
        Review.objects.filter(business_id__in=business_ids).delete()
        profiles.delete()
        businesses.delete()
        for model, field in [(Category, 'name'), (AdvertisingPlan, 'name'), (Event, 'title'), (UsefulNumber, 'name')]:
            model.objects.filter(**{field + '__startswith': prefix + '-'}).delete()
        for session in Session.objects.iterator():
            if session.get_decoded().get('_auth_user_id') in list(map(str, user_ids)):
                session.delete()
        users.delete()
    after = snapshot()
    changed = {label: [pk for pk, digest in rows.items() if after[label].get(pk) != digest]
               for label, rows in state['before'].items()}
    changed = {label: ids for label, ids in changed.items() if ids}
    added = {label: sorted(set(rows) - set(state['before'][label])) for label, rows in after.items()}
    added = {label: ids for label, ids in added.items() if ids}
    result = {'cleanup': 'passed', 'existing_rows_changed': changed, 'additional_rows': added,
              'backup': state['backup'], 'prefix': prefix}
    STATE.with_suffix('.result.json').write_text(json.dumps(result, indent=2))
    STATE.unlink()
    print(json.dumps(result))
else:
    raise RuntimeError('Unsupported action')
