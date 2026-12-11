"""Capture application files from both hosting accounts, excluding private data."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from datetime import datetime, timezone

HOST = "ip-45-79-2-160.cloudezapp.io"
ACCOUNTS = {
    "api": ("gca-backend", "cloudez_gca_backend", "/srv/gca-backend.2d4f02a0.configr.cloud/www"),
    "public": ("app33", "codex_cloudez_app33", "/srv/app33.2d4f02a0.configr.cloud/www"),
}
REMOTE = r"""
import io, re, sys, tarfile
from pathlib import Path
from urllib.parse import urlsplit, unquote
root = Path(ROOT).resolve()
web = root/'backoffice_frontend' if TARGET == 'api' else root
keep = set()
if TARGET == 'api':
    for directory in ('core', 'project'):
        for p in (root/directory).rglob('*'):
            rel = p.relative_to(root).as_posix()
            if p.is_file() and not p.is_symlink() and '__pycache__' not in rel and (p.suffix == '.py' or '/templates/' in rel):
                if p.name not in ('settings.py', 'test_settings.py'):
                    keep.add(p)
    for name in ('manage.py', 'requirements.txt', 'run_billing.py', 'run_email.py'):
        if (root/name).is_file(): keep.add(root/name)
queue = [web/n for n in ('index.html', '404.html', 'robots.txt', 'sw.js') if (web/n).is_file()]
seen = set()
while queue:
    p = queue.pop().resolve()
    if p in seen: continue
    seen.add(p)
    assert web.resolve() in p.parents and not p.is_symlink()
    keep.add(p)
    if p.suffix not in ('.html', '.js', '.css'): continue
    content = p.read_text(errors='ignore')
    refs = re.findall(r'''["']([^"'\s<>]+\.(?:js|css|svg|png|jpg|jpeg|webp|gif|woff2?)(?:\?[^"']*)?)["']''', content)
    refs += re.findall(r'''url\(["']?([^\s)"']+)''', content)
    for ref in refs:
        parsed = urlsplit(ref)
        if parsed.scheme or parsed.netloc: continue
        path = unquote(parsed.path)
        asset = (web/path.lstrip('/') if path.startswith(('/', 'assets/')) else p.parent/path).resolve()
        if web.resolve() in asset.parents and asset.is_file() and asset not in seen:
            queue.append(asset)
with tarfile.open(fileobj=sys.stdout.buffer, mode='w|gz') as archive:
    for p in sorted(keep):
        archive.add(p, arcname=TARGET+'/'+p.relative_to(root).as_posix(), recursive=False)
"""


def capture(destination):
    destination = Path(destination).resolve()
    if destination.exists():
        raise ValueError("Use a new snapshot destination")
    destination.mkdir(parents=True)
    files = {}
    for target, (account, key, root) in ACCOUNTS.items():
        code = f"ROOT={root!r}\nTARGET={target!r}\n" + REMOTE
        result = subprocess.run(['ssh', '-p', '22122', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-i', str(Path.home()/'.ssh'/key), f'{account}@{HOST}', 'python3 -'], input=code.encode(), capture_output=True, check=True)
        with tarfile.open(fileobj=io.BytesIO(result.stdout), mode='r:gz') as archive:
            for member in archive.getmembers():
                path = (destination/member.name).resolve()
                if not member.isfile() or destination not in path.parents:
                    raise ValueError('Invalid snapshot member')
                data = archive.extractfile(member).read()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                files[member.name] = hashlib.sha256(data).hexdigest()
    record = {'captured_at': datetime.now(timezone.utc).isoformat(), 'files': files}
    (destination/'host-manifest.json').write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps({'files': len(files), 'destination': str(destination)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('destination')
    capture(parser.parse_args().destination)
