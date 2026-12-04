"""Confirm the production DEBUG setting without printing environment values."""
import json
import os
import shlex
from pathlib import Path


root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
os.chdir(root)
import sys
sys.path.insert(0, str(root))
environment_names = set()
configured_debug_values = []
for source in (root.parent / '.env', root.parent / 'etc/uwsgi/uwsgi.ini'):
    for line in source.read_text().splitlines():
        text = line.strip().removeprefix('export ')
        name, separator, value = text.partition('=')
        if not separator or not name or name.startswith('#'):
            continue
        if source.name == 'uwsgi.ini':
            if name.strip() != 'env':
                continue
            name, separator, value = value.strip().partition('=')
            if not separator:
                continue
        parsed = shlex.split(value, comments=True)
        if parsed:
            key = name.strip()
            os.environ[key] = parsed[0]
            environment_names.add(key)
            if 'DEBUG' in key.upper():
                configured_debug_values.append({'source': source.name, 'name': key, 'enabled': parsed[0].lower() in {'1', 'true', 'yes', 'on'}})

worker_count = 0
worker_debug_values = []
for process in Path('/proc').iterdir():
    if not process.name.isdigit():
        continue
    try:
        if process.stat().st_uid != os.getuid() or (process / 'comm').read_text().strip() != 'uwsgi':
            continue
        worker_count += 1
        values = {}
        for item in (process / 'environ').read_bytes().split(b'\0'):
            key, separator, value = item.partition(b'=')
            if separator:
                decoded_key = key.decode(errors='ignore')
                decoded_value = value.decode(errors='ignore')
                if 'DEBUG' in decoded_key.upper() or 'DJANGO_SETTINGS' in decoded_key.upper():
                    values[decoded_key] = decoded_value
                os.environ[decoded_key] = decoded_value
        worker_debug_values.extend(
            {'name': key, 'enabled': value.lower() in {'1', 'true', 'yes', 'on'}}
            for key, value in values.items() if 'DEBUG' in key.upper()
        )
    except (OSError, UnicodeError):
        continue

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
import django
django.setup()
from django.conf import settings

settings_source_debug = [line.strip() for line in (root / 'project/settings.py').read_text().splitlines() if 'DEBUG' in line.upper()]
ini_debug_values = []
for line in (root.parent / 'etc/uwsgi/uwsgi.ini').read_text().splitlines():
    name, separator, value = line.strip().partition('=')
    if separator and name.strip() == 'env' and 'DEBUG' in value.upper():
        key, _, setting = value.strip().partition('=')
        ini_debug_values.append({'name': key.strip(), 'enabled': setting.strip().lower() in {'1', 'true', 'yes', 'on'}})

print(json.dumps({
    'debug_setting': settings.DEBUG,
    'worker_processes_seen': worker_count,
    'worker_debug_flags': worker_debug_values,
    'configured_debug_names': sorted(name for name in environment_names if 'DEBUG' in name.upper()),
    'configured_debug_values': configured_debug_values,
    'uwsgi_debug_values': ini_debug_values,
    'settings_debug_lines': settings_source_debug,
}, ensure_ascii=False))
