"""Publish the current Vite build through existing SSH identities, index last."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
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
backup = Path(tempfile.mkdtemp(prefix='frontend-' + DIGEST[:12] + '-', dir=home))
previous, entries, changed = {}, [], []
with zipfile.ZipFile(archive) as package:
    for name in package.namelist():
        target = (root / name).resolve()
        assert root.resolve() in target.parents
        content = package.read(name)
        if target.exists() and target.read_bytes() == content:
            continue
        previous[name] = target.exists()
        if target.exists():
            saved = backup / name
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_bytes(target.read_bytes())
        entries.append((name, target, content))
    (backup / 'previous.json').write_text(json.dumps(previous, indent=2))

    def replace(target, content):
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(prefix='.gca-static-', dir=target.parent)
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(content)
            temporary.chmod(0o644)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)

    try:
        for name, target, content in sorted(entries, key=lambda item: item[0] == 'index.html'):
            replace(target, content)
            changed.append((name, target))
        for name in package.namelist():
            assert (root / name).read_bytes() == package.read(name), name
    except Exception:
        for name, target in reversed(changed):
            if previous[name]:
                replace(target, (backup / name).read_bytes())
            else:
                target.unlink()
        raise
    record = dict(account=home.name, root=str(root), backup=str(backup),
                  sha256=DIGEST, verified_files=len(package.namelist()),
                  changed_files=len(changed), installed_at=time.time())
    (backup / 'installation.json').write_text(json.dumps(record, indent=2))
    print(json.dumps(record))
'''


def main(output=None):
    dist = ROOT / 'frontend/dist'
    assert (dist / 'index.html').is_file()
    output = Path(output) if output else ROOT / 'output/logo'
    output.mkdir(parents=True, exist_ok=True)
    archive = output / 'frontend-logo.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as package:
        for source in sorted(dist.rglob('*')):
            if source.is_file():
                package.write(source, source.relative_to(dist).as_posix())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    remote_name = 'frontend-' + digest[:12] + '.zip'
    records = []
    for account, identity in [('gca-backend', 'cloudez_gca_backend'), ('app33', 'codex_cloudez_app33')]:
        destination = account + '@ip-45-79-2-160.cloudezapp.io'
        options = ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home()/'.ssh'/identity)]
        subprocess.run(['scp', '-P', '22122', *options, str(archive), destination + ':' + remote_name], check=True)
        code = 'ARCHIVE = ' + repr(remote_name) + '\nDIGEST = ' + repr(digest) + '\n' + REMOTE
        result = subprocess.run(['ssh', '-p', '22122', *options, destination, 'python3 -'], input=code,
                                text=True, capture_output=True, check=True)
        record = json.loads(result.stdout)
        records.append(record)
        (output / 'deployment.json').write_text(json.dumps(records, indent=2))
        print(json.dumps(record), flush=True)


if __name__ == '__main__':
    main()
