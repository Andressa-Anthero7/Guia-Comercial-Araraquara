"""Publish reviewed transactional copy/templates without changing delivery flags."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile
from publish_frontend import REMOTE, ROOT

FILES = ['core/account_recovery.py', 'core/email_service.py', 'core/email_events.py',
         'core/email_reminders.py', 'core/templates/core/emails/transactional.html',
         'core/templates/core/emails/transactional.txt',
         'core/templates/core/emails/brand-logo.png']


def main():
    output = ROOT / 'output/email-copy'
    output.mkdir(parents=True, exist_ok=True)
    archive = output / 'email-copy.zip'
    baseline = {}
    previous = {}
    if (output / 'deployment.json').exists():
        record = json.loads((output / 'deployment.json').read_text())
        assert hashlib.sha256(archive.read_bytes()).hexdigest() == record['sha256']
        with zipfile.ZipFile(archive) as package:
            previous = {name: package.read(name) for name in package.namelist()}
        (output / ('email-copy-' + record['sha256'][:12] + '.zip')).write_bytes(archive.read_bytes())
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as package:
        for name in FILES:
            source = ROOT / 'backend' / name
            package.write(source, name)
            if previous:
                old = previous.get(name)
            else:
                result = subprocess.run(['git', 'show', 'HEAD:backend/' + name], cwd=ROOT, capture_output=True)
                old = result.stdout if result.returncode == 0 else None
            baseline[name] = hashlib.sha256(old.replace(b'\r\n', b'\n')).hexdigest() if old is not None else None
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    remote_name = 'email-copy-' + digest[:12] + '.zip'
    destination = 'gca-backend@ip-45-79-2-160.cloudezapp.io'
    options = ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home()/'.ssh/cloudez_gca_backend')]
    subprocess.run(['scp', *options, str(archive), destination + ':' + remote_name], check=True)
    code = REMOTE.replace("if home.name == 'gca-backend':\n    root = root / 'backoffice_frontend'", "assert home.name == 'gca-backend'")
    preflight = r'''
for name, expected in BASELINE.items():
    if expected is None:
        assert not (root / name).exists(), 'Unexpected remote file: ' + name
        continue
    current = (root / name).read_bytes().replace(b'\r\n', b'\n')
    assert hashlib.sha256(current).hexdigest() == expected, 'Remote file diverged: ' + name
import subprocess, signal
family = {}
for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
    pid, parent, name = line.split()
    if name == 'uwsgi': family[int(pid)] = int(parent)
masters = [pid for pid, parent in family.items() if parent not in family]
assert len(masters) == 1, 'Cannot uniquely identify API master'
'''
    code = code.replace('archive = home / ARCHIVE', preflight + '\narchive = home / ARCHIVE')
    code = code.replace('content = package.read(name)', "content = package.read(name)\n        if name.endswith('.py'): compile(content, name, 'exec')")
    code += '\nos.kill(masters[0], signal.SIGHUP)\n'
    header = 'ARCHIVE = ' + repr(remote_name) + '\nDIGEST = ' + repr(digest) + '\nBASELINE = ' + repr(baseline) + '\n'
    result = subprocess.run(['ssh', *options, destination,
        '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -'],
        input=header + code, text=True, encoding='utf-8', capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    record = json.loads(result.stdout)
    (output / 'deployment.json').write_text(json.dumps(record, indent=2))
    print(json.dumps(record))


if __name__ == '__main__':
    main()
