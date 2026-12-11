"""Publish the packaged API and SPA with database/config backups and rollback."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
VERSION = "2.3.21"
REVISION = "r2"
PACKAGE = ROOT / f"output/backoffice-v2/gca-backoffice-{VERSION}-{REVISION}.zip"
HOST = "ip-45-79-2-160.cloudezapp.io"
API_ACCOUNT = "gca-backend"
PUBLIC_ACCOUNT = "app33"
IDENTITIES = {API_ACCOUNT: "cloudez_gca_backend", PUBLIC_ACCOUNT: "codex_cloudez_app33"}
API_ROOT = "/srv/gca-backend.2d4f02a0.configr.cloud/www"
PUBLIC_ROOT = "/srv/app33.2d4f02a0.configr.cloud/www"
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"

REMOTE_COMMON = r'''
import hashlib, json, os, shutil, signal, subprocess, sys, tempfile, zipfile
from pathlib import Path
home = Path.home()
assert home.name == ACCOUNT
root = Path(APP_ROOT).resolve(strict=True)
sys.path.insert(0, str(root))
os.chdir(root)
archive = home / ARCHIVE_NAME
assert hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA
stage_parent = home / 'deploy-staging'
stage_parent.mkdir(mode=0o700, exist_ok=True)
stage = stage_parent / STAGE_NAME
assert stage.parent.resolve() == stage_parent.resolve()
if not stage.exists():
    stage.mkdir(mode=0o700)
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            target = (stage / info.filename).resolve()
            assert stage.resolve() in target.parents, 'Unsafe package path'
        z.extractall(stage)
manifest = json.loads((stage/'manifest.json').read_text())
for name, expected in manifest['files'].items():
    assert hashlib.sha256((stage/name).read_bytes()).hexdigest() == expected, 'Staging file checksum mismatch: ' + name

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

def protected_hashes():
    paths = [root/'project/settings.py', root.parent/'.env', root.parent/'etc/uwsgi/uwsgi.ini']
    return {str(p): digest(p) for p in paths if p.is_file()}

def app_counts():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
    import django
    django.setup()
    from django.apps import apps
    names = ['Business', 'BusinessDailyMetric', 'BusinessAudienceSurvey', 'CouponVoucher', 'Event', 'GuideVisit']
    result = {}
    for name in names:
        model = apps.get_model('core', name, require_ready=True)
        result[name] = model.objects.count()
    return result

def reload_api():
    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi': family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Expected one uWSGI master for this account.'
    os.kill(masters[0], signal.SIGHUP)
    return masters[0]

def rollback(backup, expected):
    backup = Path(backup).resolve(strict=True)
    assert root.parent.resolve() in backup.parents
    manifest = json.loads((backup/'backup-manifest.json').read_text())
    assert Path(manifest['root']).resolve() == root
    for item in manifest['files']:
        target = (root/item['path']).resolve()
        assert root in target.parents
        assert digest(target) == expected[item['path']], 'File changed after release; refusing automatic rollback.'
    for item in reversed(manifest['files']):
        target = root/item['path']
        saved = backup/item['path']
        if item['existed']:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(saved, target)
        else:
            target.unlink(missing_ok=True)
    if ACCOUNT == 'gca-backend': reload_api()
'''

PREFLIGHT = r'''
protected = protected_hashes()
result = {'account': ACCOUNT, 'root': str(root), 'protected': protected}
if ACCOUNT == 'gca-backend':
    runtime_settings = (root/'project/settings.py').read_text()
    assert 'database_config import' in runtime_settings and 'AdministrativeNoIndexMiddleware' in runtime_settings
    assert 'BrowsableAPIRenderer' not in runtime_settings
    subprocess.run([API_PYTHON, 'manage.py', 'check'], cwd=root, check=True, capture_output=True, text=True)
    plan = subprocess.run([API_PYTHON, 'manage.py', 'migrate', 'core', '--plan'], cwd=root, check=True, capture_output=True, text=True).stdout
    pending = [line.strip() for line in plan.splitlines() if line.strip().startswith('core.')]
    assert pending == [], 'Production already has pending migrations: ' + repr(pending)
    applied = subprocess.run([API_PYTHON, 'manage.py', 'showmigrations', 'core'], cwd=root, check=True, capture_output=True, text=True).stdout
    assert sum(' [X]' in line for line in applied.splitlines()) == 34, 'Unexpected production migration state.'
    result['applied_core_migrations'] = sum(' [X]' in line for line in applied.splitlines())
    result['data_counts'] = app_counts()
else:
    assert (root/'index.html').is_file()
    result['index_sha_before'] = digest(root/'index.html')
print(json.dumps(result))
'''

DATABASE_BACKUP = r'''
import os, shlex, subprocess, sys
from datetime import datetime, timezone
sys.path.insert(0, str(Path(APP_ROOT)))
from project.database_config import database_url
import dj_database_url
for line in (root.parent/'.env').read_text().splitlines():
    key, separator, value = line.strip().removeprefix('export ').partition('=')
    if separator and key.strip() == 'DATABASE_URL':
        tokens = shlex.split(value, comments=True)
        if tokens: os.environ.setdefault('DATABASE_URL', tokens[0])
config = dj_database_url.parse(database_url(root))
assert 'postgresql' in config['ENGINE'], 'Expected the production PostgreSQL database.'
destination = home/'deploy-backups/gca-2.3.21-r2-attempt2'
destination.mkdir(parents=True, exist_ok=False, mode=0o700)
os.umask(0o077)
env = dict(os.environ, PGHOST=config['HOST'], PGPORT=str(config.get('PORT') or 5432), PGDATABASE=config['NAME'], PGUSER=config['USER'], PGPASSWORD=config['PASSWORD'])
target = destination/('postgres-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '.dump')
temporary = target.with_suffix('.partial')
try:
    subprocess.run(['pg_dump','--format=custom','--no-owner','--no-acl','--file',str(temporary)], env=env, check=True, capture_output=True)
    listing = subprocess.run(['pg_restore','--list',str(temporary)], check=True, capture_output=True)
    assert listing.stdout and temporary.stat().st_size > 0
    temporary.replace(target)
finally:
    temporary.unlink(missing_ok=True)
print(json.dumps({'backup':str(target),'bytes':target.stat().st_size,'sha256':digest(target),'archive_readable':True}))
'''

def local_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def remote(account, code):
    identity = Path.home() / ".ssh" / IDENTITIES[account]
    host = f"{account}@{HOST}"
    python = API_PYTHON if account == API_ACCOUNT else "python3"
    command = ["ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(identity), host, python + " -"]
    result = subprocess.run(command, input=code, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1]) if lines else {}


def context(account, root, archive_name, archive_sha, stage_name):
    return ("ACCOUNT = " + repr(account) + "\nAPP_ROOT = " + repr(root) + "\nARCHIVE_NAME = " + repr(archive_name) +
            "\nARCHIVE_SHA = " + repr(archive_sha) + "\nSTAGE_NAME = " + repr(stage_name) + "\nAPI_PYTHON = " + repr(API_PYTHON) + "\n" + REMOTE_COMMON)


def upload(account, identity, archive_name):
    host = f"{account}@{HOST}"
    options = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(Path.home()/".ssh"/identity)]
    subprocess.run(["scp", "-P", "22122", *options, str(PACKAGE), host + ":" + archive_name], check=True)


def verify_public():
    import urllib.request
    import urllib.error
    urls = [
        "https://guiacomararaquara.com.br/api/health/",
        "https://guiacomararaquara.com.br/",
        "https://guiacomararaquara.com.br/eventos/",
        "https://guiacomararaquara.com.br/backoffice/",
        "https://guiacomararaquara.com.br/anunciante/",
        "https://guiacomararaquara.com.br/sitemap.xml",
    ]
    result = {}
    for url in urls:
        with urllib.request.urlopen(url, timeout=20) as response:
            assert response.status == 200, url
            result[url] = response.status
            if url.endswith("/api/health/"):
                assert json.loads(response.read()).get("status") == "ok"
    with urllib.request.urlopen("https://guiacomararaquara.com.br/api/social-media/settings/", timeout=20) as response:
        social = json.load(response)
        assert social["facebook_enabled"] is True and social["instagram_enabled"] is True
        assert social["instagram_url"].startswith("https://www.instagram.com/")
        result["social_media_settings"] = "ok"
    try:
        urllib.request.urlopen("https://guiacomararaquara.com.br/mapa/", timeout=20)
        raise AssertionError("The local-only advertiser map became publicly accessible.")
    except urllib.error.HTTPError as error:
        assert error.code == 404, "Unexpected response for the local-only map route: " + str(error.code)
        result["local_only_map"] = error.code
    return result


def apply(account, root, archive_name, archive_sha, stage_name, target):
    code = context(account, root, archive_name, archive_sha, stage_name)
    code += "TARGET = " + repr(target) + "\n"
    if account == API_ACCOUNT:
        code += "BEFORE_COUNTS = " + repr(PREFLIGHT_RESULTS['data_counts']) + "\n"
        code += "PROTECTED_BEFORE = " + repr(PREFLIGHT_RESULTS['protected']) + "\n"
    code += r'''
import subprocess
installer = stage/'install.py'
runner = API_PYTHON if ACCOUNT == 'gca-backend' else 'python3'
command = [runner, str(installer), '--target', TARGET, '--root', str(root)]
if TARGET == 'api': command += ['--python', API_PYTHON]
result = subprocess.run(command, cwd=stage, capture_output=True, text=True)
if result.returncode: raise RuntimeError(result.stdout + result.stderr)
backup_line = next(line.split(': ',1)[1] for line in result.stdout.splitlines() if line.startswith('Backup: '))
manifest = json.loads((stage/'manifest.json').read_text())
prefix = TARGET + '/'
expected = {name[len(prefix):]: digest(stage/name) for name in manifest['files'] if name.startswith(prefix)}
record = {'account':ACCOUNT,'root':str(root),'backup':backup_line,'target':TARGET,'expected':expected,'installed_files':len(expected)}
try:
    if ACCOUNT == 'gca-backend':
        record['uwsgi_master_pid'] = reload_api()
        os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
        import django
        django.setup()
        from django.conf import settings
        settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ['testserver','guiacomararaquara.com.br']
        from django.test import Client
        client = Client()
        checks = {}
        for path in ['/api/health/','/','/eventos/','/robots.txt','/sitemap.xml','/backoffice/','/anunciante/']:
            response = client.get(path)
            checks[path] = response.status_code
            assert response.status_code == 200, path + ' returned ' + str(response.status_code)
        map_response = client.get('/mapa/', HTTP_HOST='guiacomararaquara.com.br')
        checks['/mapa/'] = map_response.status_code
        assert map_response.status_code == 404, 'The production-only local map guard must remain active.'
        counts = app_counts()
        record['data_counts_after'] = counts
        assert counts == BEFORE_COUNTS, 'Production row counts changed during a code-only release.'
        record['protected_after'] = protected_hashes()
        assert record['protected_after'] == PROTECTED_BEFORE, 'Hosting configuration changed during release.'
        record['checks'] = checks
        record['applied_core_migrations'] = sum(' [X]' in line for line in subprocess.check_output([API_PYTHON,'manage.py','showmigrations','core'],cwd=root,text=True).splitlines())
        assert record['applied_core_migrations'] == 34, 'Unexpected production migration state after the release.'
    else:
        record['index_sha_after'] = digest(root/'index.html')
        assert digest(root/'index.html') == expected['index.html']
except Exception:
    rollback(backup_line, expected)
    raise
print(json.dumps(record))
'''
    record = remote(account, code)
    return record


def rollback(record, archive_sha, archive_name):
    account = record["account"]
    code = "ACCOUNT = " + repr(account) + "\nAPP_ROOT = " + repr(record["root"]) + "\nAPI_PYTHON = " + repr(API_PYTHON) + "\n"
    code += r'''
import hashlib, json, os, shutil, signal, subprocess
from pathlib import Path
home = Path.home()
assert home.name == ACCOUNT
root = Path(APP_ROOT).resolve(strict=True)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
def reload_api():
    family = {}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1
    os.kill(masters[0],signal.SIGHUP)
def rollback(backup, expected):
    backup=Path(backup).resolve(strict=True)
    assert root.parent.resolve() in backup.parents
    manifest=json.loads((backup/'backup-manifest.json').read_text())
    assert Path(manifest['root']).resolve()==root
    for item in manifest['files']:
        target=(root/item['path']).resolve()
        assert root in target.parents
        assert digest(target)==expected[item['path']], 'File changed after release; refusing automatic rollback.'
    for item in reversed(manifest['files']):
        target=root/item['path']
        saved=backup/item['path']
        if item['existed']:
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(saved,target)
        else:
            target.unlink(missing_ok=True)
    if ACCOUNT=='gca-backend': reload_api()
'''
    code += "rollback(" + repr(record["backup"]) + ", " + repr(record["expected"]) + ")\nprint(json.dumps({'rolled_back': True, 'account': ACCOUNT}))\n"
    return remote(account, code)


def main():
    global PREFLIGHT_RESULTS
    assert PACKAGE.is_file(), f"Release package missing: {PACKAGE}"
    archive_sha = local_digest(PACKAGE)
    archive_name = PACKAGE.name
    stage_name = PACKAGE.stem + "-" + archive_sha[:8]
    output = ROOT / "docs/records/2026-12-10-advertisement-draft-preview-2.3.21-r2"
    output.mkdir(parents=True, exist_ok=True)
    assert not (output/"deployment.json").exists(), "Release record already exists; use a new revision."
    accounts = [(API_ACCOUNT, API_ROOT), (PUBLIC_ACCOUNT, PUBLIC_ROOT)]
    uploaded, preflight, installed = [], {}, []
    try:
        for account, root in accounts:
            upload(account, IDENTITIES[account], archive_name)
            uploaded.append(account)
            result = remote(account, context(account, root, archive_name, archive_sha, stage_name) + PREFLIGHT)
            preflight[account] = result
            if account == API_ACCOUNT:
                PREFLIGHT_RESULTS = result
            # Check the target-specific installer paths before any production file changes.
            target = 'api' if account == API_ACCOUNT else 'public'
            py = API_PYTHON if account == API_ACCOUNT else 'python3'
            code = context(account, root, archive_name, archive_sha, stage_name)
            code += "import subprocess\ncmd=[" + repr(py) + ",str(stage/'install.py'),'--target'," + repr(target) + ",'--root',str(root),'--check-only']"
            if target == 'api': code += "\ncmd += ['--python', API_PYTHON]"
            code += "\nsubprocess.run(cmd,check=True,capture_output=True,text=True)\nprint(json.dumps({'check_only':True,'account':ACCOUNT,'target':" + repr(target) + "}))\n"
            remote(account, code)
        db_backup = remote(API_ACCOUNT, context(API_ACCOUNT, API_ROOT, archive_name, archive_sha, stage_name) + DATABASE_BACKUP)
        pre_release = {'package':str(PACKAGE),'sha256':archive_sha,'preflight':preflight,'database_backup':db_backup,'started_at':datetime.now(timezone.utc).isoformat()}
        (output/'preflight.json').write_text(json.dumps(pre_release, indent=2))
        for account, root in accounts:
            target = 'api' if account == API_ACCOUNT else 'public'
            record = apply(account, root, archive_name, archive_sha, stage_name, target)
            installed.append(record)
            (output/f'{account}-deployment.json').write_text(json.dumps(record, indent=2))
        public_checks = verify_public()
        verify_env = dict(os.environ, SOCIAL_MEDIA_VERIFY_OUTPUT=str(output/'public-header.json'))
        subprocess.run(['node', str(ROOT/'deployment/verify_public_header.cjs')], cwd=ROOT, check=True, env=verify_env)
        deployment = {'version':VERSION + '-' + REVISION,'sha256':archive_sha,'package_bytes':PACKAGE.stat().st_size,'database_backup':db_backup,'preflight':preflight,'installations':installed,'public_checks':public_checks,'completed_at':datetime.now(timezone.utc).isoformat()}
        (output/'deployment.json').write_text(json.dumps(deployment, indent=2))
        print(json.dumps(deployment, indent=2))
    except Exception:
        for record in reversed(installed):
            rollback(record, archive_sha, archive_name)
        raise


if __name__ == '__main__':
    main()
