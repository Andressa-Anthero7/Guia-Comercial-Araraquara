"""Deploy a narrow backend cache-memory optimization with guarded rollback."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
API_ROOT = "/srv/gca-backend.2d4f02a0.configr.cloud/www"
API_HOME = "/home/gca-backend"
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"
HOST = "gca-backend@ip-45-79-2-160.cloudezapp.io"
IDENTITY = Path.home() / ".ssh" / "cloudez_gca_backend"
LOCAL_IMAGES = ROOT / "backend/core/images.py"
OUTPUT_DIR = ROOT / "output/memory-optimization-2026-12-01"

CACHES_BLOCK = '''CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "gca-api",
        "TIMEOUT": 300,
        "OPTIONS": {
            "MAX_ENTRIES": 100,
            "CULL_FREQUENCY": 3,
        },
    },
    "image_transforms": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": str(BASE_DIR.parent / "runtime-cache" / "image-transforms"),
        "TIMEOUT": 3600,
        "OPTIONS": {
            "MAX_ENTRIES": 100,
            "CULL_FREQUENCY": 3,
        },
    },
}'''

REMOTE = r'''
import hashlib, json, os, shutil, signal, stat, subprocess, sys, tempfile, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(APP_ROOT).resolve(strict=True)
HOME = Path.home().resolve()
BACKUP = HOME / 'deploy-backups' / BACKUP_NAME
STAGE = HOME / 'deploy-staging' / STAGE_NAME
settings = ROOT / 'project/settings.py'
images = ROOT / 'core/images.py'
staged_images = STAGE / 'images.py'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def file_hash(path):
    return digest(path.read_bytes())

def atomic_write(path, data):
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name + '.memory-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, stat.S_IMODE(path.stat().st_mode))
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def reload_api():
    family = {}
    uid = str(os.getuid())
    for line in subprocess.check_output(['ps', '-u', uid, '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi':
            family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Expected one uWSGI master for gca-backend.'
    os.kill(masters[0], signal.SIGHUP)
    return masters[0]

def snapshot():
    mem = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, value = line.split(':', 1)
        parts = value.split()
        if parts and parts[0].isdigit():
            mem[key] = int(parts[0])
    total = mem.get('MemTotal', 0)
    available = mem.get('MemAvailable', 0)
    rss = []
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,comm=,rss='], text=True).splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[1] == 'uwsgi':
            rss.append({'pid': int(parts[0]), 'rss_mib': round(int(parts[2]) / 1024, 1)})
    return {
        'ram_total_mib': round(total / 1024, 1),
        'ram_available_mib': round(available / 1024, 1),
        'ram_available_pct': round(available * 100 / total, 1) if total else None,
        'swap_used_mib': round((mem.get('SwapTotal', 0) - mem.get('SwapFree', 0)) / 1024, 1),
        'gca_uwsgi_processes': rss,
    }

assert Path.home().name == 'gca-backend'
assert not BACKUP.exists(), 'Backup path already exists.'
assert STAGE.resolve(strict=True).parent == (HOME / 'deploy-staging').resolve(strict=True)
assert file_hash(settings) == EXPECTED_SETTINGS_SHA, 'Production settings changed since preflight.'
assert file_hash(images) == EXPECTED_IMAGES_SHA, 'Production images.py changed since preflight.'
assert file_hash(staged_images) == NEW_IMAGES_SHA, 'Uploaded images.py checksum mismatch.'

before = snapshot()
BACKUP.mkdir(parents=True, mode=0o700)
os.chmod(BACKUP, 0o700)
(BACKUP / 'project').mkdir(mode=0o700)
(BACKUP / 'core').mkdir(mode=0o700)
shutil.copy2(settings, BACKUP / 'project/settings.py')
shutil.copy2(images, BACKUP / 'core/images.py')
original_settings = settings.read_bytes()
original_images = images.read_bytes()
newline = b'\r\n' if b'\r\n' in original_settings else b'\n'
anchor = b'BASE_DIR = Path(__file__).resolve().parent.parent' + newline
assert original_settings.count(anchor) == 1
assert b'CACHES = {' not in original_settings
cache_block = CACHE_BLOCK.encode('utf-8').replace(b'\n', newline)
new_settings = original_settings.replace(anchor, anchor + newline + cache_block + newline, 1)
new_images = staged_images.read_bytes()
compile(new_settings.decode('utf-8'), str(settings), 'exec')
compile(new_images.decode('utf-8'), str(images), 'exec')

manifest = {
    'created_at_utc': datetime.now(timezone.utc).isoformat(),
    'root': str(ROOT),
    'backup': str(BACKUP),
    'files': {
        'project/settings.py': {'before': digest(original_settings), 'after': digest(new_settings)},
        'core/images.py': {'before': digest(original_images), 'after': digest(new_images)},
    },
    'before': before,
}
(BACKUP / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
os.chmod(BACKUP / 'manifest.json', 0o600)

changed = False
reloaded = False
try:
    changed = True
    atomic_write(settings, new_settings)
    atomic_write(images, new_images)
    subprocess.run([API_PYTHON, 'manage.py', 'check'], cwd=ROOT, check=True, capture_output=True, text=True)
    smoke = r"""import os, sys
sys.path.insert(0, APP_ROOT)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
import django; django.setup()
from django.core.cache import caches
from django.core.cache.backends.filebased import FileBasedCache
default = caches['default']
images = caches['image_transforms']
assert getattr(default, '_max_entries', None) == 100
assert isinstance(images, FileBasedCache)
key = 'memory-release-smoke-check'
images.set(key, 'ok', timeout=30)
assert images.get(key) == 'ok'
images.delete(key)
print('cache settings and disk read/write ok')""".replace('APP_ROOT', repr(str(ROOT)))
    result = subprocess.run([API_PYTHON, '-c', smoke], cwd=ROOT, check=True, capture_output=True, text=True)
    cache_check = result.stdout.strip()
    assert cache_check.endswith('ok'), cache_check
    reload_api()
    reloaded = True
    health = None
    for attempt in range(12):
        try:
            with urllib.request.urlopen('https://guiacomararaquara.com.br/api/health/', timeout=15) as response:
                assert response.status == 200
                health = json.loads(response.read()).get('status')
                assert health == 'ok'
            break
        except Exception:
            if attempt == 11:
                raise
            time.sleep(2)
    time.sleep(4)
    after = snapshot()
    manifest.update({'completed_at_utc': datetime.now(timezone.utc).isoformat(), 'after': after, 'health': health, 'cache_check': cache_check})
    (BACKUP / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    os.chmod(BACKUP / 'manifest.json', 0o600)
    print(json.dumps(manifest))
except Exception:
    if changed:
        atomic_write(settings, original_settings)
        atomic_write(images, original_images)
        if reloaded:
            reload_api()
    raise
'''


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_remote(code):
    command = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(IDENTITY), HOST, API_PYTHON + " -",
    ]
    result = subprocess.run(command, input=code, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1])


def main():
    if not IDENTITY.is_file():
        raise SystemExit(f"SSH identity not found: {IDENTITY}")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stage_name = "memory-cache-" + now
    backup_name = "memory-cache-" + now
    local_sha = sha256(LOCAL_IMAGES)
    create_stage = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(IDENTITY), HOST,
        f"mkdir -p -m 700 {API_HOME}/deploy-staging/{stage_name}",
    ]
    subprocess.run(create_stage, check=True, capture_output=True, text=True)
    upload = [
        "scp", "-P", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(IDENTITY), str(LOCAL_IMAGES), f"{HOST}:{API_HOME}/deploy-staging/{stage_name}/images.py",
    ]
    subprocess.run(upload, check=True, capture_output=True, text=True)

    code = (
        "APP_ROOT = " + repr(API_ROOT) + "\n"
        + "API_PYTHON = " + repr(API_PYTHON) + "\n"
        + "STAGE_NAME = " + repr(stage_name) + "\n"
        + "BACKUP_NAME = " + repr(backup_name) + "\n"
        + "EXPECTED_SETTINGS_SHA = '4034fbfcd6e9721b3c58e36c722381b665453bf1bbf09064236c38f75847108d'\n"
        + "EXPECTED_IMAGES_SHA = '20ab32eadd2806b4bcc86c948b2f50bb3d71a31980985cbc5c80b026a9dfc971'\n"
        + "NEW_IMAGES_SHA = " + repr(local_sha) + "\n"
        + "CACHE_BLOCK = " + repr(CACHES_BLOCK) + "\n"
        + REMOTE
    )
    record = run_remote(code)
    record_path = OUTPUT_DIR / "deployment.json"
    record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({'record': str(record_path), 'backup': record['backup'], 'before': record['before'], 'after': record.get('after'), 'health': record.get('health')}))


if __name__ == "__main__":
    main()
