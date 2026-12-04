"""Publish only the compact advertiser-card enhancement assets."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {
    "assets/business-card-clean-20261204-v3.css": ROOT / "frontend/public/assets/business-card-clean-20261204-v3.css",
    "assets/business-card-clean-20261204-v2.js": ROOT / "frontend/public/assets/business-card-clean-20261204-v2.js",
    "assets/page-loading-v2.js": ROOT / "frontend/public/assets/page-loading-v2.js",
    "assets/business-card-image-priority-v1.css": ROOT / "frontend/public/assets/business-card-image-priority-v1.css",
    "assets/featured-card-metallic-v1.css": ROOT / "frontend/public/assets/featured-card-metallic-v1.css",
    "assets/featured-gold-texture-v2.svg": ROOT / "frontend/public/assets/featured-gold-texture-v2.svg",
}
REMOTE = r'''
import hashlib, json, os, tempfile, time, zipfile
from pathlib import Path

home = Path.home()
assert home.name in ('app33', 'gca-backend')
root = Path('/srv/' + home.name + '.2d4f02a0.configr.cloud/www')
if home.name == 'gca-backend':
    root = root / 'backoffice_frontend'
assert root.is_dir()
archive = home / ARCHIVE
assert hashlib.sha256(archive.read_bytes()).hexdigest() == DIGEST
index = root / 'index.html'
old_html = index.read_text(encoding='utf-8')
assert '<title>' in old_html.lower() and '/assets/index-' in old_html
old_css_tag = '<link rel="stylesheet" href="/assets/business-card-clean-20261204-v3.css" />'
old_js_tag = '<script defer src="/assets/business-card-clean-20261204-v2.js"></script>'
css_tag = '<link rel="stylesheet" href="/assets/business-card-clean-20261204-v3.css?v=2026-12-03-gold" />'
js_tag = '<script defer src="/assets/business-card-clean-20261204-v2.js"></script>'
old_loader_tag = '<script defer src="/assets/page-loading.js"></script>'
loader_tag = '<script defer src="/assets/page-loading-v2.js"></script>'
layout_tag = '<link rel="stylesheet" href="/assets/business-card-image-priority-v1.css" />'
old_gold_tag = '<link rel="stylesheet" href="/assets/featured-card-metallic-v1.css" />'
old_gold_tag_v2 = '<link rel="stylesheet" href="/assets/featured-card-metallic-v1.css?v=2026-12-03-2" />'
gold_tag = '<link rel="stylesheet" href="/assets/featured-card-metallic-v1.css?v=2026-12-03-3" />'
new_html = old_html
if old_css_tag in new_html:
    new_html = new_html.replace(old_css_tag, css_tag)
if old_js_tag in new_html:
    new_html = new_html.replace(old_js_tag, js_tag)
if old_loader_tag in new_html:
    new_html = new_html.replace(old_loader_tag, loader_tag)
if layout_tag not in new_html:
    assert '</head>' in new_html
    new_html = new_html.replace('</head>', '    ' + layout_tag + '\n  </head>', 1)
if old_gold_tag in new_html:
    new_html = new_html.replace(old_gold_tag, gold_tag, 1)
if old_gold_tag_v2 in new_html:
    new_html = new_html.replace(old_gold_tag_v2, gold_tag, 1)
if gold_tag not in new_html:
    assert '</head>' in new_html
    new_html = new_html.replace('</head>', '    ' + gold_tag + '\n  </head>', 1)
if css_tag not in new_html:
    assert '</head>' in new_html
    new_html = new_html.replace('</head>', '    ' + css_tag + '\n    ' + js_tag + '\n  </head>', 1)
elif js_tag not in new_html:
    new_html = new_html.replace('</head>', '    ' + js_tag + '\n  </head>', 1)
assert css_tag in new_html and js_tag in new_html and loader_tag in new_html and layout_tag in new_html and gold_tag in new_html
backup = Path(tempfile.mkdtemp(prefix='business-card-' + DIGEST[:12] + '-', dir=home))
targets = {name: (root / name).resolve() for name in ('index.html', *ASSET_NAMES)}
assert all(root.resolve() in path.parents for path in targets.values())
previous, changed = {}, []
for name, target in targets.items():
    previous[name] = target.exists()
    if target.exists():
        saved = backup / name
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(target.read_bytes())
(backup / 'previous.json').write_text(json.dumps(previous, indent=2))

def replace(target, content):
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix='.gca-card-', dir=target.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
        temporary.chmod(0o644)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)

def install():
    with zipfile.ZipFile(archive) as package:
        for name in ASSET_NAMES:
            content = package.read(name)
            target = targets[name]
            if not target.exists() or target.read_bytes() != content:
                replace(target, content)
                changed.append(name)
    encoded = new_html.encode('utf-8')
    if index.read_bytes() != encoded:
        replace(index, encoded)
        changed.append('index.html')
    for name in ASSET_NAMES:
        assert hashlib.sha256(targets[name].read_bytes()).hexdigest() == PACKAGE_HASHES[name]
    installed_html = index.read_text(encoding='utf-8')
    assert css_tag in installed_html and js_tag in installed_html and gold_tag in installed_html

try:
    install()
except Exception:
    for name in reversed(changed):
        target = targets[name]
        if previous[name]:
            replace(target, (backup / name).read_bytes())
        else:
            target.unlink(missing_ok=True)
    raise
record = dict(account=home.name, root=str(root), backup=str(backup), package_sha256=DIGEST,
              installed_assets=ASSET_NAMES, changed_files=changed, installed_at=time.time())
(backup / 'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''


def main():
    output = ROOT / 'output/featured-card-satin-2026-12-03'
    output.mkdir(parents=True, exist_ok=True)
    archive = output / 'business-card-clean.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, source in ASSETS.items():
            package.write(source, name)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    hashes = {name: hashlib.sha256(source.read_bytes()).hexdigest() for name, source in ASSETS.items()}
    names = list(ASSETS)
    remote = REMOTE.replace("ASSET_NAMES", repr(names)).replace("PACKAGE_HASHES", repr(hashes))
    remote_name = 'business-card-' + digest[:12] + '.zip'
    records = []
    for account, identity in [('gca-backend', 'cloudez_gca_backend'), ('app33', 'codex_cloudez_app33')]:
        destination = account + '@ip-45-79-2-160.cloudezapp.io'
        options = ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home() / '.ssh' / identity)]
        subprocess.run(['scp', '-P', '22122', *options, str(archive), destination + ':' + remote_name], check=True)
        code = 'ARCHIVE = ' + repr(remote_name) + '\nDIGEST = ' + repr(digest) + '\n' + remote
        result = subprocess.run(['ssh', '-p', '22122', *options, destination, 'python3 -'], input=code,
                                text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError(f"Remote publish failed for {account}: {result.stderr.strip() or result.stdout.strip()}")
        record = json.loads(result.stdout)
        records.append(record)
        (output / 'deployment.json').write_text(json.dumps(records, indent=2))
        print(json.dumps(record), flush=True)


if __name__ == '__main__':
    main()
