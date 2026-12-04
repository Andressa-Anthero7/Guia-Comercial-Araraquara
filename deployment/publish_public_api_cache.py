"""Add a short per-process cache to public read-only API list routes."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
classes = [
    "class CategoryViewSet(viewsets.ReadOnlyModelViewSet):",
    "class BusinessViewSet(",
    "class ReviewViewSet(",
    "class CouponViewSet(viewsets.ReadOnlyModelViewSet):",
    "class EventViewSet(viewsets.ReadOnlyModelViewSet):",
    "class UsefulNumberViewSet(viewsets.ReadOnlyModelViewSet):",
]
remote = r'''
import hashlib, json, os, shlex, signal, subprocess, sys, tempfile
from pathlib import Path
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
assert Path.home().name=='gca-backend'
os.chdir(root); sys.path.insert(0,str(root))
envfile=root.parent/'.env'
for line in envfile.read_text().splitlines():
    key,sep,value=line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts=shlex.split(value,comments=True)
        if parts: os.environ[key.strip()]=parts[0]
path=root/'core/views.py'
original=path.read_bytes(); source=original.decode()
for marker in CLASSES:
    assert source.count(marker)==1, 'Production view structure changed; stopped safely: '+marker
    before=source[:source.index(marker)]
    if '@method_decorator(cache_page(30), name="list")' in before.splitlines()[-2:]:
        continue
    source=source.replace(marker, '@method_decorator(cache_page(30), name="list")\n'+marker, 1)
for statement in ['from django.utils.decorators import method_decorator\n','from django.views.decorators.cache import cache_page\n']:
    if statement.strip() not in source:
        anchor='from django.db.models import F, Q, Sum, Prefetch\n'
        assert source.count(anchor)==1, 'Production import structure changed; stopped safely.'
        source=source.replace(anchor,anchor+statement,1)
updated=source.encode(); compile(updated,str(path),'exec')
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py',envfile,root.parent/'etc/uwsgi/uwsgi.ini']}
backup=Path(tempfile.mkdtemp(prefix='public-api-cache-',dir=Path.home())); (backup/'views.py').write_bytes(original)
def replace(data):
    fd,name=tempfile.mkstemp(prefix='.gca-api-',dir=path.parent)
    with os.fdopen(fd,'wb') as stream: stream.write(data)
    os.chmod(name,0o644); os.replace(name,path)
try:
    replace(updated)
    check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode==0,check.stderr
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items())
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1,'Could not identify unique uWSGI master.'
    os.kill(masters[0],signal.SIGHUP)
except Exception:
    replace(original); raise
from django.conf import settings
os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
import django; django.setup()
record={'backup':str(backup),'file':'core/views.py','cached_list_routes':len(CLASSES),'cache_seconds':30,'cache_backend':settings.CACHES['default']['BACKEND'],'check':check.stdout.strip(),'protected_configuration_unchanged':True,'migrations':False}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''.replace("CLASSES = CLASSES", "")
code = "CLASSES=" + repr(classes) + "\n" + remote
command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(Path.home()/".ssh/cloudez_gca_backend"),
           "gca-backend@ip-45-79-2-160.cloudezapp.io", "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -"]
result = subprocess.run(command, input=code, text=True, encoding="utf-8", capture_output=True)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f"Remote publish failed ({result.returncode}).")
record = json.loads(result.stdout)
output = ROOT/"output/directory-performance-2026-11-26"
output.mkdir(parents=True, exist_ok=True)
(output/"cache-api-deployment.json").write_text(json.dumps(record,indent=2),encoding="utf-8")
print(json.dumps(record))
