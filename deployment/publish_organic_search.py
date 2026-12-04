"""Publish only SEO HTML and discovery files, preserving the active application."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PREPARE = (ROOT / 'deployment/prepare_organic_search.py').read_text(encoding='utf-8').split("if __name__ == '__main__':")[0]
REMOTE = r'''
import hashlib, json, os, tempfile
root = Path('/srv/app33.2d4f02a0.configr.cloud/www')
assert Path.home().name == 'app33' and root.is_dir()
index = (root / 'index.html').read_text(encoding='utf-8')
updated = prepare_index(index)
assert re.findall(r'<script[^>]*src="[^"]+"[^>]*>', index) == re.findall(r'<script[^>]*src="[^"]+"[^>]*>', updated)
assert re.findall(r'<link[^>]*href="[^"]+"[^>]*>', index) == re.findall(r'<link[^>]*href="[^"]+"[^>]*>', updated)
files = {'robots.txt': ROBOTS.encode(), 'sitemap.xml': SITEMAP.encode(), 'index.html': updated.encode()}
backup = Path(tempfile.mkdtemp(prefix='organic-search-', dir=Path.home()))
previous = {name: (root/name).exists() for name in files}
for name, exists in previous.items():
    if exists: (backup/name).write_bytes((root/name).read_bytes())
(backup/'previous.json').write_text(json.dumps(previous))
def replace(path, data):
    fd, name = tempfile.mkstemp(prefix='.gca-seo-', dir=path.parent)
    with os.fdopen(fd, 'wb') as stream: stream.write(data)
    os.chmod(name, 0o644)
    os.replace(name, path)
changed = []
try:
    for name, data in files.items():
        replace(root/name, data)
        changed.append(name)
    for name, data in files.items(): assert (root/name).read_bytes() == data
except Exception:
    for name in reversed(changed):
        if previous[name]: replace(root/name, (backup/name).read_bytes())
        else: (root/name).unlink()
    raise
record = {'root': str(root), 'backup': str(backup), 'files': {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}, 'application_bundles_preserved': True}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''

if __name__ == '__main__':
    result = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home()/'.ssh/codex_cloudez_app33'), 'app33@ip-45-79-2-160.cloudezapp.io', 'python3 -'], input=PREPARE+'\n'+REMOTE, text=True, encoding='utf-8', capture_output=True, check=True)
    record = json.loads(result.stdout)
    output = ROOT/'docs/records/2026-10-13-organic-search'
    output.mkdir(parents=True, exist_ok=True)
    record_name = 'deployment-loading-fix.json' if (output/'deployment.json').exists() else 'deployment.json'
    (output/record_name).write_text(json.dumps(record, indent=2), encoding='utf-8')
    print(json.dumps(record))
