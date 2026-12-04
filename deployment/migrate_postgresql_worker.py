"""One-time, guarded SQLite to PostgreSQL cutover. Invoked by the private launcher."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error
from urllib.parse import quote


ROOT = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
HOME = Path.home()
PYTHON = sys.executable
ENVFILE = ROOT.parent / '.env'
SETTINGS = ROOT / 'project/settings.py'
MARKER = ROOT / '.database-migration'
HEALTH = 'https://guiacomararaquara.com.br/api/health/'


def emit(stage, **data):
    print(json.dumps(dict(stage=stage, **data)), flush=True)


def reload_workers():
    rows = subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True)
    processes = [(int(p), int(parent)) for p, parent, name in (line.split(None, 2) for line in rows.splitlines()) if 'uwsgi' in name]
    ids = {p for p, _ in processes}
    masters = [p for p, parent in processes if parent not in ids]
    assert len(masters) == 1, 'Expected one uWSGI master'
    os.kill(masters[0], signal.SIGHUP)


def health(maintenance, vendor=None):
    for _ in range(45):
        try:
            request = urllib.request.Request(HEALTH + '?migration=' + str(time.time_ns()), headers={'Cache-Control': 'no-cache'})
            try:
                response = urllib.request.urlopen(request, timeout=10)
            except urllib.error.HTTPError as error:
                response = error
            body = json.loads(response.read())
            if maintenance and response.code == 503 and body.get('database') == vendor:
                return body
            if not maintenance and response.code == 200:
                return body
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError('Application health did not reach expected state')


DJANGO_JOB = r'''
import os, sys, json, io
from pathlib import Path
root, action, location = sys.argv[1:]
os.chdir(root)
sys.path.insert(0, root)
os.environ['DJANGO_SETTINGS_MODULE'] = 'project.settings'
import django
django.setup()
from django.core.management import call_command
from django.db import connection
if action == 'schema':
    call_command('migrate', interactive=False, verbosity=0)
elif action == 'export':
    call_command('dumpdata', use_natural_foreign_keys=True, exclude=['contenttypes', 'auth.permission'], output=location, verbosity=0)
elif action == 'import':
    from django.db.models import signals
    for name in ['pre_save','post_save','pre_delete','post_delete','m2m_changed']:
        event = getattr(signals, name)
        event.receivers.clear()
        event.sender_receivers_cache.clear()
    call_command('flush', interactive=False, verbosity=0)
    call_command('loaddata', location, verbosity=0)
    connection.check_constraints()
elif action == 'verify':
    from django.db.migrations.executor import MigrationExecutor
    executor = MigrationExecutor(connection)
    assert not executor.migration_plan(executor.loader.graph.leaf_nodes())
    from django.apps import apps
    from django.core.management.color import no_style
    # Reset all generated IDs after preserving the original primary keys.
    with connection.cursor() as cursor:
        for sql in connection.ops.sequence_reset_sql(no_style(), apps.get_models()):
            cursor.execute(sql)
    print(json.dumps({'vendor': connection.vendor, 'pending_migrations': 0}))
'''


def run_job(action, url, directory, location=''):
    env = dict(os.environ, DATABASE_URL=url)
    result = subprocess.run([PYTHON, '-c', DJANGO_JOB, str(ROOT), action, str(location)], env=env, capture_output=True, text=True)
    (directory / (action + '.log')).write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError('Django job failed: ' + action + '; private log retained')


def canonical(path):
    def normalize(value):
        if isinstance(value, dict):
            return {k: normalize(v) for k, v in value.items()}
        if isinstance(value, list):
            return sorted((normalize(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True))
        return value
    records = json.loads(path.read_text())
    counts = {}
    for record in records:
        counts[record['model']] = counts.get(record['model'], 0) + 1
    digest = hashlib.sha256(json.dumps(normalize(records), sort_keys=True).encode()).hexdigest()
    return digest, counts


def main(payload):
    os.umask(0o077)
    assert not MARKER.exists(), 'A previous maintenance operation is active'
    original_settings = SETTINGS.read_text()
    original_env = ENVFILE.read_text()
    old_line = 'DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()'
    assert original_settings.count(old_line) == 1, 'Database configuration changed; review before continuing'
    for line in original_env.splitlines():
        key, sep, value = line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            tokens = shlex.split(value, comments=True)
            if tokens:
                os.environ[key.strip()] = tokens[0]
    assert not os.environ.get('DATABASE_URL'), 'Source must still be SQLite'
    for line in (ROOT.parent / 'etc/uwsgi/uwsgi.ini').read_text().splitlines():
        key, sep, value = line.strip().partition('=')
        if sep and key.strip() == 'env':
            name, _, content = value.strip().partition('=')
            os.environ[name] = content.strip()
    assert not os.environ.get('DATABASE_URL'), 'uWSGI must not override the new URL'
    config = payload['credentials']
    import psycopg
    with psycopg.connect(host=config['POSTGRES_HOST'], port=config['POSTGRES_PORT'], dbname=config['POSTGRES_DB'], user=config['POSTGRES_USER'], password=config['POSTGRES_PASSWORD'], connect_timeout=10) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'")
            assert cursor.fetchone()[0] == 0, 'Target is not empty; no changes performed'
    host = config['POSTGRES_HOST']
    if ':' in host and not host.startswith('['):
        host = '[' + host + ']'
    url = 'postgresql://' + quote(config['POSTGRES_USER'], safe='') + ':' + quote(config['POSTGRES_PASSWORD'], safe='') + '@' + host + ':' + config['POSTGRES_PORT'] + '/' + quote(config['POSTGRES_DB'], safe='')
    directory = Path(tempfile.mkdtemp(prefix='postgres-cutover-', dir=HOME / 'deploy-backups'))
    (directory / 'settings.py').write_text(original_settings)
    (directory / 'environment.env').write_text(original_env)
    cron = subprocess.run(['crontab', '-l'], capture_output=True, text=True, check=True).stdout
    (directory / 'crontab.txt').write_text(cron)
    emit('backup_configuration', path=str(directory))
    run_job('schema', url, directory)
    emit('schema_ready')
    gate = '''from pathlib import Path
from django.conf import settings
from django.http import JsonResponse
from django.db import connection
class MaintenanceGate:
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        if (Path(settings.BASE_DIR) / '.database-migration').exists():
            with connection.cursor() as cursor: cursor.execute('SELECT 1')
            response = JsonResponse({'maintenance': True, 'database': connection.vendor}, status=503)
            response['Retry-After'] = '60'
            response['Cache-Control'] = 'no-store'
            return response
        return self.get_response(request)
'''
    (ROOT / 'core/database_cutover_gate.py').write_text(gate)
    gate_line = '\nMIDDLEWARE = ["core.database_cutover_gate.MaintenanceGate"] + MIDDLEWARE\n'
    final_settings = original_settings.replace(old_line, 'from .database_config import database_url\nDATABASE_URL = database_url(BASE_DIR)')
    locks = []
    opened = False
    try:
        for name in ['email.lock', 'billing.lock']:
            lock = (HOME / 'operations' / name).open('a')
            fcntl.flock(lock, fcntl.LOCK_EX)
            locks.append(lock)
        MARKER.write_text('Database migration in progress\n')
        SETTINGS.write_text(original_settings + gate_line)
        reload_workers()
        health(True, 'sqlite')
        # Reload waits for requests from the previous worker to complete.
        time.sleep(3)
        with sqlite3.connect('file:' + str(ROOT / 'db.sqlite3') + '?mode=ro', uri=True) as source, sqlite3.connect(directory / 'database.sqlite3') as target:
            source.backup(target)
            assert target.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        snapshot_url = 'sqlite:///' + str(directory / 'database.sqlite3')
        run_job('export', snapshot_url, directory, directory / 'source.json')
        run_job('import', url, directory, directory / 'source.json')
        run_job('export', url, directory, directory / 'target.json')
        source_digest, counts = canonical(directory / 'source.json')
        target_digest, target_counts = canonical(directory / 'target.json')
        assert source_digest == target_digest and counts == target_counts, 'Data parity failed'
        run_job('verify', url, directory)
        emit('data_verified', records=sum(counts.values()), counts=counts)
        (ROOT / 'project/database_config.py').write_text(payload['database_helper'])
        SETTINGS.write_text(final_settings + gate_line)
        env_lines = [line for line in original_env.splitlines() if line.strip().removeprefix('export ').partition('=')[0].strip() != 'DATABASE_URL']
        ENVFILE.write_text('\n'.join(env_lines) + '\nDATABASE_URL=' + shlex.quote(url) + '\n')
        ENVFILE.chmod(0o600)
        reload_workers()
        runtime = health(True, 'postgresql')
        emit('runtime_postgresql_confirmed')
        backup_script = HOME / 'operations/backup_postgresql.py'
        backup_script.write_text(payload['backup_script'])
        result = subprocess.run([PYTHON, str(backup_script)], capture_output=True, text=True)
        (directory / 'postgres-backup.log').write_text(result.stdout + result.stderr)
        assert result.returncode == 0, 'PostgreSQL backup failed'
        backup_result = json.loads(result.stdout)
        new_cron = '\n'.join(line for line in cron.splitlines() if '# gca-daily-backup' not in line) + '\n'
        new_cron += '30 3 * * * ' + PYTHON + ' ' + str(backup_script) + ' >> ' + str(HOME / 'operations/backup.log') + ' 2>&1 # gca-daily-backup\n'
        subprocess.run(['crontab', '-'], input=new_cron, text=True, check=True)
        assert 'backup_postgresql.py' in subprocess.check_output(['crontab', '-l'], text=True)
        # End the maintenance window only after data, runtime and backups pass.
        MARKER.unlink()
        opened = True
        health(False)
        SETTINGS.write_text(final_settings)
        reload_workers()
        health(False)
        result = {'database': 'postgresql', 'data_equal': True, 'records': sum(counts.values()), 'counts': counts, 'snapshot_digest': source_digest, 'rollback_directory': str(directory), 'backup': backup_result, 'daily_backup_installed': True}
        (directory / 'result.json').write_text(json.dumps(result, indent=2))
        emit('complete', **result)
    except Exception as error:
        if not opened:
            ENVFILE.write_text(original_env)
            SETTINGS.write_text(original_settings)
            subprocess.run(['crontab', '-'], input=cron, text=True, check=True)
            MARKER.unlink(missing_ok=True)
            reload_workers()
            health(False)
            emit('rolled_back_to_sqlite', error_type=type(error).__name__, reason=str(error), private_logs=str(directory))
        else:
            emit('post_cutover_attention_required', error_type=type(error).__name__, private_logs=str(directory))
        raise SystemExit(1)
    finally:
        for lock in locks:
            lock.close()
