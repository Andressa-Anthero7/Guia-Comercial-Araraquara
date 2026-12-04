"""Publish the business-profile address-map marker to the public frontends."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
ASSET = "assets/business-location-map-v2.js"
SOURCE = ROOT / "frontend/public" / ASSET
OLD_SCRIPT_TAG = '<script defer src="/assets/business-location-map-v1.js?v=20261203-city"></script>'
SCRIPT_TAG = '<script defer src="/assets/business-location-map-v2.js?v=20261203-icon"></script>'

REMOTE = r'''
import hashlib, json, os, shutil, tempfile, time, zipfile
from pathlib import Path

home = Path.home()
assert home.name in ('app33', 'gca-backend')
root = Path('/srv/app33.2d4f02a0.configr.cloud/www')
if home.name == 'gca-backend':
    root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www/backoffice_frontend')
root = root.resolve()
index = root / 'index.html'
asset = root / ASSET
archive = home / ARCHIVE
assert hashlib.sha256(archive.read_bytes()).hexdigest() == DIGEST
with zipfile.ZipFile(archive) as package:
    content = package.read(ASSET)
assert hashlib.sha256(content).hexdigest() == ASSET_DIGEST
old_html = index.read_text(encoding='utf-8')
assert '<title>' in old_html.lower() and '/assets/index-' in old_html
assert old_html.count('/assets/index-') >= 1
tag = SCRIPT_TAG
if OLD_SCRIPT_TAG in old_html:
    new_html = old_html.replace(OLD_SCRIPT_TAG, tag, 1)
else:
    new_html = old_html if tag in old_html else old_html.replace('</head>', '    ' + tag + '\n  </head>', 1)
assert tag in new_html and '</head>' not in new_html[:new_html.index(tag)]

backup_root = Path(tempfile.mkdtemp(prefix='business-location-map-', dir=home))
previous = {'index.html': True, ASSET: asset.exists()}
shutil.copy2(index, backup_root / 'index.html')
if asset.exists():
    saved_asset = backup_root / ASSET
    saved_asset.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(asset, saved_asset)
(backup_root / 'previous.json').write_text(json.dumps(previous, indent=2))

def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix='.gca-map-', dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        temporary.chmod(0o644)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)

changed = []
try:
    if not asset.exists() or asset.read_bytes() != content:
        replace(asset, content)
        changed.append(ASSET)
    encoded = new_html.encode('utf-8')
    if index.read_bytes() != encoded:
        replace(index, encoded)
        changed.append('index.html')
    assert hashlib.sha256(asset.read_bytes()).hexdigest() == ASSET_DIGEST
    assert SCRIPT_TAG in index.read_text(encoding='utf-8')
except Exception:
    for name in reversed(changed):
        target = root / name
        if previous.get(name, False):
            source = backup_root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        else:
            target.unlink(missing_ok=True)
    raise

record = {'account': home.name, 'root': str(root), 'backup': str(backup_root),
          'changed_files': changed, 'asset_sha256': ASSET_DIGEST, 'installed_at': time.time()}
(backup_root / 'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''


def main():
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    output = ROOT / "output/business-location-map-icon-2026-12-03"
    output.mkdir(parents=True, exist_ok=True)
    archive = output / "business-location-map.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
        package.write(SOURCE, ASSET)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    asset_digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    archive_name = f"business-location-map-{digest[:12]}.zip"
    records = []
    remote = ("ASSET = " + repr(ASSET) + "\nARCHIVE = " + repr(archive_name) +
              "\nDIGEST = " + repr(digest) + "\nASSET_DIGEST = " + repr(asset_digest) +
              "\nOLD_SCRIPT_TAG = " + repr(OLD_SCRIPT_TAG) + "\nSCRIPT_TAG = " + repr(SCRIPT_TAG) + "\n" + REMOTE)
    for account, identity_name in (("gca-backend", "cloudez_gca_backend"),
                                   ("app33", "codex_cloudez_app33")):
        identity = Path.home() / ".ssh" / identity_name
        target = f"{account}@ip-45-79-2-160.cloudezapp.io"
        options = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(identity)]
        subprocess.run(["scp", "-P", "22122", *options, str(archive), f"{target}:{archive_name}"], check=True)
        result = subprocess.run(["ssh", "-p", "22122", *options, target, "python3 -"],
                                input=remote, text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError(f"{account}: {result.stderr.strip() or result.stdout.strip()}")
        record = json.loads(result.stdout)
        record["archive_sha256"] = digest
        records.append(record)
        (output / "deployment.json").write_text(json.dumps(records, indent=2))
        print(json.dumps(record, indent=2), flush=True)


if __name__ == "__main__":
    main()
