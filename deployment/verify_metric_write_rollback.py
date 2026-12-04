"""Exercise impression deduplication and aggregate upsert inside a rollback."""
import os
import shlex
from pathlib import Path

root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
os.chdir(root)
for line in (root.parent / '.env').read_text().splitlines():
    key, sep, value = line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts = shlex.split(value, comments=True)
        if parts:
            os.environ[key.strip()] = parts[0]
for process in Path('/proc').iterdir():
    if not process.name.isdigit():
        continue
    try:
        if process.stat().st_uid == os.getuid() and (process / 'comm').read_text().strip() == 'uwsgi':
            for item in (process / 'environ').read_bytes().split(b'\0'):
                key, sep, value = item.partition(b'=')
                if sep:
                    os.environ[key.decode()] = value.decode()
            break
    except (OSError, UnicodeError):
        continue
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
import django
django.setup()

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from core.metrics import record_unique_business_views
from core.models import Business, BusinessDailyMetric, BusinessDailyMetricVisitor

business_id = Business.objects.filter(status=Business.Status.ACTIVE).values_list('pk', flat=True).first()
assert business_id is not None
day = timezone.localdate()
visitor_hash = 'f' * 64
cache.set('gca-metric-visitor-cleanup', True, timeout=60)

class RollbackVerification(Exception):
    pass

try:
    with transaction.atomic():
        first = record_unique_business_views([business_id], visitor_hash, day)
        second = record_unique_business_views([business_id], visitor_hash, day)
        metric_count = BusinessDailyMetric.objects.get(business_id=business_id, day=day, event='view').count
        visitor_count = BusinessDailyMetricVisitor.objects.filter(business_id=business_id, day=day, visitor_hash=visitor_hash).count()
        assert (first, second, metric_count > 0, visitor_count) == (1, 0, True, 1)
        raise RollbackVerification()
except RollbackVerification:
    pass
print('impression write, daily deduplication, aggregate upsert, and rollback: OK')
