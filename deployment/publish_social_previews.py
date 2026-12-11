"""Publish only the built SPA files for the social media hub release."""
import hashlib
import json
import re
import subprocess
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERSION = "2.3.20"
REVISION = "r4"
HOST = "ip-45-79-2-160.cloudezapp.io"
API_ACCOUNT = "gca-backend"
PUBLIC_ACCOUNT = "app33"
IDENTITIES = {API_ACCOUNT: "cloudez_gca_backend", PUBLIC_ACCOUNT: "codex_cloudez_app33"}
API_ROOT = "/srv/gca-backend.2d4f02a0.configr.cloud/www"
PUBLIC_ROOT = "/srv/app33.2d4f02a0.configr.cloud/www"
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"
DIST = ROOT / "frontend" / "dist"
OUTPUT = ROOT / "output" / "backoffice-v2"
PACKAGE = OUTPUT / f"gca-backoffice-{VERSION}-{REVISION}.zip"
RECORD_DIR = ROOT / "docs" / "records" / f"{VERSION}-advertisement-form-r4"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def make_package():
    assert (DIST / "index.html").is_file(), "Build the frontend before packaging."
    output_files = {}
    for source in DIST.rglob("*"):
        if not source.is_file():
            continue
        relative = source.relative_to(DIST).as_posix()
        output_files[f"api/backoffice_frontend/{relative}"] = source
        output_files[f"public/{relative}"] = source
    index = (DIST / "index.html").read_text(encoding="utf-8")
    assert "social-media-posts-v1.js" not in index, "The obsolete DOM patch must not be shipped."
    assert "assets/index-" in index
    manifest = {
        "version": f"{VERSION}-{REVISION}",
        "migrate_core": False,
        "files": {name: digest(path.read_bytes()) for name, path in output_files.items()},
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if PACKAGE.exists():
        with zipfile.ZipFile(PACKAGE) as archive:
            existing = json.loads(archive.read("manifest.json"))
            assert existing == manifest, "Existing release package does not match the current build."
            for name, expected in manifest["files"].items():
                assert digest(archive.read(name)) == expected
        return manifest, digest(PACKAGE.read_bytes())
    with zipfile.ZipFile(PACKAGE, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, source in output_files.items():
            archive.write(source, name)
        archive.writestr("manifest.json", json.dumps(manifest, indent=2))
        archive.write(ROOT / "deployment" / "install_backoffice_release.py", "install.py")
        archive.write(ROOT / "deployment" / f"PORTAL-{VERSION}-{REVISION}.md", "LEIA-ME.md")
    package_sha = digest(PACKAGE.read_bytes())
    PACKAGE.with_suffix(".sha256").write_text(f"{package_sha}  {PACKAGE.name}\n", encoding="utf-8")
    return manifest, package_sha


def remote(account, code):
    identity = Path.home() / ".ssh" / IDENTITIES[account]
    python = API_PYTHON if account == API_ACCOUNT else "python3"
    command = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(identity), f"{account}@{HOST}", python + " -",
    ]
    result = subprocess.run(command, input=code, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1]) if lines else {}


def upload(account):
    identity = Path.home() / ".ssh" / IDENTITIES[account]
    command = [
        "scp", "-P", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=25",
        "-i", str(identity), str(PACKAGE), f"{account}@{HOST}:{PACKAGE.name}",
    ]
    for attempt in range(2):
        try:
            subprocess.run(command, check=True)
            return
        except subprocess.CalledProcessError:
            if attempt:
                raise


def install(account, root, target, package_sha):
    python = API_PYTHON if account == API_ACCOUNT else "python3"
    code = f"ACCOUNT={account!r}\nAPP_ROOT={root!r}\nARCHIVE={PACKAGE.name!r}\nARCHIVE_SHA={package_sha!r}\nTARGET={target!r}\nAPI_PYTHON={API_PYTHON!r}\nPYTHON={python!r}\n" + r'''
import hashlib, json, os, shutil, subprocess, zipfile
from pathlib import Path
home=Path.home()
assert home.name==ACCOUNT
root=Path(APP_ROOT).resolve(strict=True)
archive=home/ARCHIVE
assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE_SHA
stage_parent=home/'deploy-staging'; stage_parent.mkdir(mode=0o700,exist_ok=True)
stage=stage_parent/(ARCHIVE+'-'+ARCHIVE_SHA[:8])
if stage.exists(): shutil.rmtree(stage)
stage.mkdir(mode=0o700)
with zipfile.ZipFile(archive) as bundle:
    for info in bundle.infolist():
        target=(stage/info.filename).resolve()
        assert stage.resolve() in target.parents
    bundle.extractall(stage)
manifest=json.loads((stage/'manifest.json').read_text())
for name,expected in manifest['files'].items():
    assert hashlib.sha256((stage/name).read_bytes()).hexdigest()==expected
assert manifest['migrate_core'] is False
installer=stage/'install.py'
runner=API_PYTHON if ACCOUNT=='gca-backend' else 'python3'
check=[runner,str(installer),'--target',TARGET,'--root',str(root),'--check-only']
if TARGET=='api': check += ['--python',API_PYTHON]
subprocess.run(check,check=True,capture_output=True,text=True)

def protected_hashes():
    paths=[root/'project/settings.py',root.parent/'.env',root.parent/'etc/uwsgi/uwsgi.ini'] if ACCOUNT=='gca-backend' else []
    return {str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths if path.is_file()}

def app_counts():
    if ACCOUNT!='gca-backend': return {}
    import sys
    sys.path.insert(0,str(root))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
    import django
    django.setup()
    from django.apps import apps
    names=['Business','BusinessDailyMetric','BusinessAudienceSurvey','CouponVoucher','Event','GuideVisit','GuideSocialMediaSettings','SocialMediaPost']
    counts={}
    for name in names:
        try: model=apps.get_model('core',name)
        except LookupError: continue
        counts[name]=model.objects.count()
    return counts

protected_before=protected_hashes()
counts_before=app_counts()
result=subprocess.run([runner,str(installer),'--target',TARGET,'--root',str(root)]+(['--python',API_PYTHON] if TARGET=='api' else []),check=True,capture_output=True,text=True)
backup=next((line.removeprefix('Backup: ') for line in result.stdout.splitlines() if line.startswith('Backup: ')),None)
assert backup
assert protected_hashes()==protected_before, 'Hosting config changed during frontend install.'
counts_after=app_counts()
assert counts_after==counts_before, 'Database row counts changed during frontend install.'
index=(root/('backoffice_frontend/index.html' if TARGET=='api' else 'index.html'))
assert b'social-media-posts-v1.js' not in index.read_bytes(), 'Legacy DOM patch still included in the SPA HTML.'
print(json.dumps({'account':ACCOUNT,'root':str(root),'target':TARGET,'backup':backup,'protected':protected_before,'data_counts_before':counts_before,'data_counts_after':counts_after,'index_sha256':hashlib.sha256(index.read_bytes()).hexdigest(),'installer_output':result.stdout.strip()}))
'''
    return remote(account, code)


def rollback(record):
    account = record["account"]
    root = record["root"]
    code = f"ACCOUNT={account!r}\nAPP_ROOT={root!r}\nBACKUP={record['backup']!r}\n" + r'''
import json, shutil
from pathlib import Path
home=Path.home(); assert home.name==ACCOUNT
root=Path(APP_ROOT).resolve(strict=True)
backup=Path(BACKUP).resolve(strict=True)
assert root.parent.resolve() in backup.parents
manifest=json.loads((backup/'backup-manifest.json').read_text())
assert Path(manifest['root']).resolve()==root
for item in reversed(manifest['files']):
    target=(root/item['path']).resolve(); assert root in target.parents
    saved=backup/item['path']
    if item['existed']: shutil.copy2(saved,target)
    else: target.unlink(missing_ok=True)
print(json.dumps({'rolled_back':True,'account':ACCOUNT}))
'''
    return remote(account, code)


def fetch(url):
    with urllib.request.urlopen("https://guiacomararaquara.com.br" + url, timeout=25) as response:
        return response.status, response.read()


def verify():
    status, html = fetch("/backoffice/gestao/social-media")
    assert status == 200 and b"social-media-posts-v1.js" not in html
    main_match = re.search(rb'src="(/assets/index-[^"]+\.js)"', html)
    assert main_match
    status, main_bundle = fetch(main_match.group(1).decode())
    assert status == 200
    management_match = re.search(rb"assets/Management-[A-Za-z0-9_-]+\.js", main_bundle)
    assert management_match, "The published SPA does not reference the backoffice hub bundle."
    status, management = fetch("/" + management_match.group().decode())
    assert status == 200
    assert b"advertisement-preview" in management and b"Escolher foto" in management and b"Enviar v\xc3\xaddeo" in management and b"Link do v\xc3\xaddeo" not in management and b"Pr\xc3\xa9via da imagem que ser\xc3\xa1 compartilhada" in management, "Advertisement card or share-image preview is missing, or a video link field remains."
    status, _ = fetch("/api/health/")
    assert status == 200
    status, _ = fetch("/api/social-media/settings/")
    assert status == 200
    try:
        fetch("/api/social-media/posts/")
        raise AssertionError("Social posts endpoint unexpectedly allows anonymous access.")
    except urllib.error.HTTPError as error:
        assert error.code == 403
    try:
        fetch("/mapa/")
        raise AssertionError("Advertiser map became available in production.")
    except urllib.error.HTTPError as error:
        assert error.code == 404
    return {"backoffice_route": 200, "legacy_dom_patch": "absent", "main_bundle": 200, "management_bundle": 200, "hub_component": "present", "api_health": 200, "social_settings": 200, "social_posts_anonymous": 403, "local_only_map": 404}


def main():
    assert not (RECORD_DIR / "deployment.json").exists(), f"Release already completed: {RECORD_DIR}"
    manifest, package_sha = make_package()
    uploaded=[]
    installed=[]
    RECORD_DIR.mkdir(parents=True, exist_ok=True)
    try:
        for account in (API_ACCOUNT, PUBLIC_ACCOUNT):
            upload(account)
            uploaded.append(account)
        installed.append(install(API_ACCOUNT, API_ROOT, "api", package_sha))
        installed.append(install(PUBLIC_ACCOUNT, PUBLIC_ROOT, "public", package_sha))
        checks=verify()
        record={"release":f"{VERSION}-{REVISION}","package":str(PACKAGE),"sha256":package_sha,"files":manifest["files"],"installations":installed,"verification":checks,"completed_at":datetime.now(timezone.utc).isoformat()}
        (RECORD_DIR/"deployment.json").write_text(json.dumps(record,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        print(json.dumps(record,indent=2,ensure_ascii=False))
    except Exception:
        for result in reversed(installed):
            rollback(result)
        raise


if __name__ == "__main__":
    main()
