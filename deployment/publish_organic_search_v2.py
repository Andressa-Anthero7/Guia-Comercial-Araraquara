"""Release live public HTML with source/config backups and coordinated rollback.

Uses the existing frontend publisher (assets first, index last). Changes only
the listed backend sources, one middleware entry, and application-owned nginx
snippets; hosting-generated config, environment, TLS and database are retained.
"""
import base64
import json
from pathlib import Path
import subprocess
import sys

from publish_frontend import main as publish_frontend

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/records/2026-10-14-organic-search"
HOST = "ip-45-79-2-160.cloudezapp.io"
IDENTITIES = {"app33": "codex_cloudez_app33", "gca-backend": "cloudez_gca_backend"}
BACKEND_FILES = ["core/organic_search.py", "project/urls.py", "core/templates/core/seo/head.html",
                 "core/templates/core/seo/home.html", "core/templates/core/seo/business.html"]

REMOTE_COMMON = r'''
import base64, hashlib, json, os, shlex, signal, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
home = Path.home()
assert home.name == ACCOUNT
root = Path('/srv/' + ACCOUNT + '.2d4f02a0.configr.cloud')

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None

def reload_backend():
    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi': family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1
    os.kill(masters[0], signal.SIGHUP)

def reload_nginx():
    p = subprocess.run(['sudo', '-n', '/usr/local/bin/cez', '--reload-service', 'nginx'], capture_output=True, text=True)
    if p.returncode: raise RuntimeError('Nginx reload rejected: ' + p.stdout + p.stderr)

def replace(target, content):
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.gca-organic-', dir=target.parent)
    with os.fdopen(fd, 'wb') as stream: stream.write(content)
    os.chmod(name, 0o644)
    os.replace(name, target)

def environment():
    env = dict(os.environ)
    for line in (root/'.env').read_text().splitlines():
        key, sep, value = line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            parts = shlex.split(value, comments=True)
            if parts: env[key.strip()] = parts[0]
    for line in (root/'etc/uwsgi/uwsgi.ini').read_text().splitlines():
        key, sep, value = line.partition('=')
        if sep and key.strip() == 'env':
            key, sep, value = value.strip().partition('=')
            if sep: env[key] = value.strip()
    return env
'''

REMOTE_INSTALL = r'''
files = {name: base64.b64decode(data) for name, data in PAYLOAD.items()}
if ACCOUNT == 'gca-backend':
    settings = (root/'www/project/settings.py').read_text()
    assert settings.count('MIDDLEWARE = [') == 1
    middleware = '    "core.organic_search.AdministrativeNoIndexMiddleware",\n'
    if middleware.strip() not in settings:
        settings = settings.replace('MIDDLEWARE = [\n', 'MIDDLEWARE = [\n' + middleware, 1)
    assert middleware.strip() in settings
    files['www/project/settings.py'] = settings.encode()
for name, expected in BASELINE.items():
    assert digest(root/name) == expected, 'File diverged after preflight: ' + name
protected_paths = [p for p in [root/'.env', root/'etc/nginx/server.conf', root/'etc/nginx/domain_ssl.conf', root/'etc/nginx/dynamic_ssl.conf', root/'etc/uwsgi/uwsgi.ini'] if p.is_file() and os.access(p, os.R_OK)]
protected = {str(p): digest(p) for p in protected_paths}
backup = Path(tempfile.mkdtemp(prefix='organic-search-v2-', dir=home))
previous = {name: (root/name).exists() for name in files}
for name, exists in previous.items():
    target = (root/name).resolve()
    assert root.resolve() in target.parents
    if exists:
        saved = backup/name
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(target.read_bytes())
(backup/'previous.json').write_text(json.dumps(previous, indent=2))
changed = []
try:
    for name, content in files.items():
        if name.endswith('.py'): compile(content, name, 'exec')
        replace(root/name, content)
        changed.append(name)
    assert all(digest(Path(p)) == d for p, d in protected.items())
    if ACCOUNT == 'gca-backend':
        check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root/'www', env=environment(), capture_output=True, text=True)
        assert check.returncode == 0, check.stderr
        reload_backend()
        # Verify with a fresh Django process using current code and production DB.
        # No fixtures, migrations, or catalog writes occur in production.
        code = "import django; django.setup(); from django.test import Client; from django.conf import settings; settings.ALLOWED_HOSTS += ['testserver']; c=Client(); r=c.get('/sitemap.xml'); assert r.status_code==200 and b'/empresa/' in r.content; assert c.get('/backoffice')['X-Robots-Tag']=='noindex, nofollow'; print('ok')"
        test = subprocess.run([sys.executable, '-c', "import os; os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings'); " + code], cwd=root/'www', env=environment(), capture_output=True, text=True)
        assert test.returncode == 0, test.stderr
        for attempt in range(20):
            try:
                with urllib.request.urlopen('https://guiacomararaquara.com.br/api/health/', timeout=5) as res:
                    assert json.load(res)['status'] == 'ok'
                break
            except Exception:
                if attempt == 19: raise
                time.sleep(1)
    else:
        reload_nginx()
        for attempt in range(20):
            try:
                with urllib.request.urlopen('https://guiacomararaquara.com.br/', timeout=10) as res:
                    html = res.read()
                    assert b'data-gca-server-content' in html and b'rel="canonical"' in html
                with urllib.request.urlopen('https://guiacomararaquara.com.br/sitemap.xml', timeout=10) as res:
                    assert b'/empresa/' in res.read()
                break
            except Exception:
                if attempt == 19: raise
                time.sleep(1)
except Exception:
    for name in reversed(changed):
        if previous[name]: replace(root/name, (backup/name).read_bytes())
        else: (root/name).unlink(missing_ok=True)
    if ACCOUNT == 'gca-backend': reload_backend()
    else: reload_nginx()
    raise
record = {'account': ACCOUNT, 'root': str(root), 'backup': str(backup), 'files': {name: digest(root/name) for name in files}, 'protected_config_preserved': True, 'database_unchanged_by_release': True}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''

REMOTE_ROLLBACK = r'''
backup = Path(BACKUP).resolve()
assert home.resolve() in backup.parents
previous = json.loads((backup/'previous.json').read_text())
expected = dict(EXPECTED)
if ARCHIVE_DIGEST:
    import zipfile
    archive = home/('frontend-' + ARCHIVE_DIGEST[:12] + '.zip')
    assert digest(archive) == ARCHIVE_DIGEST
    with zipfile.ZipFile(archive) as package:
        expected = {name: hashlib.sha256(package.read(name)).hexdigest() for name in previous}
for name in previous:
    assert digest(Path(TARGET_ROOT)/name) == expected[name], 'Later change detected; review rollback: ' + name
for name, exists in previous.items():
    target = (Path(TARGET_ROOT)/name).resolve()
    assert Path(TARGET_ROOT).resolve() in target.parents
    if exists: replace(target, (backup/name).read_bytes())
    else: target.unlink(missing_ok=True)
if KIND == 'backend': reload_backend()
elif KIND == 'nginx': reload_nginx()
print(json.dumps({'restored': str(backup), 'kind': KIND}))
'''


def remote(account, code):
    options = ['-p', '22122', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home()/'.ssh'/IDENTITIES[account])]
    python = '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python' if account == 'gca-backend' else 'python3'
    result = subprocess.run(['ssh', *options, account + '@' + HOST, python + ' -'], input=code, text=True, encoding='utf-8', capture_output=True)
    if result.returncode: raise RuntimeError(result.stderr or result.stdout)
    return json.loads(result.stdout)


def install(account, payload, record_name, expected=None):
    names = list(payload) + (['www/project/settings.py'] if account == 'gca-backend' else [])
    preflight = 'ACCOUNT = ' + repr(account) + '\n' + REMOTE_COMMON + '\nprint(json.dumps({n: digest(root/n) for n in ' + repr(names) + '}))'
    baseline = remote(account, preflight)
    if expected is not None and baseline != expected:
        raise RuntimeError('Routing configuration changed during preflight')
    (OUTPUT/(record_name + '-baseline.json')).write_text(json.dumps(baseline, indent=2))
    data = {name: base64.b64encode(content).decode() for name, content in payload.items()}
    code = 'ACCOUNT = ' + repr(account) + '\nBASELINE = ' + repr(baseline) + '\nPAYLOAD = ' + repr(data) + '\n' + REMOTE_COMMON + REMOTE_INSTALL
    record = remote(account, code)
    (OUTPUT/(record_name + '-deployment.json')).write_text(json.dumps(record, indent=2))
    print(json.dumps(record), flush=True)
    return record


def rollback_record(record, kind):
    code = 'ACCOUNT = ' + repr(record['account']) + '\nBACKUP = ' + repr(record['backup']) + '\nTARGET_ROOT = ' + repr(record['root']) + '\nKIND = ' + repr(kind) + '\nEXPECTED = ' + repr(record.get('files', {})) + '\nARCHIVE_DIGEST = ' + repr(record.get('sha256', '')) + '\n' + REMOTE_COMMON + REMOTE_ROLLBACK
    return remote(record['account'], code)


def rollback():
    restored = []
    for name, kind in [('nginx-deployment.json', 'nginx'), ('deployment.json', 'frontend'), ('backend-deployment.json', 'backend')]:
        file = OUTPUT/name
        if not file.exists(): continue
        records = json.loads(file.read_text())
        if not isinstance(records, list): records = [records]
        for record in reversed(records): restored.append(rollback_record(record, kind))
    (OUTPUT/'rollback.json').write_text(json.dumps(restored, indent=2))
    print(json.dumps(restored), flush=True)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if '--rollback' in sys.argv:
        rollback()
        return
    # Do not overwrite an existing release's restoration records.
    assert not (OUTPUT/'backend-deployment.json').exists(), 'Release already exists; retain its backup records.'
    try:
        payload = {'www/' + name: (ROOT/'backend'/name).read_bytes() for name in BACKEND_FILES}
        install('gca-backend', payload, 'backend')
        publish_frontend(output=OUTPUT)
        payload = {
            'etc/nginx/conf.d/gca-force-https.conf': (ROOT/'deployment/nginx-canonical-domain.conf').read_bytes(),
            'etc/nginx/conf.d/gca-portal-routes.conf': (ROOT/'deployment/nginx-portal-routes.conf').read_bytes(),
            'etc/nginx/conf.d/gca-organic-search.conf': (ROOT/'deployment/nginx-organic-search.conf').read_bytes(),
        }
        install('app33', payload, 'nginx')
        subprocess.run(['node', str(ROOT/'deployment/verify_organic_search.cjs'), 'https://guiacomararaquara.com.br'], cwd=ROOT, check=True)
    except Exception:
        rollback()
        raise


if __name__ == '__main__':
    main()
