"""Expose advertiser slugs in the staff Analytics selector response."""
import json
from pathlib import Path
import subprocess


REMOTE = r'''
import hashlib,json,os,shlex,signal,stat,subprocess,sys,tempfile,time
from pathlib import Path
assert Path.home().name=='gca-backend'
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
path=root/'core/views.py'; original=path.read_bytes(); source=original.decode('utf-8'); newline='\r\n' if b'\r\n' in original else '\n'
normalized=source.replace('\r\n','\n')
old='businesses = list(Business.objects.order_by("name").values("id", "name"))'
new='businesses = list(Business.objects.order_by("name").values("id", "name", "slug"))'
assert normalized.count(old)==1,'Production Analytics business list differs; stopped without editing.'
updated=normalized.replace(old,new,1).replace('\n',newline).encode('utf-8'); compile(updated,str(path),'exec')
envfile=root.parent/'.env'; ini=root.parent/'etc/uwsgi/uwsgi.ini'; settings=root/'project/settings.py'
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (envfile,ini,settings)}
backup_root=Path.home()/'deploy-backups'; backup_root.mkdir(exist_ok=True)
backup=Path(tempfile.mkdtemp(prefix='analytics-business-slugs-',dir=backup_root)); (backup/'core').mkdir(); (backup/'core/views.py').write_bytes(original)
def replace(data):
    fd,name=tempfile.mkstemp(prefix='.gca-analytics-slugs-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(data)
        os.chmod(name,stat.S_IMODE(path.stat().st_mode)); os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)
changed=False; restarted=False
try:
    replace(updated); changed=True
    check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode==0,check.stderr
    for line in envfile.read_text().splitlines():
        key,sep,value=line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            parts=shlex.split(value,comments=True)
            if parts: os.environ[key.strip()]=parts[0]
    os.chdir(root); sys.path.insert(0,str(root)); os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
    import django; django.setup()
    from django.contrib.auth import get_user_model
    from rest_framework.test import APIRequestFactory,force_authenticate
    from core.views import backoffice_analytics
    user=get_user_model().objects.filter(is_active=True,is_staff=True).order_by('pk').first()
    assert user is not None,'No active staff user available for read-only endpoint verification.'
    day=__import__('django.utils.timezone',fromlist=['localdate']).localdate()
    request=APIRequestFactory().get('/api/backoffice/analytics/',{'start':str(day),'end':str(day)})
    force_authenticate(request,user=user)
    response=backoffice_analytics(request)
    assert response.status_code==200,response.status_code
    businesses=response.data['businesses']
    assert businesses and all('slug' in business for business in businesses),'Analytics response does not include advertiser slugs.'
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items())
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1,'Could not identify unique uWSGI master.'
    os.kill(masters[0],signal.SIGHUP); restarted=True; time.sleep(1)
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
record={'backup':str(backup),'file':'core/views.py','analytics_businesses':len(businesses),'slugs_returned':True,'read_only_api_check':True,'check':check.stdout.strip(),'protected_configuration_unchanged':True,'database_migrations':False}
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
        raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Analytics slug publish failed.")
    record = json.loads(result.stdout)
    output = Path(__file__).resolve().parents[1] / "output/analytics-deep-links-2026-12-03"
    output.mkdir(parents=True, exist_ok=True)
    (output / "api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
