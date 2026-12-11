"""Restore the public frontend files changed by the backoffice-only release."""
import hashlib
import json
import re
import subprocess
import urllib.error
import urllib.request
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOST = "ip-45-79-2-160.cloudezapp.io"
IDENTITY = Path.home() / ".ssh" / "codex_cloudez_app33"
RECORD_PATH = ROOT / "docs" / "records" / "2.3.20-social-media-hub" / "deployment.json"
PACKAGE = ROOT / "output" / "backoffice-v2" / "gca-backoffice-2.3.20-r1.zip"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ssh(code):
    command = [
        "ssh", "-4", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(IDENTITY), "app33@" + HOST, "python3 -",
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
    record = json.loads(RECORD_PATH.read_text(encoding="utf-8"))
    installation = next(item for item in record["installations"] if item["account"] == "app33")
    with zipfile.ZipFile(PACKAGE) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    expected = {name.removeprefix("public/"): value for name, value in manifest["files"].items() if name.startswith("public/")}
    command = (
        f"APP_ROOT={installation['root']!r}\nBACKUP={installation['backup']!r}\n"
        f"EXPECTED={expected!r}\nRELEASE={record['release']!r}\n"
    ) + r'''
import hashlib, json, os, shutil, tempfile
from pathlib import Path
home=Path.home(); assert home.name=='app33'
root=Path(APP_ROOT).resolve(strict=True)
backup=Path(BACKUP).resolve(strict=True)
assert root==Path('/srv/app33.2d4f02a0.configr.cloud/www').resolve()
assert root.parent.resolve() in backup.parents
manifest=json.loads((backup/'backup-manifest.json').read_text())
assert Path(manifest['root']).resolve()==root
entries={item['path']:item for item in manifest['files']}
assert set(entries)==set(EXPECTED), 'Backup inventory differs from the frontend package.'
restored=[]; kept_new=[]; removed_new=[]
for relative,item in entries.items():
    target=(root/relative).resolve(); assert root in target.parents
    assert target.is_file(), 'Expected release file missing: '+relative
    assert hashlib.sha256(target.read_bytes()).hexdigest()==EXPECTED[relative], 'File changed after release; refusing to overwrite: '+relative
    saved=backup/relative
    if item['existed']:
        assert saved.is_file(), 'Backup copy missing: '+relative
        fd,name=tempfile.mkstemp(prefix='.scope-restore-',dir=target.parent)
        temp=Path(name)
        try:
            with os.fdopen(fd,'wb') as stream: stream.write(saved.read_bytes())
            shutil.copystat(saved,temp)
            os.replace(temp,target)
        finally: temp.unlink(missing_ok=True)
        restored.append(relative)
    elif relative.startswith('assets/'):
        # New asset URLs are content-hashed or absent from the old HTML. Keep them
        # so the newly published backoffice can fetch its bundles from the CDN root.
        kept_new.append(relative)
    else:
        target.unlink()
        removed_new.append(relative)
print(json.dumps({'release':RELEASE,'root':str(root),'backup':str(backup),'restored_files':len(restored),'kept_new_asset_files':kept_new,'removed_new_non_asset_files':removed_new}))
'''
    result = ssh(command)
    try:
        status, page = fetch("/backoffice/gestao/social-media")
        assert status == 200 and b"social-media-posts-v1.js" not in page
        main_match = re.search(rb'src="(/assets/index-[^"]+\.js)"', page)
        assert main_match
        assert fetch(main_match.group(1).decode())[0] == 200
        management_match = re.search(rb"assets/Management-[A-Za-z0-9_-]+\.js", fetch(main_match.group(1).decode())[1])
        assert management_match and fetch("/" + management_match.group().decode())[0] == 200
        home_status, _ = fetch("/")
        assert home_status == 200
        try:
            fetch("/mapa/")
            raise AssertionError("The production map unexpectedly became available.")
        except urllib.error.HTTPError as error:
            assert error.code == 404
        result["verification"] = {"hub_route": 200, "main_bundle": 200, "management_bundle": 200, "public_home": home_status, "local_only_map": 404}
    except Exception:
        raise RuntimeError("Public root files were restored, but post-restore verification failed; inspect backup " + result["backup"])
    output = RECORD_PATH.parent / "public-root-scope-correction.json"
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
