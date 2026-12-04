"""Update the published card image encoder quality with a narrow rollback."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
image_source = (ROOT/'backend/core/images.py').read_bytes()
REMOTE = r"""
import hashlib, importlib.util, json, os, shlex, signal, stat, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
home = Path.home()
assert home.name == 'gca-backend'
path = root/'core/images.py'
original = path.read_bytes()
assert hashlib.sha256(original).hexdigest() == BASE_IMAGES_SHA, 'Published image code changed; stopped.'
assert importlib.util.find_spec('PIL') is not None, 'Pillow is not installed.'
envfile = root.parent/'.env'
protected_paths = (root/'project/settings.py', envfile, root.parent/'etc/uwsgi/uwsgi.ini')
protected = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in protected_paths}

backup_root = home/'deploy-backups'
backup_root.mkdir(exist_ok=True)
backup = Path(tempfile.mkdtemp(prefix='card-webp-quality-', dir=backup_root))
(backup/'core').mkdir()
(backup/'core/images.py').write_bytes(original)

def replace_file(target, data):
    fd, tmp = tempfile.mkstemp(prefix='.gca-card-quality-', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.chmod(tmp, stat.S_IMODE(target.stat().st_mode))
        os.replace(tmp, target)
    finally:
        Path(tmp).unlink(missing_ok=True)

try:
    replace_file(path, IMAGE_SOURCE)
    for line in envfile.read_text().splitlines():
        key, sep, value = line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            parts = shlex.split(value, comments=True)
            if parts:
                os.environ[key.strip()] = parts[0]
    for proc in Path('/proc').iterdir():
        if proc.name.isdigit():
            try:
                if proc.stat().st_uid == os.getuid() and (proc/'comm').read_text().strip() == 'uwsgi':
                    for entry in (proc/'environ').read_bytes().split(b'\\0'):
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
    listing = client.get('/api/businesses/?card_quality_verify=20261201', HTTP_HOST=host)
    assert listing.status_code == 200 and isinstance(listing.data, list)
    selected = None
    for item in listing.data:
        url = urlsplit(item.get('image_url', ''))
        if url.path.endswith('/cover/') and parse_qs(url.query).get('size') == ['card']:
            business = Business.objects.get(slug=item['slug'])
            if (business.image_url or '').startswith('data:'):
                selected = business, url.path, url.query
                break
    assert selected, 'No public Base64 cover found.'
    business, image_path, card_query = selected
    card = client.get(image_path+'?'+card_query, HTTP_HOST=host)
    original_query = '&'.join(part for part in card_query.split('&') if not part.startswith('size='))
    full = client.get(image_path+('?' + original_query if original_query else ''), HTTP_HOST=host)
    original_type, original_bytes = decode_image(business.image_url)
    assert card.status_code == 200 and card['Content-Type'].startswith('image/webp')
    assert full.status_code == 200 and full['Content-Type'].startswith(original_type)
    assert full.content == original_bytes, 'Original image response changed.'
    assert len(card.content) < len(full.content)
    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi':
            family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    replace_file(path, original)
    raise

record = {
    'backup': str(backup), 'business_slug': business.slug,
    'card_bytes': len(card.content), 'original_bytes': len(full.content),
    'reduction_percent': round((1-len(card.content)/len(full.content))*100, 1),
    'settings_unchanged': True, 'stored_original_unchanged': full.content == original_bytes,
    'migrations': False, 'check': check.stdout.strip(),
}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
"""
payload = (
    'BASE_IMAGES_SHA = ' + repr('255010d35b1c76f4bc9fe26c0f54483922c0829d460d123c1b66b6c2ea647307') + '\n'
    + 'IMAGE_SOURCE = ' + repr(image_source) + '\n' + REMOTE
)
result = subprocess.run(
    ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i',
     str(Path.home()/'.ssh/cloudez_gca_backend'),
     'gca-backend@ip-45-79-2-160.cloudezapp.io',
     '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -'],
    input=payload, text=True, encoding='utf-8', capture_output=True,
)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f'Quality update failed ({result.returncode}).')
record = json.loads(result.stdout)
output = ROOT/'output/compact-public-directory-2026-12-01'
(output/'card-webp-quality-deployment.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
print(json.dumps(record))