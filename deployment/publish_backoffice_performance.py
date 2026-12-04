"""Publish the reviewed business-list fix against the current production baseline."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'output/backoffice-performance'


def section(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


def main():
    files, baseline = {}, {}
    for name in ('serializers.py', 'views.py', 'benefits.py'):
        before_bytes = (OUTPUT/'before'/name).read_bytes()
        baseline['core/'+name] = hashlib.sha256(before_bytes).hexdigest()
        before = before_bytes.decode().replace('\r\n', '\n')
        local = (ROOT/'backend/core'/name).read_text(encoding='utf-8')
        if name == 'serializers.py':
            start, end = 'class BackofficeBusinessSerializer(', 'class ReviewSerializer('
            updated = before.replace(section(before, start, end), section(local, start, end), 1)
        elif name == 'views.py':
            start, end = 'class BackofficeBusinessViewSet(', 'class ReviewViewSet('
            updated = before.replace(section(before, start, end), section(local, start, end), 1)
            updated = updated.replace('from django.db.models import F, Q, Sum\n', 'from django.db.models import F, Q, Sum, Prefetch\n', 1)
        else:
            updated = local
        compile(updated, name, 'exec')
        (OUTPUT/name).write_text(updated, encoding='utf-8')
        files['core/'+name] = base64.b64encode(updated.encode()).decode()
    code = '''
import base64, hashlib, json, os, shlex, signal, subprocess, sys, tempfile
from pathlib import Path
root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
assert Path.home().name == 'gca-backend'
for name, digest in BASELINE.items():
    assert hashlib.sha256((root/name).read_bytes()).hexdigest() == digest, 'Production changed: '+name
protected = {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py', root.parent/'.env', root.parent/'etc/uwsgi/uwsgi.ini']}
for line in (root.parent/'.env').read_text().splitlines():
    key, sep, value = line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts = shlex.split(value, comments=True)
        if parts: os.environ[key.strip()] = parts[0]
family = {}
for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
    pid, parent, name = line.split()
    if name == 'uwsgi': family[int(pid)] = int(parent)
masters = [pid for pid, parent in family.items() if parent not in family]
assert len(masters) == 1
backup = Path(tempfile.mkdtemp(prefix='backoffice-performance-', dir=Path.home()))
def replace(path, data):
    fd, temporary = tempfile.mkstemp(prefix='.gca-api-', dir=path.parent)
    with os.fdopen(fd, 'wb') as stream: stream.write(data)
    os.chmod(temporary, 0o644)
    os.replace(temporary, path)
changed = []
try:
    for name, encoded in FILES.items():
        saved = backup/name
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes((root/name).read_bytes())
        data = base64.b64decode(encoded)
        compile(data, name, 'exec')
        replace(root/name, data)
        changed.append(name)
    check = subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode == 0, check.stderr
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest for p,digest in protected.items())
except Exception:
    for name in reversed(changed): replace(root/name,(backup/name).read_bytes())
    raise
os.kill(masters[0],signal.SIGHUP)
record = {'backup':str(backup),'files':list(FILES),'checks':check.stdout.strip(),'configuration_preserved':True,'migrations':False,'baseline':BASELINE}
(backup/'installation.json').write_text(json.dumps(record,indent=2))
print(json.dumps(record))
'''
    result = subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=15','-i',str(Path.home()/'.ssh/cloudez_gca_backend'),'gca-backend@ip-45-79-2-160.cloudezapp.io','/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -'],input='FILES = '+repr(files)+'\nBASELINE = '+repr(baseline)+'\n'+code,text=True,encoding='utf-8',capture_output=True,check=True)
    record = json.loads(result.stdout)
    output = ROOT/'docs/records/2026-10-13-backoffice-performance'
    output.mkdir(parents=True,exist_ok=True)
    (output/'deployment.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record))


if __name__ == '__main__':
    main()
