"""Limit the database columns read for the compact public directory."""
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
VIEWS = (ROOT / "backend/core/views.py").read_text(encoding="utf-8")
view_start = VIEWS.index("class BusinessViewSet(")
methods_start = VIEWS.index("    def _tenant_subdomain(self):", view_start)
query_start = VIEWS.index("    def get_queryset(self):", view_start)
tenant_start = VIEWS.index("        tenant_subdomain = self._tenant_subdomain()", query_start)
new_methods = VIEWS[methods_start:query_start].rstrip()
new_queryset = VIEWS[query_start:tenant_start].rstrip()

REMOTE = r'''
import hashlib, json, os, shlex, signal, stat, subprocess, sys, tempfile
from pathlib import Path

root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
home = Path.home()
assert home.name == 'gca-backend'
views_path = root/'core/views.py'
original_views = views_path.read_bytes()
assert hashlib.sha256(original_views).hexdigest() == BASE_VIEWS_SHA, 'Production views changed; stopped safely.'
views_text = original_views.decode().replace('\r\n', '\n')
view_start = views_text.index('class BusinessViewSet(')
view_end = views_text.index('\n\nclass BackofficeBusinessViewSet', view_start)
view_block = views_text[view_start:view_end]
methods_start = view_block.index('    def _tenant_subdomain(self):')
query_start = view_block.index('    def get_queryset(self):', methods_start)
tenant_start = view_block.index('        tenant_subdomain = self._tenant_subdomain()', query_start)
assert 'def _uses_compact_directory(self):' not in view_block[methods_start:query_start]
view_block = view_block[:methods_start] + NEW_METHODS + '\n\n' + NEW_QUERYSET + '\n\n' + view_block[tenant_start:]
views_text = views_text[:view_start] + view_block + views_text[view_end:]
newline = '\r\n' if b'\r\n' in original_views else '\n'
updated_views = views_text.replace('\n', newline).encode()
compile(updated_views, str(views_path), 'exec')

if DRY_RUN:
    print(json.dumps({'dry_run': True, 'file': 'core/views.py',
                      'views_sha256': hashlib.sha256(updated_views).hexdigest()}))
    raise SystemExit(0)

envfile = root.parent/'.env'
uwsgi_ini = root.parent/'etc/uwsgi/uwsgi.ini'
protected_paths = [root/'project/settings.py', envfile, uwsgi_ini]
protected = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in protected_paths}
backup_root = home/'deploy-backups'
backup_root.mkdir(exist_ok=True)
backup = Path(tempfile.mkdtemp(prefix='compact-directory-query-', dir=backup_root))
(backup/'core').mkdir()
(backup/'core/views.py').write_bytes(original_views)

def replace(path, content):
    fd, name = tempfile.mkstemp(prefix='.gca-api-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
        os.chmod(name, stat.S_IMODE(path.stat().st_mode))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)

try:
    replace(views_path, updated_views)
    for line in envfile.read_text().splitlines():
        key, sep, value = line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            parts = shlex.split(value, comments=True)
            if parts:
                os.environ[key.strip()] = parts[0]
    for process in Path('/proc').iterdir():
        if not process.name.isdigit():
            continue
        try:
            if process.stat().st_uid == os.getuid() and (process/'comm').read_text().strip() == 'uwsgi':
                for entry in (process/'environ').read_bytes().split(b'\0'):
                    key, sep, value = entry.partition(b'=')
                    if sep:
                        os.environ[key.decode()] = value.decode()
                break
        except (OSError, UnicodeError):
            continue

    check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root, env=os.environ.copy(),
                           capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
               for path, digest in protected.items()), 'Protected production configuration changed.'

    os.chdir(root)
    sys.path.insert(0, str(root))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
    import django
    django.setup()
    from django.db import connection
    from django.test import Client
    from django.test.utils import CaptureQueriesContext

    with CaptureQueriesContext(connection) as queries:
        response = Client().get('/api/businesses/', HTTP_HOST='guiacomararaquara.com.br')
    assert response.status_code == 200 and response.data
    main_query = next(query['sql'] for query in queries.captured_queries
                      if 'FROM "core_business"' in query['sql'] and 'JOIN "core_category"' in query['sql'])
    assert '"core_business"."description"' in main_query
    assert '"core_business"."email"' not in main_query
    assert '"core_business"."google_analytics_id"' not in main_query

    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi':
            family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify a unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    replace(views_path, original_views)
    raise

record = {
    'backup': str(backup),
    'file': 'core/views.py',
    'checks': check.stdout.strip(),
    'businesses': len(response.data),
    'compact_bytes': len(response.content),
    'database_columns_limited': True,
    'protected_configuration_unchanged': True,
    'migrations': False,
}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''

payload = (
    'DRY_RUN = ' + repr('--dry-run' in sys.argv[1:]) + '\n'
    + 'BASE_VIEWS_SHA = ' + repr('312025bf7ee4e0f06e70784b2a0316c0dbb01daf807c272770d947b7c3d3db8d') + '\n'
    + 'NEW_METHODS = ' + repr(new_methods) + '\n'
    + 'NEW_QUERYSET = ' + repr(new_queryset) + '\n'
    + REMOTE
)

result = subprocess.run(
    ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home()/'.ssh/cloudez_gca_backend'),
     'gca-backend@ip-45-79-2-160.cloudezapp.io', '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -'],
    input=payload, text=True, encoding='utf-8', capture_output=True,
)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f'Compact directory query deployment failed ({result.returncode}).')

record = json.loads(result.stdout)
if '--dry-run' not in sys.argv[1:]:
    output = ROOT/'output/compact-public-directory-2026-12-01'
    output.mkdir(parents=True, exist_ok=True)
    (output/'query-optimization.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
print(json.dumps(record))
