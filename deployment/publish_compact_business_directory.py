"""Publish only the compact public business-list representation."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SERIALIZERS = (ROOT / "backend/core/serializers.py").read_text(encoding="utf-8")
VIEWS = (ROOT / "backend/core/views.py").read_text(encoding="utf-8")

directory_start = SERIALIZERS.index("class BusinessDirectorySerializer(")
directory_end = SERIALIZERS.index("\n\nclass BackofficeBusinessSerializer", directory_start)
directory_class = SERIALIZERS[directory_start:directory_end].strip()

view_start = VIEWS.index("class BusinessViewSet(")
methods_start = VIEWS.index("    def _tenant_subdomain(self):", view_start)
methods_end = VIEWS.index("    def get_queryset(self):", methods_start)
directory_methods = VIEWS[methods_start:methods_end]
filter_start = VIEWS.index("        tenant_subdomain = self._tenant_subdomain()", methods_end)
filter_end = VIEWS.index("        category = self.request.query_params.get(\"category\")", filter_start)
tenant_filter = VIEWS[filter_start:filter_end]

REMOTE = r'''
import hashlib, json, os, shlex, signal, stat, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
home = Path.home()
assert home.name == 'gca-backend'

def locate(text, needle, start=0, label='anchor'):
    try:
        return text.index(needle, start)
    except ValueError as error:
        raise RuntimeError('Missing production patch ' + label + '; first=' + str(text.find(needle)) + '; start=' + str(start) + '; sample=' + repr(text[start:start+120])) from error

serializers_path, views_path = root/'core/serializers.py', root/'core/views.py'
original_serializers, original_views = serializers_path.read_bytes(), views_path.read_bytes()
assert hashlib.sha256(original_serializers).hexdigest() == BASE_SERIALIZERS_SHA, 'Production serializers changed; stopped safely.'
assert hashlib.sha256(original_views).hexdigest() == BASE_VIEWS_SHA, 'Production views changed; stopped safely.'

serializers_text = original_serializers.decode().replace('\r\n', '\n')
views_text = original_views.decode().replace('\r\n', '\n')
business_start = locate(serializers_text, 'class BusinessSerializer(', label='BusinessSerializer')
business_end = locate(serializers_text, '\n\nclass BackofficeBusinessSerializer', business_start, 'BackofficeBusinessSerializer')
business_block = serializers_text[business_start:business_end]
assert business_block.count(OLD_IMAGE_GETTER) == 1
assert business_block.count(OLD_IMAGE_ASSIGNMENT) == 1
assert 'class BusinessDirectorySerializer(' not in serializers_text
business_block = business_block.replace(OLD_IMAGE_GETTER, OLD_IMAGE_GETTER + NEW_LOGO_GETTER, 1)
business_block = business_block.replace(OLD_IMAGE_ASSIGNMENT, OLD_IMAGE_ASSIGNMENT + '\n        data["logo_image"] = self.get_logo_image(instance)', 1)
serializers_text = serializers_text[:business_start] + business_block + serializers_text[business_end:]
insert_at = locate(serializers_text, '\n\nclass BackofficeBusinessSerializer', business_start, 'directory insertion point')
serializers_text = serializers_text[:insert_at] + '\n\n' + DIRECTORY_CLASS + serializers_text[insert_at:]

views_text = views_text.replace('import os\n', 'import os\nfrom urllib.parse import parse_qs, urlsplit\n', 1)
views_text = views_text.replace(
    'from django.views.decorators.cache import cache_page\n',
    'from django.views.decorators.cache import cache_page\nfrom django.views.decorators.vary import vary_on_headers\n', 1)
views_text = views_text.replace(
    '    BackofficeUsefulNumberSerializer,\n',
    '    BackofficeUsefulNumberSerializer,\n    BusinessDirectorySerializer,\n', 1)
views_text = views_text.replace(
    '@method_decorator(cache_page(30), name="list")\nclass BusinessViewSet',
    '@method_decorator(cache_page(30), name="list")\n@method_decorator(vary_on_headers("Referer"), name="list")\nclass BusinessViewSet', 1)
view_start = locate(views_text, 'class BusinessViewSet(', label='BusinessViewSet')
view_end = locate(views_text, '\n\nclass BackofficeBusinessViewSet', view_start, 'BackofficeBusinessViewSet')
view_block = views_text[view_start:view_end]
permission_anchor = '    permission_classes = [AllowAny]\n\n    def get_queryset(self):'
assert view_block.count(permission_anchor) == 1
view_block = view_block.replace(
    permission_anchor,
    '    permission_classes = [AllowAny]\n\n' + DIRECTORY_METHODS + '    def get_queryset(self):', 1)
category_anchor = '        category = self.request.query_params.get("category")'
assert view_block.count(category_anchor) == 1
view_block = view_block.replace(category_anchor, TENANT_FILTER + category_anchor, 1)
views_text = views_text[:view_start] + view_block + views_text[view_end:]

serializer_newline = b'\r\n' if b'\r\n' in original_serializers else b'\n'
views_newline = b'\r\n' if b'\r\n' in original_views else b'\n'
updated_serializers = serializers_text.replace('\n', serializer_newline.decode()).encode()
updated_views = views_text.replace('\n', views_newline.decode()).encode()
compile(updated_serializers, str(serializers_path), 'exec')
compile(updated_views, str(views_path), 'exec')
if DRY_RUN:
    print(json.dumps({'dry_run': True, 'files': ['core/serializers.py', 'core/views.py'],
                      'serializer_sha256': hashlib.sha256(updated_serializers).hexdigest(),
                      'views_sha256': hashlib.sha256(updated_views).hexdigest()}))
    raise SystemExit(0)

envfile = root.parent / '.env'
uwsgi_ini = root.parent / 'etc/uwsgi/uwsgi.ini'
protected_paths = [root/'project/settings.py', envfile, uwsgi_ini]
protected = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in protected_paths}

backup_root = home/'deploy-backups'
backup_root.mkdir(exist_ok=True)
backup = Path(tempfile.mkdtemp(prefix='compact-business-directory-', dir=backup_root))
(backup/'core').mkdir()
(backup/'core/serializers.py').write_bytes(original_serializers)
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
    replace(serializers_path, updated_serializers)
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
    from django.test import Client
    from core.models import Business

    client = Client()
    public_host = 'guiacomararaquara.com.br'
    compact = client.get('/api/businesses/', HTTP_HOST=public_host)
    assert compact.status_code == 200, compact.status_code
    assert compact.data, 'The public directory returned no businesses.'
    assert b'data:image/' not in compact.content
    assert 'email' not in compact.data[0] and 'full_address' not in compact.data[0]
    assert set(compact.data[0]['benefits']) == {'plan_type', 'featured', 'includes_custom_page'}

    preview = client.get('/api/businesses/', HTTP_HOST=public_host,
                         HTTP_REFERER='https://guiacomararaquara.com.br/?subdomain=production-check')
    assert preview.status_code == 200
    assert len(preview.data) == len(compact.data)
    assert 'email' in preview.data[0] and 'full_address' in preview.data[0]
    assert len(compact.content) < len(preview.content), (len(compact.content), len(preview.content))

    slug = compact.data[0]['slug']
    detail = client.get('/api/businesses/' + slug + '/', HTTP_HOST=public_host)
    assert detail.status_code == 200 and 'email' in detail.data and 'full_address' in detail.data

    tenant = Business.objects.filter(status='active').exclude(public_subdomain='').values_list('public_subdomain', flat=True).first()
    tenant_count = None
    if tenant:
        tenant_response = client.get('/api/businesses/', HTTP_HOST=tenant + '.guiacomararaquara.com.br')
        assert tenant_response.status_code == 200 and len(tenant_response.data) == 1
        assert tenant_response.data[0]['public_subdomain'] == tenant and 'email' in tenant_response.data[0]
        tenant_count = len(tenant_response.data)

    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi':
            family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify a unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    replace(serializers_path, original_serializers)
    replace(views_path, original_views)
    raise

record = {
    'backup': str(backup),
    'files': ['core/serializers.py', 'core/views.py'],
    'checks': check.stdout.strip(),
    'businesses': len(compact.data),
    'compact_bytes': len(compact.content),
    'full_preview_bytes': len(preview.content),
    'reduction_percent': round((1 - len(compact.content) / len(preview.content)) * 100, 1),
    'tenant_businesses': tenant_count,
    'protected_configuration_unchanged': True,
    'migrations': False,
}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''

old_image_getter = '''    def get_image_url(self, obj):
        return public_image_url(
            obj.image_url or "", f"/api/businesses/{obj.slug}/cover/", self.context.get("request")
        )
'''
new_logo_getter = '''

    def get_logo_image(self, obj):
        return public_image_url(
            obj.logo_image or "", f"/api/businesses/{obj.slug}/logo/", self.context.get("request")
        )
'''
payload = (
    'DRY_RUN = ' + repr('--dry-run' in sys.argv[1:]) + '\n'
    + 'BASE_SERIALIZERS_SHA = ' + repr('4a01f4cbd2c3a724b156da573eeada0551c55693bc743e55bd65a5b41a48bb35') + '\n'
    + 'BASE_VIEWS_SHA = ' + repr('f07191c1dd39954116d8c2fa2996ed2956ff2d2e8f88a547ce7627fe79e63fb4') + '\n'
    + 'OLD_IMAGE_GETTER = ' + repr(old_image_getter) + '\n'
    + 'NEW_LOGO_GETTER = ' + repr(new_logo_getter) + '\n'
    + 'OLD_IMAGE_ASSIGNMENT = ' + repr('        data["image_url"] = self.get_image_url(instance)') + '\n'
    + 'DIRECTORY_CLASS = ' + repr(directory_class) + '\n'
    + 'DIRECTORY_METHODS = ' + repr(directory_methods) + '\n'
    + 'TENANT_FILTER = ' + repr(tenant_filter) + '\n'
    + REMOTE
)

result = subprocess.run(
    ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home()/'.ssh/cloudez_gca_backend'),
     'gca-backend@ip-45-79-2-160.cloudezapp.io', '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -'],
    input=payload, text=True, encoding='utf-8', capture_output=True,
)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f'Compact directory deployment failed ({result.returncode}).')

record = json.loads(result.stdout)
if not ('--dry-run' in sys.argv[1:]):
    output = ROOT/'output/compact-public-directory-2026-12-01'
    output.mkdir(parents=True, exist_ok=True)
    (output/'deployment.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
print(json.dumps(record))
