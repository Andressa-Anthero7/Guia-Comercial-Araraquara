"""Add the paged public directory endpoint to the deployed API only."""
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
VIEWS = (ROOT / "backend/core/views.py").read_text(encoding="utf-8")
action_start = VIEWS.index('    @action(detail=False, methods=["get"], url_path="directory")')
cover_start = VIEWS.index('    @action(detail=True, methods=["get"], url_path="cover")', action_start)
directory_methods = VIEWS[action_start:cover_start].rstrip()

REMOTE = r'''
import hashlib, json, os, shlex, signal, stat, subprocess, sys, tempfile
from pathlib import Path

root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
home = Path.home()
assert home.name == 'gca-backend'
views_path = root/'core/views.py'
original = views_path.read_bytes()
assert hashlib.sha256(original).hexdigest() == BASE_VIEWS_SHA, 'Production API changed since inspection; stopped without writing.'
text = original.decode().replace('\r\n', '\n')

def replace_once(source, old, new, label):
    assert source.count(old) == 1, 'Expected one ' + label + ' anchor; stopped without writing.'
    return source.replace(old, new, 1)

text = replace_once(text, 'from datetime import date, timedelta\n',
    'from datetime import date, timedelta\nimport hashlib\nimport unicodedata\n', 'imports')
text = replace_once(text, 'from django.db.models import F, Q, Sum, Prefetch\n',
    'from django.db.models import Case, F, IntegerField, Prefetch, Q, Sum, When\n', 'ORM imports')
decorators = """@method_decorator(cache_page(30), name="list")
@method_decorator(vary_on_headers("Referer"), name="list")
class BusinessViewSet("""
text = replace_once(text, decorators,
    """@method_decorator(cache_page(30), name="directory")
@method_decorator(vary_on_headers("Referer"), name="directory")
@method_decorator(cache_page(30), name="list")
@method_decorator(vary_on_headers("Referer"), name="list")
class BusinessViewSet(""", 'directory cache decorators')

class_start = text.index('class BusinessViewSet(')
class_end = text.index('\n\nclass BackofficeBusinessViewSet', class_start)
block = text[class_start:class_end]
block = replace_once(block, 'self.action == "list"', 'self.action in {"list", "directory"}', 'compact directory action')
block = replace_once(block, '                "category__slug",\n', '                "category__slug",\n                "category__name",\n', 'category name column')
block = replace_once(block, '        if query:\n', '        if query and self.action != "directory":\n', 'directory search filtering')
cover_anchor = '    @action(detail=True, methods=["get"], url_path="cover")'
assert cover_anchor in block and 'url_path="directory"' not in block
block = block.replace(cover_anchor, DIRECTORY_METHODS + '\n\n' + cover_anchor, 1)
text = text[:class_start] + block + text[class_end:]

newline = '\r\n' if b'\r\n' in original else '\n'
updated = text.replace('\n', newline).encode()
compile(updated, str(views_path), 'exec')

envfile = root.parent/'.env'
uwsgi_ini = root.parent/'etc/uwsgi/uwsgi.ini'
protected_paths = [root/'project/settings.py', envfile, uwsgi_ini]
protected = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in protected_paths}
backup_root = home/'deploy-backups'
backup_root.mkdir(exist_ok=True)
backup = Path(tempfile.mkdtemp(prefix='server-directory-pagination-', dir=backup_root))
(backup/'core').mkdir()
(backup/'core/views.py').write_bytes(original)

def replace_file(path, content):
    fd, name = tempfile.mkstemp(prefix='.gca-api-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
        os.chmod(name, stat.S_IMODE(path.stat().st_mode))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)

try:
    replace_file(views_path, updated)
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
               for path, digest in protected.items()), 'Protected configuration changed.'

    os.chdir(root)
    sys.path.insert(0, str(root))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
    import django
    django.setup()
    from django.test import Client

    client = Client()
    host = 'guiacomararaquara.com.br'
    compact = client.get('/api/businesses/', HTTP_HOST=host)
    first = client.get('/api/businesses/directory/?page=1&page_size=12&order_seed=20261201', HTTP_HOST=host)
    assert compact.status_code == 200 and isinstance(compact.data, list) and compact.data
    assert first.status_code == 200 and isinstance(first.data, dict), (first.status_code, first.content[:200])
    assert len(first.data['results']) <= 12
    assert first.data['page'] == 1 and first.data['page_size'] == 12
    assert len(first.content) < len(compact.content), (len(first.content), len(compact.content))
    page_two = None
    if first.data['pages'] > 1:
        page_two = client.get('/api/businesses/directory/?page=2&page_size=12&order_seed=20261201', HTTP_HOST=host)
        assert page_two.status_code == 200
        first_ids = {item['id'] for item in first.data['results']}
        second_ids = {item['id'] for item in page_two.data['results']}
        assert first_ids.isdisjoint(second_ids)

    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi':
            family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify a unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    replace_file(views_path, original)
    raise

record = {
    'backup': str(backup),
    'file': 'core/views.py',
    'checks': check.stdout.strip(),
    'businesses': len(compact.data),
    'compact_bytes': len(compact.content),
    'paged_bytes': len(first.content),
    'paged_results': len(first.data['results']),
    'featured_results': len(first.data['featured']),
    'regular_count': first.data['count'],
    'pages': first.data['pages'],
    'second_page_disjoint': page_two is None or first_ids.isdisjoint(second_ids),
    'protected_configuration_unchanged': True,
    'migrations': False,
}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''

payload = (
    'BASE_VIEWS_SHA = ' + repr('2387748fafb6b58109b49a7b9bed5edbd04ae99f154c9b2d0e1bed2e9cc4cae3') + '\n'
    + 'DIRECTORY_METHODS = ' + repr(directory_methods) + '\n'
    + REMOTE
)
result = subprocess.run(
    ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home()/'.ssh/cloudez_gca_backend'),
     'gca-backend@ip-45-79-2-160.cloudezapp.io', '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -'],
    input=payload, text=True, encoding='utf-8', capture_output=True,
)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f'Server pagination deployment failed ({result.returncode}).')

record = json.loads(result.stdout)
output = ROOT/'output/compact-public-directory-2026-12-01'
output.mkdir(parents=True, exist_ok=True)
(output/'server-pagination.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
print(json.dumps(record))
