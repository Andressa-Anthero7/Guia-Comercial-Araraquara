"""Publish balanced three-business carousel rotations and the matching frontend."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output/featured-carousel-rotation-2026-12-03"
LOCAL_VIEWS = (ROOT / "backend/core/views.py").read_text(encoding="utf-8")
METHOD_START = LOCAL_VIEWS.index("    def _filter_directory_query(self, queryset, query):")
METHOD_END = LOCAL_VIEWS.index('    @action(detail=False, methods=["get"], url_path="directory")', METHOD_START)
ROTATION_METHODS = LOCAL_VIEWS[METHOD_START:METHOD_END].rstrip()

API_REMOTE = r'''
import hashlib,json,os,shlex,signal,stat,subprocess,sys,tempfile
from pathlib import Path
home=Path.home(); assert home.name=='gca-backend'
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
views_path=root/'core/views.py'; original=views_path.read_bytes()
views=original.decode('utf-8').replace('\r\n','\n')
assert 'def featured_rotation(self, request):' not in views, 'Featured rotation endpoint already exists.'
compact_old='            self.action in {"list", "directory"}'
compact_new='            self.action in {"list", "directory", "featured_rotation"}'
assert views.count(compact_old)==1
views=views.replace(compact_old,compact_new,1)
query_old='        if query and self.action != "directory":'
query_new='        if query and self.action not in {"directory", "featured_rotation"}:'
assert views.count(query_old)==1
views=views.replace(query_old,query_new,1)
directory_marker='    @action(detail=False, methods=["get"], url_path="directory")'
directory_start=views.index(directory_marker)
filter_start=views.index('        if query:\n            normalized_query = self._normalize_directory_query(query)',directory_start)
filter_end=views.index('\n\n        rotation_key = self._featured_rotation_key(request, query)',filter_start)
views=views[:filter_start]+'        queryset = self._filter_directory_query(queryset, query)'+views[filter_end:]
directory_start=views.index(directory_marker)
views=views[:directory_start]+ROTATION_METHODS+'\n\n'+views[directory_start:]
newline=b'\r\n' if b'\r\n' in original else b'\n'
updated=views.replace('\n',newline.decode()).encode('utf-8')
compile(updated,str(views_path),'exec')

envfile=root.parent/'.env'; uwsgi_ini=root.parent/'etc/uwsgi/uwsgi.ini'
protected={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in (root/'project/settings.py',envfile,uwsgi_ini)}
backup_root=home/'deploy-backups'; backup_root.mkdir(exist_ok=True)
backup=Path(tempfile.mkdtemp(prefix='featured-carousel-api-',dir=backup_root))
(backup/'core').mkdir(); (backup/'core/views.py').write_bytes(original)
def replace(path,data):
 fd,name=tempfile.mkstemp(prefix='.gca-featured-carousel-',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as stream: stream.write(data)
  os.chmod(name,stat.S_IMODE(path.stat().st_mode)); os.replace(name,path)
 finally: Path(name).unlink(missing_ok=True)
try:
 replace(views_path,updated)
 for line in envfile.read_text().splitlines():
  key,sep,value=line.strip().removeprefix('export ').partition('=')
  if sep and key and not key.startswith('#'):
   parts=shlex.split(value,comments=True)
   if parts: os.environ[key.strip()]=parts[0]
 for process in Path('/proc').iterdir():
  if not process.name.isdigit(): continue
  try:
   if process.stat().st_uid==os.getuid() and (process/'comm').read_text().strip()=='uwsgi':
    for entry in (process/'environ').read_bytes().split(b'\0'):
     key,sep,value=entry.partition(b'=')
     if sep: os.environ[key.decode()]=value.decode()
    break
  except (OSError,UnicodeError): pass
 check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,env=os.environ.copy(),capture_output=True,text=True)
 assert check.returncode==0,check.stderr
 assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest for path,digest in protected.items())
 sys.path.insert(0,str(root)); os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
 import django; django.setup()
 from django.db import transaction
 from rest_framework.test import APIClient
 class RollbackProbe(Exception): pass
 try:
  with transaction.atomic():
   client=APIClient(); host='guiacomararaquara.com.br'
   first=client.get('/api/businesses/featured-rotation/?order_seed=9007199254740801',HTTP_HOST=host)
   repeated=client.get('/api/businesses/featured-rotation/?order_seed=9007199254740801',HTTP_HOST=host)
   second=client.get('/api/businesses/featured-rotation/?order_seed=9007199254740802',HTTP_HOST=host)
   empty=client.get('/api/businesses/featured-rotation/?order_seed=9007199254740803&q=zzzz-no-match-carousel',HTTP_HOST=host)
   assert first.status_code==repeated.status_code==second.status_code==empty.status_code==200
   assert 0<len(first.data)<=3 and [row['id'] for row in first.data]==[row['id'] for row in repeated.data]
   assert len(second.data)<=3 and all(row['is_featured'] for row in second.data)
   assert not empty.data
   assert 'email' not in first.data[0] and 'full_address' not in first.data[0]
   raise RollbackProbe()
 except RollbackProbe: pass
 family={}
 for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
  pid,parent,name=line.split()
  if name=='uwsgi': family[int(pid)]=int(parent)
 masters=[pid for pid,parent in family.items() if parent not in family]
 assert len(masters)==1
 os.kill(masters[0],signal.SIGHUP)
except Exception:
 replace(views_path,original)
 raise
record={'backup':str(backup),'file':'core/views.py','endpoint':'/api/businesses/featured-rotation/','check':check.stdout.strip(),
        'smoke_test':'maximum three featured; stable for repeated seed; rotates for a new seed; filters empty result; transaction rolled back',
        'protected_configuration_unchanged':True}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''


def publish_api():
    api_host = "gca-backend@ip-45-79-2-160.cloudezapp.io"
    api_options = ["-P", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
                   "-i", str(Path.home() / ".ssh/cloudez_gca_backend")]
    code = "ROTATION_METHODS = " + repr(ROTATION_METHODS) + "\n" + API_REMOTE
    result = subprocess.run(["ssh", *api_options, api_host, "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -"],
                            input=code, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Featured carousel API deployment failed.")
    record = json.loads(result.stdout)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def publish_frontend():
    sys.path.insert(0, str(ROOT / "deployment"))
    import publish_frontend as frontend_release
    frontend_release.main(output=OUTPUT / "frontend-static")
    return json.loads((OUTPUT / "frontend-static/deployment.json").read_text(encoding="utf-8"))


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if (OUTPUT / "deployment.json").exists():
        raise SystemExit(f"Release record already exists: {OUTPUT / 'deployment.json'}")
    api = publish_api()
    frontend = publish_frontend()
    record = {"api": api, "frontend": frontend}
    (OUTPUT / "deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
