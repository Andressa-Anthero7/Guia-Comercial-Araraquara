"""Install the verified 2.3.1 r2 frontend on app33; preserve API and data."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path('/srv/app33.2d4f02a0.configr.cloud')
ARCHIVE = Path('/home/app33/gca-backoffice-2.3.1-r2.zip')
EXPECTED = 'c0b374eddfc0862a0583a4a5a6e21097245234942cd3b3d9a92afbc59448ce63'


def main():
    assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == EXPECTED
    backup = Path(tempfile.mkdtemp(prefix='app33-production-', dir='/home/app33'))
    shutil.copytree(ROOT / 'www', backup / 'www')
    shutil.copytree(ROOT / 'etc/nginx', backup / 'nginx', ignore=shutil.ignore_patterns('dynamic_ssl.conf', 'rate-limit.conf'))
    print('Backup:', backup, flush=True)
    changed = []
    with zipfile.ZipFile(ARCHIVE) as package:
        manifest = json.loads(package.read('manifest.json'))['files']
        public = {n: h for n, h in manifest.items() if n.startswith('public/')}
        for name, digest in public.items():
            assert hashlib.sha256(package.read(name)).hexdigest() == digest
            relative = Path(name).relative_to('public')
            assert '..' not in relative.parts and not relative.is_absolute()
        # Publish the entry point only after every referenced asset is available.
        for name in sorted(public, key=lambda n: n == 'public/index.html'):
            dest = ROOT / 'www' / Path(name).relative_to('public')
            if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == public[name]:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            staged = dest.with_name(dest.name + '.app33-new')
            staged.write_bytes(package.read(name))
            staged.chmod(0o644)
            staged.replace(dest)
            changed.append(name)
        for name, digest in public.items():
            assert hashlib.sha256((ROOT / 'www' / Path(name).relative_to('public')).read_bytes()).hexdigest() == digest
    target = ROOT / 'etc/nginx/conf.d/gca-force-https.conf'
    original = target.read_text()
    expected = '# Keep the business hostname when upgrading HTTP to HTTPS.\nif ($scheme = http) {\n    return 301 https://$host$request_uri;\n}\n'
    replacement = '''# Preserve HTTPS except for certificate and provider validation.
set $gca_redirect_scheme $scheme;
if ($uri ~* "^/(\\.well-known/acme-challenge/|\\.cez-verify/)") {
    set $gca_redirect_scheme "validation";
}
if ($gca_redirect_scheme = http) {
    return 301 https://$host$request_uri;
}
'''
    assert original.strip() in (expected.strip(), replacement.strip())
    if original.strip() != replacement.strip():
        target.write_text(replacement)
        try:
            subprocess.run(['sudo', '-n', '/usr/local/bin/cez', '--reload-service', 'nginx'], check=True)
        except Exception:
            target.write_text(original)
            subprocess.run(['sudo', '-n', '/usr/local/bin/cez', '--reload-service', 'nginx'], check=False)
            raise
    print(json.dumps({'verified_files': len(public), 'changed_files': changed, 'backup': str(backup)}))


if __name__ == '__main__':
    main()
