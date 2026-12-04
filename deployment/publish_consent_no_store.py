"""Prevent shared caches from serving stale visitor consent responses."""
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

path = root/'core/views.py'
original = path.read_bytes()
text = original.decode('utf-8')
get_old = '        return Response({"consent": request.session.get("gca_cookie_consent")})'
get_new = ('        response = Response({"consent": request.session.get("gca_cookie_consent")})\n'
           '        response["Cache-Control"] = "private, no-store"\n'
           '        return response')
post_old = '    return Response({"consent": consent})'
post_new = ('    response = Response({"consent": consent})\n'
            '    response["Cache-Control"] = "private, no-store"\n'
            '    return response')
assert text.count(get_old) == 1 and text.count(post_old) == 1, 'Expected v3 cookie consent response handlers.'
text = text.replace(get_old, get_new).replace(post_old, post_new)
assert text.count('response["Cache-Control"] = "private, no-store"') == 2
compile(text, str(path), 'exec')
protected_paths = [root/'project/settings.py', envfile, root.parent/'etc/uwsgi/uwsgi.ini']
protected = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in protected_paths}
if DRY_RUN:
    print(json.dumps({'dry_run': True, 'file': 'core/views.py', 'cache_control': 'private, no-store', 'configuration_unchanged': True}))
    raise SystemExit(0)

backup = Path(tempfile.mkdtemp(prefix='consent-no-store-', dir=Path.home()))
(backup/'views.py').write_bytes(original)
fd, temporary = tempfile.mkstemp(prefix='.gca-consent-', dir=path.parent)
changed = False
try:
    with os.fdopen(fd, 'wb') as stream: stream.write(text.encode('utf-8'))
    os.chmod(temporary, 0o644)
    os.replace(temporary, path)
    changed = True
    check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    migrations = subprocess.run([sys.executable, 'manage.py', 'makemigrations', '--check', '--dry-run'], cwd=root, capture_output=True, text=True)
    assert migrations.returncode == 0, migrations.stderr
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest for p, digest in protected.items()), 'Configuration changed unexpectedly.'
    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi': family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    if changed:
        fd, rollback = tempfile.mkstemp(prefix='.gca-consent-rollback-', dir=path.parent)
        with os.fdopen(fd, 'wb') as stream: stream.write(original)
        os.chmod(rollback, 0o644)
        os.replace(rollback, path)
    raise

record = {'backup': str(backup), 'file': 'core/views.py', 'check': check.stdout.strip(),
          'migrations': migrations.stdout.strip(), 'configuration_unchanged': True,
          'cache_control': 'private, no-store', 'restart': 'uWSGI master received SIGHUP'}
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
        raise RuntimeError(result.stderr.strip() or f'Consent cache-header publish failed ({result.returncode}).')
    record = json.loads(result.stdout)
    if not dry_run:
        output = ROOT/'output/external-services-consent-2026-12-03'
        output.mkdir(parents=True, exist_ok=True)
        (output/'backend-cache-header-deployment.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    print(json.dumps(record))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    main(parser.parse_args().dry_run)
