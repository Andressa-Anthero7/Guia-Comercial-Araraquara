"""Read-only production profiling for the public business list endpoint."""
import json
import os
import shlex
import time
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
print('django_ready', flush=True)

from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from rest_framework.utils import json as drf_json

measurements = []
query_samples = []
for _ in range(2):
    started = time.perf_counter()
    with CaptureQueriesContext(connection) as queries:
        response = Client().get('/api/businesses/', HTTP_HOST='guiacomararaquara.com.br')
    elapsed = (time.perf_counter() - started) * 1000
    payload = drf_json.loads(response.content) if response.status_code == 200 else []
    sql_ms = [float(query.get('time') or 0) * 1000 for query in queries.captured_queries]
    if queries.captured_queries:
        query_samples.extend(queries.captured_queries)
    measurements.append({
        'status': response.status_code,
        'elapsed_ms': round(elapsed),
        'response_bytes': len(response.content),
        'businesses': len(payload) if isinstance(payload, list) else None,
        'field_chars': {
            key: size
            for key, size in sorted(
                ((key, sum(len(str(row.get(key) or '')) for row in payload if isinstance(row, dict)))
                 for key in payload[0] if isinstance(payload, list) and payload),
                key=lambda item: item[1], reverse=True,
            )[:15]
        } if isinstance(payload, list) else {},
        'query_count': len(queries),
        'sql_ms_total': round(sum(sql_ms)),
        'slowest_queries': sorted(
            ({'ms': round(sql_ms[index], 1), 'sql': query['sql'][:240]}
             for index, query in enumerate(queries.captured_queries)),
            key=lambda row: row['ms'], reverse=True,
        )[:6],
    })
if query_samples:
    main_select = max(query_samples, key=lambda query: float(query.get('time') or 0))['sql']
    with connection.cursor() as cursor:
        cursor.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' + main_select)
        plan = cursor.fetchone()[0][0]['Plan']
    measurements.append({'explain': {'node': plan.get('Node Type'), 'actual_ms': plan.get('Actual Total Time'),
        'rows': plan.get('Actual Rows'), 'shared_hit_blocks': plan.get('Shared Hit Blocks'),
        'shared_read_blocks': plan.get('Shared Read Blocks')}})
print(json.dumps(measurements))
