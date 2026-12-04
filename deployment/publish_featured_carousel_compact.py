"""Publish a compact featured-advertiser header and desktop carousel guidance."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile


ROOT = Path(__file__).resolve().parents[1]
ASSETS = {
    "assets/featured-carousel-desktop-v1.css": ROOT / "frontend/public/assets/featured-carousel-desktop-v1.css",
    "assets/featured-carousel-desktop-v1.js": ROOT / "frontend/public/assets/featured-carousel-desktop-v1.js",
}
STYLE_TAG = '<link rel="stylesheet" href="/assets/featured-carousel-desktop-v1.css?v=20261203-compact12" />'
SCRIPT_TAG = '<script defer src="/assets/featured-carousel-desktop-v1.js?v=20261203-compact12"></script>'

REMOTE = r'''
import hashlib, json, os, re, shutil, tempfile, time, zipfile
from pathlib import Path

home = Path.home()
assert home.name in ('app33', 'gca-backend')
root = Path('/srv/app33.2d4f02a0.configr.cloud/www')
if home.name == 'gca-backend':
    root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www/backoffice_frontend')
root = root.resolve()
index = root / 'index.html'
archive = home / ARCHIVE
assert hashlib.sha256(archive.read_bytes()).hexdigest() == DIGEST
with zipfile.ZipFile(archive) as package:
    contents = {name: package.read(name) for name in ASSET_NAMES}
assert all(hashlib.sha256(contents[name]).hexdigest() == ASSET_HASHES[name] for name in ASSET_NAMES)
old_html = index.read_text(encoding='utf-8')
assert '<title>' in old_html.lower() and '/assets/index-' in old_html
new_html = old_html
new_html = re.sub(r'<link rel="stylesheet" href="/assets/featured-carousel-desktop-v1\.css\?v=[^"]+"\s*/>', STYLE_TAG, new_html)
new_html = re.sub(r'<script defer src="/assets/featured-carousel-desktop-v1\.js\?v=[^"]+"></script>', SCRIPT_TAG, new_html)
for tag in (STYLE_TAG, SCRIPT_TAG):
    if tag not in new_html:
        assert '</head>' in new_html
        new_html = new_html.replace('</head>', '    ' + tag + '\n  </head>', 1)
assert STYLE_TAG in new_html and SCRIPT_TAG in new_html

backup_root = Path(tempfile.mkdtemp(prefix='featured-carousel-', dir=home))
previous = {'index.html': True}
shutil.copy2(index, backup_root / 'index.html')
for name in ASSET_NAMES:
    target = root / name
    previous[name] = target.exists()
    if target.exists():
        saved = backup_root / name
        saved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, saved)
(backup_root / 'previous.json').write_text(json.dumps(previous, indent=2))

def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix='.gca-featured-', dir=path.parent)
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
    for name in ASSET_NAMES:
        target = root / name
        if not target.exists() or target.read_bytes() != contents[name]:
            replace(target, contents[name])
            changed.append(name)
    encoded = new_html.encode('utf-8')
    if index.read_bytes() != encoded:
        replace(index, encoded)
        changed.append('index.html')
    assert all(hashlib.sha256((root / name).read_bytes()).hexdigest() == ASSET_HASHES[name] for name in ASSET_NAMES)
    installed_html = index.read_text(encoding='utf-8')
    assert STYLE_TAG in installed_html and SCRIPT_TAG in installed_html
except Exception:
    for name in reversed(changed):
        target = root / name
        if previous.get(name, False):
            shutil.copy2(backup_root / name, target)
        else:
            target.unlink(missing_ok=True)
    raise

record = {'account': home.name, 'root': str(root), 'backup': str(backup_root),
          'changed_files': changed, 'asset_sha256': ASSET_HASHES, 'installed_at': time.time()}
(backup_root / 'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''


def main():
    if not all(source.is_file() for source in ASSETS.values()):
        raise FileNotFoundError("Featured-carousel release asset is missing")
    output = ROOT / "output/featured-carousel-desktop-2026-12-03"
    output.mkdir(parents=True, exist_ok=True)
    archive = output / "featured-carousel-desktop.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
        for name, source in ASSETS.items():
            package.write(source, name)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    asset_hashes = {name: hashlib.sha256(source.read_bytes()).hexdigest() for name, source in ASSETS.items()}
    archive_name = f"featured-carousel-{digest[:12]}.zip"
    names = list(ASSETS)
    remote = ("ASSET_NAMES = " + repr(names) + "\nASSET_HASHES = " + repr(asset_hashes) +
              "\nARCHIVE = " + repr(archive_name) + "\nDIGEST = " + repr(digest) +
              "\nSTYLE_TAG = " + repr(STYLE_TAG) + "\nSCRIPT_TAG = " + repr(SCRIPT_TAG) + "\n" + REMOTE)
    records = []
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
