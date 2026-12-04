"""Disable Django's exposed debug mode while preserving host configuration."""
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import hashlib,json,os,signal,subprocess,sys,tempfile,time
from pathlib import Path
assert Path.home().name=='gca-backend'
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
path=root/'project/settings.py'; original=path.read_bytes(); source=original.decode('utf-8'); newline='\r\n' if b'\r\n' in original else '\n'
normalized=source.replace('\r\n','\n')
old='DEBUG = True'
new='DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() in {"1", "true", "yes"}'
assert normalized.count(old)==1,'Production DEBUG assignment differs; stopped without editing.'
updated=normalized.replace(old,new,1).replace('\n',newline).encode('utf-8'); compile(updated,str(path),'exec')
envfile=root.parent/'.env'; ini=root.parent/'etc/uwsgi/uwsgi.ini'
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (envfile,ini)}
backup_root=Path.home()/'deploy-backups'; backup_root.mkdir(exist_ok=True)
backup=Path(tempfile.mkdtemp(prefix='disable-django-debug-',dir=backup_root)); (backup/'project').mkdir(); (backup/'project/settings.py').write_bytes(original)
def replace(data):
    fd,name=tempfile.mkstemp(prefix='.gca-debug-off-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(data)
        os.chmod(name,path.stat().st_mode & 0o777); os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)
def reload():
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1,'Could not identify unique uWSGI master.'
    os.kill(masters[0],signal.SIGHUP)
changed=False; restarted=False
try:
    replace(updated); changed=True
    for line in envfile.read_text().splitlines():
        key,sep,value=line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            import shlex
            values=shlex.split(value,comments=True)
            if values: os.environ[key.strip()]=values[0]
    os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
    os.chdir(root); sys.path.insert(0,str(root))
    check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode==0,check.stderr
    import django; django.setup()
    from django.conf import settings
    from django.test import Client
    assert settings.DEBUG is False,'Django still reports DEBUG=True.'
    client=Client()
    health=client.get('/api/health/',HTTP_HOST='guiacomararaquara.com.br',secure=True)
    assert health.status_code==200,health.status_code
    missing=client.get('/api/__gca_debug_probe_missing__/',HTTP_HOST='guiacomararaquara.com.br',secure=True)
    assert missing.status_code==404,missing.status_code
    body=missing.content.lower()
    assert b'using the urlconf' not in body and b'debug = true' not in body and b'traceback' not in body
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items())
    reload(); restarted=True; time.sleep(1)
except Exception:
    if changed: replace(original)
    if restarted: reload()
    raise
record={'backup':str(backup),'file':'project/settings.py','debug':False,'django_check':check.stdout.strip(),'health_status':health.status_code,'unknown_api_path_status':missing.status_code,'debug_page_suppressed':True,'environment_and_uwsgi_unchanged':True,'database_migrations':False}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''
SSH = [
    "ssh", "-P", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
    "-i", str(Path.home() / ".ssh/cloudez_gca_backend"),
    "gca-backend@ip-45-79-2-160.cloudezapp.io",
    "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -",
]


if __name__ == "__main__":
    result = subprocess.run(SSH, input=REMOTE, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Failed to disable production Django debug mode.")
    record = json.loads(result.stdout)
    output = Path(__file__).resolve().parents[1] / "output/application-audit-2026-12-03"
    output.mkdir(parents=True, exist_ok=True)
    (output / "debug-mode-fix.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
