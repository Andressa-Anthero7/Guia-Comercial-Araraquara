"""Version consent for external embeds and preserve existing analytics gates."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
HOST = "ip-45-79-2-160.cloudezapp.io"
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"

REMOTE = r'''
import hashlib, json, os, shlex, signal, subprocess, sys, tempfile
from pathlib import Path

DRY_RUN = False
root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
assert Path.home().name == 'gca-backend'
os.chdir(root)
sys.path.insert(0, str(root))
envfile = root.parent/'.env'
for line in envfile.read_text().splitlines():
    key, sep, value = line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts = shlex.split(value, comments=True)
        if parts: os.environ[key.strip()] = parts[0]
for line in (root.parent/'etc/uwsgi/uwsgi.ini').read_text().splitlines():
    name, sep, value = line.strip().partition('=')
    if sep and name.strip() == 'env':
        key, sep, content = value.strip().partition('=')
        if sep: os.environ[key] = content.strip()

relative = ['core/views.py', 'core/metrics.py', 'core/guide_analytics.py']
paths = {name: root/name for name in relative}
original = {name: path.read_bytes() for name, path in paths.items()}
texts = {name: data.decode('utf-8') for name, data in original.items()}

views = texts['core/views.py']
start = '    analytics = request.data.get("analytics")'
end = '    request.session["gca_cookie_consent"] = consent'
assert views.count(start) == 1 and views.count(end) == 1, 'Expected current cookie consent handler in core/views.py'
block_start = views.index(start)
block_end = views.index(end, block_start) + len(end)
replacement = ('    analytics = request.data.get("analytics")\n'
               '    marketing = request.data.get("marketing")\n'
               '    external = request.data.get("external", False)\n'
               '    if not isinstance(analytics, bool) or not isinstance(marketing, bool) or not isinstance(external, bool):\n'
               '        return Response({"detail": "Informe preferencias booleanas válidas."}, status=status.HTTP_400_BAD_REQUEST)\n'
               '    consent = {"version": 3, "analytics": analytics, "marketing": marketing, "external": external}\n')
views = views[:block_start] + replacement + views[block_end:]
assert views.count('consent.get("version") != 2') == 2, 'Expected both current metric guards in core/views.py'
views = views.replace('consent.get("version") != 2', 'consent.get("version") != 3')
texts['core/views.py'] = views

for name in ('core/metrics.py', 'core/guide_analytics.py'):
    text = texts[name]
    assert text.count('consent.get("version") != 2') == 1, 'Expected current consent v2 guard in ' + name
    texts[name] = text.replace('consent.get("version") != 2', 'consent.get("version") != 3')

updated = {name: text.encode('utf-8') for name, text in texts.items()}
for name, data in updated.items(): compile(data.decode('utf-8-sig'), str(paths[name]), 'exec')
protected_paths = [root/'project/settings.py', envfile, root.parent/'etc/uwsgi/uwsgi.ini']
protected = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in protected_paths}
if DRY_RUN:
    print(json.dumps({'dry_run': True, 'files': relative, 'migrations': False, 'configuration_unchanged': True}))
    raise SystemExit(0)

backup = Path(tempfile.mkdtemp(prefix='external-consent-v3-', dir=Path.home()))
for name, data in original.items():
    saved = backup/name
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_bytes(data)

def replace(path, data):
    fd, temporary = tempfile.mkstemp(prefix='.gca-consent-v3-', dir=path.parent)
    with os.fdopen(fd, 'wb') as stream: stream.write(data)
    os.chmod(temporary, 0o644)
    os.replace(temporary, path)

changed = []
try:
    for name, data in updated.items():
        replace(paths[name], data)
        changed.append(name)
    check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    migrations = subprocess.run([sys.executable, 'manage.py', 'makemigrations', '--check', '--dry-run'], cwd=root, capture_output=True, text=True)
    assert migrations.returncode == 0, migrations.stderr
    assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest for path, digest in protected.items())
    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi': family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    for name in reversed(changed): replace(paths[name], original[name])
    raise

record = {'backup': str(backup), 'files': relative, 'check': check.stdout.strip(),
          'migrations': migrations.stdout.strip(), 'configuration_unchanged': True,
          'restart': 'uWSGI master received SIGHUP'}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''


def main(dry_run=False):
    remote = REMOTE.replace('DRY_RUN = False', 'DRY_RUN = True', 1) if dry_run else REMOTE
    command = [
        'ssh', '-p', '22122', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
        '-i', str(Path.home()/'.ssh/cloudez_gca_backend'),
        f'gca-backend@{HOST}', f'{API_PYTHON} -',
    ]
    result = subprocess.run(command, input=remote, text=True, encoding='utf-8', capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f'Consent v3 publish failed ({result.returncode}).')
    record = json.loads(result.stdout)
    if not dry_run:
        output = ROOT/'output/external-services-consent-2026-12-03'
        output.mkdir(parents=True, exist_ok=True)
        (output/'backend-deployment.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    print(json.dumps(record))


if __name__ == '__main__':
    main()
