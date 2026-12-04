"""Private cron runner: send each minute; reminders once daily after 09:00 Sao Paulo."""
import fcntl
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shlex
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

os.umask(0o077)
root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
ops = Path.home() / 'operations'
lock = (ops / 'email.lock').open('a')
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    raise SystemExit(0)
logger = logging.getLogger('email-automation')
logger.setLevel(logging.INFO)
logger.addHandler(RotatingFileHandler(ops / 'email.log', maxBytes=1048576, backupCount=3))
try:
    for line in (root.parent / '.env').read_text().splitlines():
        name, sep, value = line.strip().removeprefix('export ').partition('=')
        if sep and name and not name.startswith('#'):
            parts = shlex.split(value, comments=True)
            if parts:
                os.environ[name.strip()] = parts[0]
    for line in (root.parent / 'etc/uwsgi/uwsgi.ini').read_text().splitlines():
        key, sep, value = line.strip().partition('=')
        if sep and key.strip() == 'env':
            name, _, value = value.strip().partition('=')
            os.environ[name] = value.strip()
    os.environ['DJANGO_SETTINGS_MODULE'] = 'project.settings'
    os.chdir(root)
    sys.path.insert(0, str(root))
    import django
    django.setup()
    from django.conf import settings
    from django.db.models import Count
    from core.email_queue import process_outbox
    from core.email_reminders import queue_reminders
    from core.models import TransactionalEmail
    now = datetime.now(ZoneInfo('America/Sao_Paulo'))
    result = {'at': now.isoformat(), 'events_enabled': settings.GCA_EMAIL_EVENTS_ENABLED,
              'delivery_enabled': settings.GCA_EMAIL_DELIVERY_ENABLED}
    if settings.GCA_EMAIL_EVENTS_ENABLED and settings.GCA_EMAIL_DELIVERY_ENABLED:
        stamp = ops / 'email-reminders-date.txt'
        today = now.date().isoformat()
        if now.hour >= 9 and (not stamp.exists() or stamp.read_text() != today):
            result['reminders_queued'] = queue_reminders(now.date())
            staged = stamp.with_suffix('.tmp')
            staged.write_text(today)
            staged.replace(stamp)
        result['delivery'] = process_outbox(100)
    result['queue'] = list(TransactionalEmail.objects.values('status').annotate(count=Count('id')))
    staged = ops / 'email-last-run.tmp'
    staged.write_text(json.dumps(result))
    staged.replace(ops / 'email-last-run.json')
    logger.info(json.dumps(result))
except Exception as error:
    logger.error(json.dumps({'error': type(error).__name__, 'at': datetime.now().isoformat()}))
    raise SystemExit(1)
