"""Publish the missing consent-session write with backup, rollback, and smoke check."""
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
REMOTE = r'''
import hashlib,json,os,shlex,signal,stat,subprocess,sys,tempfile,time
from pathlib import Path
assert Path.home().name=='gca-backend'
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
path=root/'core/views.py'; original=path.read_bytes()
text=original.decode(); newline='\r\n' if b'\r\n' in original else '\n'
normalized=text.replace('\r\n','\n')
anchor='    consent = {"version": 3, "analytics": analytics, "marketing": marketing, "external": external}\n\n    request.session.save()'
assert normalized.count(anchor)==1,'Production consent endpoint changed; stopped without editing.'
updated=normalized.replace(anchor,'    consent = {"version": 3, "analytics": analytics, "marketing": marketing, "external": external}\n    request.session["gca_cookie_consent"] = consent\n    request.session.save()',1).replace('\n',newline).encode()
compile(updated,str(path),'exec')
envfile=root.parent/'.env'; ini=root.parent/'etc/uwsgi/uwsgi.ini'; settings=root/'project/settings.py'
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (envfile,ini,settings)}
backup_root=Path.home()/'deploy-backups'; backup_root.mkdir(exist_ok=True)
backup=Path(tempfile.mkdtemp(prefix='consent-session-',dir=backup_root)); (backup/'core').mkdir()
(backup/'core/views.py').write_bytes(original)
def replace(data):
    fd,name=tempfile.mkstemp(prefix='.gca-consent-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(data)
        os.chmod(name,stat.S_IMODE(path.stat().st_mode)); os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)
changed=False; restarted=False; key=None; SessionStore=None
try:
    replace(updated); changed=True
    check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode==0,check.stderr
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items())
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1,'Could not identify unique uWSGI master.'
    os.kill(masters[0],signal.SIGHUP); restarted=True; time.sleep(1)

    for line in envfile.read_text().splitlines():
        key,sep,value=line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            parts=shlex.split(value,comments=True)
            if parts: os.environ[key.strip()]=parts[0]
    os.chdir(root); sys.path.insert(0,str(root)); os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
    import django; django.setup()
    from django.conf import settings
    from importlib import import_module
    from rest_framework.test import APIClient
    client=APIClient()
    saved=client.post('/api/privacy/cookie-consent/',{'analytics':True,'marketing':False,'external':False},format='json',HTTP_HOST='studioz.guiacomararaquara.com.br',secure=True)
    assert saved.status_code==200 and saved.data['consent']['analytics'] is True,saved.data
    key=client.cookies[settings.SESSION_COOKIE_NAME].value
    readback=client.get('/api/privacy/cookie-consent/',HTTP_HOST='studioz.guiacomararaquara.com.br',secure=True)
    assert readback.status_code==200 and readback.data['consent']['analytics'] is True,readback.data
    SessionStore=import_module(settings.SESSION_ENGINE).SessionStore
    session_data=SessionStore(session_key=key).load()
    assert session_data.get('gca_cookie_consent',{}).get('analytics') is True,session_data
    SessionStore(session_key=key).delete()
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items())
except Exception:
    if key and SessionStore:
        try: SessionStore(session_key=key).delete()
        except Exception: pass
    if changed: replace(original)
    if restarted:
        for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
            pid,parent,name=line.split()
            if name=='uwsgi' and int(parent)==1:
                os.kill(int(pid),signal.SIGHUP); break
    raise
record={'backup':str(backup),'file':'core/views.py','change':'persist the submitted analytics/marketing/external consent in the server-side session','check':check.stdout.strip(),'api_session_roundtrip':'passed','temporary_session_removed':True,'protected_configuration_unchanged':True,'database_migrations':False}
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
        raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Consent session fix could not be published.")
    record = json.loads(result.stdout)
    output = ROOT / "output/analytics-click-tracking-2026-12-03"
    output.mkdir(parents=True, exist_ok=True)
    (output / "consent-session-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
