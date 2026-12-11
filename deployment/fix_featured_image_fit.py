"""Fill featured advertiser image frames without publishing the rest of the site."""
import hashlib
import json
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOST = "ip-45-79-2-160.cloudezapp.io"
API_IDENTITY = Path.home() / ".ssh" / "cloudez_gca_backend"
PUBLIC_IDENTITY = Path.home() / ".ssh" / "codex_cloudez_app33"
HTML = ROOT / "frontend" / "dist" / "index.html"
CSS = ROOT / "frontend" / "dist" / "assets" / "business-card-image-priority-v1.css"
OUTPUT = ROOT / "docs" / "records" / "2.3.20-social-media-hub" / "featured-image-hotfix.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ssh(account, identity, code):
    command = [
        "ssh", "-4", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(identity), f"{account}@{HOST}",
        ("/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python" if account == "gca-backend" else "python3") + " -",
    ]
    result = subprocess.run(command, input=code, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1]) if lines else {}


def apply_api(index_text, css_text, backup_name):
    files = {
        "index.html": index_text,
        "assets/business-card-image-priority-v1.css": css_text,
    }
    code = f"APP_ROOT='/srv/gca-backend.2d4f02a0.configr.cloud/www/backoffice_frontend'\nBACKUP_NAME={backup_name!r}\nFILES={files!r}\n" + r'''
import hashlib, json, os, shutil, tempfile
from pathlib import Path
home=Path.home(); assert home.name=='gca-backend'
root=Path(APP_ROOT).resolve(strict=True)
backup_root=home/'deploy-backups'/'featured-image-fit-2026-12-09'/BACKUP_NAME
backup_root.mkdir(mode=0o700,parents=True,exist_ok=False)
expected_query=b'business-card-image-priority-v1.css?v=20261209-featured-fill'
old_query=b'business-card-image-priority-v1.css?v=20261203-full-image'
old_index=(root/'index.html').read_bytes()
assert old_query in old_index and b'social-media-posts-v1.js' not in old_index
saved=[]
for relative,content in FILES.items():
    target=(root/relative).resolve(); assert root in target.parents
    before=target.read_bytes()
    (backup_root/relative).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(target,backup_root/relative)
    saved.append({'path':relative,'before_sha256':hashlib.sha256(before).hexdigest(),'after_sha256':hashlib.sha256(content.encode()).hexdigest()})
    if relative=='index.html': assert expected_query not in before
    fd,name=tempfile.mkstemp(prefix='.featured-image-fit-',dir=target.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(content.encode())
        temp.chmod(target.stat().st_mode & 0o777)
        os.replace(temp,target)
    finally: temp.unlink(missing_ok=True)
(backup_root/'manifest.json').write_text(json.dumps({'root':str(root),'files':saved},indent=2))
print(json.dumps({'account':home.name,'root':str(root),'backup':str(backup_root),'files':saved}))
'''
    return ssh("gca-backend", API_IDENTITY, code)


def apply_public(css_text, backup_name):
    code = f"APP_ROOT='/srv/app33.2d4f02a0.configr.cloud/www'\nBACKUP_NAME={backup_name!r}\nCONTENT={css_text!r}\n" + r'''
import hashlib, json, os, shutil, tempfile
from pathlib import Path
home=Path.home(); assert home.name=='app33'
root=Path(APP_ROOT).resolve(strict=True)
target=root/'assets/business-card-image-priority-v1.css'
before=target.read_bytes()
backup_root=home/'deploy-backups'/'featured-image-fit-2026-12-09'/BACKUP_NAME
backup_root.mkdir(mode=0o700,parents=True,exist_ok=False)
shutil.copy2(target,backup_root/target.name)
fd,name=tempfile.mkstemp(prefix='.featured-image-fit-',dir=target.parent)
temp=Path(name)
try:
    with os.fdopen(fd,'wb') as stream: stream.write(CONTENT.encode())
    temp.chmod(target.stat().st_mode & 0o777)
    os.replace(temp,target)
finally: temp.unlink(missing_ok=True)
data={'account':home.name,'root':str(root),'backup':str(backup_root),'file':str(target),'before_sha256':hashlib.sha256(before).hexdigest(),'after_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
(backup_root/'manifest.json').write_text(json.dumps(data,indent=2))
print(json.dumps(data))
'''
    return ssh("app33", PUBLIC_IDENTITY, code)


def main():
    index_text = HTML.read_text(encoding="utf-8")
    css_text = CSS.read_text(encoding="utf-8")
    assert "v=20261209-featured-fill" in index_text
    assert "object-fit: cover !important" in css_text
    stamp = datetime.now(timezone.utc).strftime("%H%M%S")
    api_record = apply_api(index_text, css_text, "api-" + stamp)
    try:
        public_record = apply_public(css_text, "public-" + stamp)
    except Exception:
        # Restore the exact API files if the mirror update fails.
        code = f"BACKUP={api_record['backup']!r}\nROOT={api_record['root']!r}\n" + r'''
import json, os, tempfile
from pathlib import Path
root=Path(ROOT).resolve(strict=True); backup=Path(BACKUP).resolve(strict=True)
manifest=json.loads((backup/'manifest.json').read_text())
for item in manifest['files']:
    target=root/item['path']; saved=backup/item['path']
    fd,name=tempfile.mkstemp(prefix='.featured-image-rollback-',dir=target.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(saved.read_bytes())
        temp.chmod(target.stat().st_mode & 0o777); os.replace(temp,target)
    finally: temp.unlink(missing_ok=True)
print(json.dumps({'rolled_back':True}))
'''
        ssh("gca-backend", API_IDENTITY, code)
        raise
    with urllib.request.urlopen("https://guiacomararaquara.com.br/") as response:
        homepage = response.read()
    with urllib.request.urlopen("https://guiacomararaquara.com.br/backoffice/gestao/social-media") as response:
        hub = response.read()
    assert b"business-card-image-priority-v1.css?v=20261209-featured-fill" in homepage
    assert b"business-card-image-priority-v1.css?v=20261209-featured-fill" in hub
    with urllib.request.urlopen("https://guiacomararaquara.com.br/assets/business-card-image-priority-v1.css?v=20261209-featured-fill") as response:
        served_css = response.read()
    assert b"object-fit: cover !important" in served_css
    OUTPUT.write_text(json.dumps({"api":api_record,"public":public_record,"verification":{"public_home":200,"backoffice_hub":200,"featured_image_rule":"cover"}},indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"api":api_record,"public":public_record,"verification":{"public_home":200,"backoffice_hub":200,"featured_image_rule":"cover"}},indent=2,ensure_ascii=False))


if __name__ == "__main__":
    main()
