"""Deploy cached WebP card covers while preserving stored source images."""
import base64
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
image_source = (ROOT / "backend/core/images.py").read_bytes()
REMOTE = r"""
import hashlib, importlib.util, json, os, shlex, signal, stat, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
home = Path.home()
assert home.name == 'gca-backend'
names = ('core/views.py', 'core/serializers.py', 'core/images.py', 'requirements.txt')
paths = {name: root/name for name in names}
originals = {name: path.read_bytes() for name, path in paths.items()}
expected = {
    'core/views.py': '3da82069492c23831e8da9640d80843cfb8ce2a8cb4a05ad9e56a5b418ad78d5',
    'core/serializers.py': 'af39ee4b0f6228a9f77033ac5f6236e57165d33cee1dcd7102c8971d7c0c6b39',
    'core/images.py': '6b501e596777b1244152ac20ab9cbc6fedd9960aa571618e47e8d65666bebb45',
    'requirements.txt': '1c403e635b49297dbb3667aab2fab71feefb51707c4cbebd903bd858d5263207',
}
for name, data in originals.items():
    assert hashlib.sha256(data).hexdigest() == expected[name], f'{name} changed since inspection; stopped.'

envfile = root.parent/'.env'
uwsgi_ini = root.parent/'etc/uwsgi/uwsgi.ini'
protected = {p: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in (root/'project/settings.py', envfile, uwsgi_ini)}

views = originals['core/views.py'].decode().replace('\r\n', '\n')
class_start = views.index('class BusinessViewSet(')
cover_start = views.index('    def cover(self, request, slug=None):', class_start)
return_pos = views.index('        return image_response(business.image_url)', cover_start)
views = (views[:return_pos] +
         '        return image_response(business.image_url, card=request.query_params.get("size") == "card")' +
         views[return_pos + len('        return image_response(business.image_url)'):])
serializers = originals['core/serializers.py'].decode().replace('\r\n', '\n')
start = serializers.index('class BusinessDirectorySerializer(')
anchor = '    def get_images(self, obj):\n'
pos = serializers.index(anchor, start)
method = '''    def get_image_url(self, obj):
        url = super().get_image_url(obj)
        parsed = urlsplit(url)
        if "/api/businesses/" not in parsed.path or not parsed.path.endswith("/cover/"):
            return url
        return f"{url}{'&' if parsed.query else '?'}size=card"

'''
assert 'def get_image_url(' not in serializers[start:pos]
serializers = serializers[:pos] + method + serializers[pos:]
if not any(line == 'from urllib.parse import parse_qs, urlsplit' for line in serializers.splitlines()):
    assert serializers.count('import re\n') == 1
    serializers = serializers.replace('import re\n', 'import re\nfrom urllib.parse import parse_qs, urlsplit\n', 1)

requirements = originals['requirements.txt'].decode().replace('\r\n', '\n')
assert 'Pillow>=' not in requirements and requirements.endswith('pywebpush>=2.0,<3.0\n')
requirements += 'Pillow>=10.4,<13.0\n'
updates = {
    'core/views.py': views.replace('\n', '\r\n' if b'\r\n' in originals['core/views.py'] else '\n').encode(),
    'core/serializers.py': serializers.replace('\n', '\r\n' if b'\r\n' in originals['core/serializers.py'] else '\n').encode(),
    'core/images.py': IMAGE_SOURCE,
    'requirements.txt': requirements.replace('\n', '\r\n' if b'\r\n' in originals['requirements.txt'] else '\n').encode(),
}
for name in ('core/views.py', 'core/serializers.py', 'core/images.py'):
    compile(updates[name], name, 'exec')

backup_root = home/'deploy-backups'
backup_root.mkdir(exist_ok=True)
backup = Path(tempfile.mkdtemp(prefix='card-webp-', dir=backup_root))
for name, data in originals.items():
    destination = backup/name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)

def replace_file(path, data):
    fd, tmp = tempfile.mkstemp(prefix='.gca-card-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.chmod(tmp, stat.S_IMODE(path.stat().st_mode))
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)

had_pillow = importlib.util.find_spec('PIL') is not None
try:
    pip = subprocess.run([sys.executable, '-m', 'pip', 'install', 'Pillow>=10.4,<13.0'],
                         cwd=root, capture_output=True, text=True)
    assert pip.returncode == 0, pip.stderr[-3000:]
    for name, data in updates.items():
        replace_file(paths[name], data)

    for line in envfile.read_text().splitlines():
        key, sep, value = line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            parts = shlex.split(value, comments=True)
            if parts:
                os.environ[key.strip()] = parts[0]
    for process in Path('/proc').iterdir():
        if process.name.isdigit():
            try:
                if process.stat().st_uid == os.getuid() and (process/'comm').read_text().strip() == 'uwsgi':
                    for entry in (process/'environ').read_bytes().split(b'\\0'):
                        key, sep, value = entry.partition(b'=')
                        if sep:
                            os.environ[key.decode()] = value.decode()
                    break
            except (OSError, UnicodeError):
                pass

    check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root, env=os.environ.copy(),
                           capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == digest for p, digest in protected.items())

    os.chdir(root)
    sys.path.insert(0, str(root))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
    import django
    django.setup()
    from django.test import Client
    from core.models import Business
    from core.images import decode_image
    client = Client()
    host = 'guiacomararaquara.com.br'
    listing = client.get('/api/businesses/?card_webp_verify=20261201', HTTP_HOST=host)
    assert listing.status_code == 200 and isinstance(listing.data, list), (listing.status_code, listing.content[:200])
    chosen = None
    for item in listing.data:
        url = urlsplit(item.get('image_url', ''))
        if url.path.endswith('/cover/') and parse_qs(url.query).get('size') == ['card']:
            business = Business.objects.get(slug=item['slug'])
            if (business.image_url or '').startswith('data:'):
                chosen = (business, url.path, url.query)
                break
    assert chosen, 'No Base64 cover found in public directory.'
    business, path, card_query = chosen
    card = client.get(path + '?' + card_query, HTTP_HOST=host)
    original_query = '&'.join(part for part in card_query.split('&') if not part.startswith('size='))
    full = client.get(path + ('?' + original_query if original_query else ''), HTTP_HOST=host)
    original_type, original = decode_image(business.image_url)
    assert card.status_code == 200 and card['Content-Type'].startswith('image/webp')
    assert full.status_code == 200 and full['Content-Type'].startswith(original_type)
    assert full.content == original, 'Stored original cover changed.'
    assert len(card.content) < len(full.content), (len(card.content), len(full.content))

    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi':
            family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    for name, data in originals.items():
        replace_file(paths[name], data)
    if not had_pillow:
        subprocess.run([sys.executable, '-m', 'pip', 'uninstall', '-y', 'Pillow'], cwd=root,
                       capture_output=True, text=True)
    raise

record = {
    'backup': str(backup), 'business_slug': business.slug,
    'card_bytes': len(card.content), 'original_bytes': len(full.content),
    'reduction_percent': round((1-len(card.content)/len(full.content))*100, 1),
    'card_content_type': card['Content-Type'], 'original_content_type': full['Content-Type'],
    'stored_original_unchanged': full.content == original, 'settings_unchanged': True,
    'migrations': False, 'check': check.stdout.strip(),
}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
"""

payload = (
    'IMAGE_SOURCE = ' + repr(image_source) + '\n' + REMOTE
)
result = subprocess.run(
    ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i',
     str(Path.home()/'.ssh/cloudez_gca_backend'),
     'gca-backend@ip-45-79-2-160.cloudezapp.io',
     '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -'],
    input=payload, text=True, encoding='utf-8', capture_output=True,
)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f'Deployment failed ({result.returncode}).')
record = json.loads(result.stdout)
output = ROOT/'output/compact-public-directory-2026-12-01'
output.mkdir(parents=True, exist_ok=True)
(output/'card-webp-deployment.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
print(json.dumps(record))