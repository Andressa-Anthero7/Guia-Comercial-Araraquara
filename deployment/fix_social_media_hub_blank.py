"""Remove the obsolete DOM patch that breaks the React social media hub."""
import hashlib
import json
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOST = "ip-45-79-2-160.cloudezapp.io"
ACCOUNT = "gca-backend"
IDENTITY = Path.home() / ".ssh" / "cloudez_gca_backend"
REMOTE_ROOT = "/srv/gca-backend.2d4f02a0.configr.cloud/www/backoffice_frontend"
LOCAL_INDEX = ROOT / "backend" / "backoffice_frontend" / "index.html"
REMOTE_PATH = "backoffice_frontend/index.html"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ssh(code):
    command = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(IDENTITY), f"{ACCOUNT}@{HOST}",
        "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -",
    ]
    result = subprocess.run(command, input=code, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1]) if lines else {}


def fetch(path):
    with urllib.request.urlopen("https://guiacomararaquara.com.br" + path, timeout=25) as response:
        return response.status, response.read()


def main():
    backup_name = "backoffice-index-before-" + datetime.now(timezone.utc).strftime("%H%M%S") + ".html"
    desired_text = LOCAL_INDEX.read_text(encoding="utf-8")
    assert "social-media-posts-v1.js" not in desired_text, "Local backoffice HTML still includes the legacy patch."
    bundle = __import__("re").search(r'src="(/assets/index-[^"]+\.js)"', desired_text)
    assert bundle, "Could not identify the current SPA bundle in the local backoffice HTML."
    code = f"APP_ROOT={REMOTE_ROOT!r}\nBACKUP_NAME={backup_name!r}\n" + r'''
import hashlib, json, os, tempfile
from pathlib import Path
root=Path(APP_ROOT).resolve(strict=True)
target=(root/'index.html').resolve()
assert root in target.parents
before=target.read_bytes()
tag=b'      <script defer src="/assets/social-media-posts-v1.js"></script>\n'
assert before.count(tag)==1, 'Production does not have exactly one known legacy patch; refusing unexpected edit.'
updated=before.replace(tag,b'',1)
assert b'social-media-posts-v1.js' not in updated
backup_root=Path.home()/'deploy-backups'/'social-media-hub-blank-2026-12-09'
backup_root.mkdir(mode=0o700,parents=True,exist_ok=True)
backup=backup_root/BACKUP_NAME
assert not backup.exists(), 'A prior backup exists; refusing to overwrite it.'
backup.write_bytes(before)
os.chmod(backup,0o600)
fd,name=tempfile.mkstemp(prefix='.social-media-index-',dir=root)
temp=Path(name)
try:
    with os.fdopen(fd,'wb') as stream: stream.write(updated)
    temp.chmod(target.stat().st_mode & 0o777)
    os.replace(temp,target)
finally:
    temp.unlink(missing_ok=True)
print(json.dumps({'path':str(target),'backup':str(backup),'before_sha256':hashlib.sha256(before).hexdigest(),'after_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'legacy_script_removed':True}))
'''
    record = ssh(code)
    try:
        status, page = fetch("/backoffice/gestao/social-media")
        assert status == 200
        assert b"social-media-posts-v1.js" not in page
        assert bundle.group(1).encode() in page, "Production HTML does not reference the verified SPA bundle."
        asset_status, _ = fetch(bundle.group(1))
        assert asset_status == 200
        map_status = None
        try:
            fetch("/mapa/")
            raise AssertionError("The production map unexpectedly returned a successful response.")
        except urllib.error.HTTPError as error:
            map_status = error.code
        assert map_status == 404, "The local-only advertiser map must remain unavailable in production."
        record["verification"] = {"backoffice_route": status, "legacy_script_absent": True, "spa_bundle": asset_status, "map_route": map_status}
    except Exception:
        rollback = f"BACKUP={record['backup']!r}\nTARGET={REMOTE_ROOT!r}\n" + r'''
import os, tempfile
from pathlib import Path
root=Path(TARGET).resolve(strict=True)
target=root/'index.html'
backup=Path(BACKUP).resolve(strict=True)
assert Path.home().resolve() in backup.parents
fd,name=tempfile.mkstemp(prefix='.social-media-rollback-',dir=root)
temp=Path(name)
try:
    with os.fdopen(fd,'wb') as stream: stream.write(backup.read_bytes())
    temp.chmod(target.stat().st_mode & 0o777)
    os.replace(temp,target)
finally: temp.unlink(missing_ok=True)
'''
        ssh(rollback)
        raise
    output = ROOT / "output" / "social-media-hub-fix-2026-12-09.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
