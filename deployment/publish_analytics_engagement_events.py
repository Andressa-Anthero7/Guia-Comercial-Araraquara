"""Add business-page engagement events with a backup and rollback smoke check."""
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
REMOTE = r'''
import hashlib,json,os,shlex,signal,stat,subprocess,sys,tempfile,time
from pathlib import Path
assert Path.home().name=='gca-backend'
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
path=root/'core/metrics.py'; original=path.read_bytes(); text=original.decode(); newline='\r\n' if b'\r\n' in original else '\n'
normalized=text.replace('\r\n','\n')
old='EVENTS = {"view", "whatsapp", "phone", "email", "website", "instagram", "map"}'
new='EVENTS = {"view", "whatsapp", "phone", "email", "website", "instagram", "map", "about", "reviews"}'
assert normalized.count(old)==1,'Production event list differs; stopped without editing.'
updated=normalized.replace(old,new,1).replace('\n',newline).encode(); compile(updated,str(path),'exec')
envfile=root.parent/'.env'; ini=root.parent/'etc/uwsgi/uwsgi.ini'; settings=root/'project/settings.py'
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (envfile,ini,settings)}
backup_root=Path.home()/'deploy-backups'; backup_root.mkdir(exist_ok=True)
backup=Path(tempfile.mkdtemp(prefix='analytics-engagement-',dir=backup_root)); (backup/'core').mkdir(); (backup/'core/metrics.py').write_bytes(original)
def replace(data):
    fd,name=tempfile.mkstemp(prefix='.gca-engagement-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(data)
        os.chmod(name,stat.S_IMODE(path.stat().st_mode)); os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)
changed=False; restarted=False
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
    from django.contrib.sessions.backends.db import SessionStore
    from django.db import transaction
    from django.utils import timezone
    from rest_framework.test import APIClient
    from core.models import Business,BusinessDailyMetric
    from core.publication import public_businesses
    business=public_businesses().filter(slug='sol-centro-tecnico-automotivo').first() or public_businesses().first()
    assert business is not None,'No public business available for rollback verification.'
    day=timezone.localdate()
    def count(event):
        return BusinessDailyMetric.objects.filter(business=business,day=day,event=event).values_list('count',flat=True).first() or 0
    baseline={event:count(event) for event in ('about','reviews')}
    class RollbackProbe(Exception): pass
    try:
        with transaction.atomic():
            client=APIClient(); session=client.session
            session['gca_cookie_consent']={'version':3,'analytics':True,'marketing':False,'external':False}
            session.save(); client.cookies['sessionid']=session.session_key
            for event in ('about','reviews'):
                response=client.post(f'/api/businesses/{business.slug}/events/',{'event':event},format='json',HTTP_HOST='guiacomararaquara.com.br',secure=True)
                assert response.status_code==204,(event,response.status_code,getattr(response,'data',None))
                assert count(event)==baseline[event]+1,(event,baseline[event],count(event))
            raise RollbackProbe()
    except RollbackProbe: pass
    after={event:count(event) for event in ('about','reviews')}
    assert after==baseline,(baseline,after)
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items())
except Exception:
    if changed: replace(original)
    if restarted:
        family={}
        for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
            pid,parent,name=line.split()
            if name=='uwsgi': family[int(pid)]=int(parent)
        masters=[pid for pid,parent in family.items() if parent not in family]
        if len(masters)==1: os.kill(masters[0],signal.SIGHUP)
    raise
record={'backup':str(backup),'file':'core/metrics.py','events_added':['about','reviews'],'check':check.stdout.strip(),'production_api_incremented_each_event':True,'rollback_clean':True,'protected_configuration_unchanged':True,'database_migrations':False}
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
        raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Analytics engagement event publish failed.")
    record = json.loads(result.stdout)
    output = ROOT / "output/analytics-click-tracking-2026-12-03"
    output.mkdir(parents=True, exist_ok=True)
    (output / "analytics-engagement-api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
