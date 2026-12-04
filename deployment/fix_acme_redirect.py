"""Allow Cloudez HTTP validation through the custom GCA redirect.

Inspect by default. Apply as root with --apply. Does not issue certificates,
modify managed server.conf, or change permissions to grant account access.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

TARGET = Path('/srv/guia_comercial_araraquara.2d4f02a0.configr.cloud/etc/nginx/conf.d/gca-force-https.conf')
EXPECTED = '''# Keep the business hostname when upgrading HTTP to HTTPS.
if ($scheme = http) {
    return 301 https://$host$request_uri;
}
'''
REPLACEMENT = '''# Preserve HTTPS redirects except for certificate and provider validation.
set $gca_redirect_scheme $scheme;
if ($uri ~* "^/(\\.well-known/acme-challenge/|\\.cez-verify/)") {
    set $gca_redirect_scheme "validation";
}
if ($gca_redirect_scheme = http) {
    return 301 https://$host$request_uri;
}
'''


def write_atomic(data, metadata):
    fd, name = tempfile.mkstemp(prefix='.gca-acme-', dir=TARGET.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'wb') as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        os.chown(temporary, metadata.st_uid, metadata.st_gid)
        os.chmod(temporary, metadata.st_mode & 0o7777)
        os.replace(temporary, TARGET)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if TARGET.is_symlink():
        raise RuntimeError('Unexpected symbolic link; inspect manually.')
    original = TARGET.read_bytes()
    if original.decode().strip() == REPLACEMENT.strip():
        print('Correction already present; no changes made.')
        return
    if original.decode().strip() != EXPECTED.strip():
        raise RuntimeError('File differs from reviewed configuration; no changes made.')
    print(REPLACEMENT)
    if not args.apply:
        print('Inspection only. Apply as root with --apply.')
        return
    if os.geteuid() != 0:
        raise RuntimeError('Root required; no changes made.')
    nginx = shutil.which('nginx')
    if not nginx:
        raise RuntimeError('nginx executable not found.')
    subprocess.run([nginx, '-t'], check=True)
    backup = Path(tempfile.mkdtemp(prefix='gca-acme-redirect-', dir='/root'))
    shutil.copy2(TARGET, backup / TARGET.name)
    metadata = TARGET.stat()
    if TARGET.read_bytes() != original:
        raise RuntimeError('Configuration changed during inspection; aborting.')
    print(f'Backup: {backup}', flush=True)
    write_atomic(REPLACEMENT.encode(), metadata)
    try:
        subprocess.run([nginx, '-t'], check=True)
        subprocess.run([nginx, '-s', 'reload'], check=True)
    except Exception:
        write_atomic(original, metadata)
        subprocess.run([nginx, '-t'], check=True)
        subprocess.run([nginx, '-s', 'reload'], check=True)
        raise
    print('Redirect corrected. Verify HTTP validation routes before retrying SSL issuance.')


if __name__ == '__main__':
    main()
