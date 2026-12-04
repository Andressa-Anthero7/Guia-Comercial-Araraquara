"""Publish the balanced featured batch with narrow backups and schema rollback."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output/featured-balance-2026-12-03"
ASSET = ROOT / "frontend/public/assets/featured-balanced-rotation-v1.js"
ASSET_NAME = "assets/featured-balanced-rotation-v1.js"
MODELS = (ROOT / "backend/core/models.py").read_text(encoding="utf-8")
VIEWS = (ROOT / "backend/core/views.py").read_text(encoding="utf-8")
MIGRATION = (ROOT / "backend/core/migrations/0028_featured_directory_rotation.py").read_text(encoding="utf-8")
MODEL_BLOCK = MODELS[MODELS.index("class FeaturedDirectoryRotation(models.Model):"):MODELS.index("class BusinessDailyMetricVisitor(models.Model):")].rstrip()
METHOD_START = VIEWS.index("    @staticmethod\n    def _featured_rotation_key")
METHOD_END = VIEWS.index("    @staticmethod\n    def _directory_order", METHOD_START)
ROTATION_METHODS = VIEWS[METHOD_START:METHOD_END].rstrip()

STATIC_REMOTE = r'''
import hashlib,json,os,stat,tempfile,time,zipfile
from pathlib import Path
home=Path.home(); assert home.name in ('app33','gca-backend')
root=Path('/srv/'+home.name+'.2d4f02a0.configr.cloud/www')
if home.name=='gca-backend': root=root/'backoffice_frontend'
index=root/'index.html'; asset=root/ASSET_NAME
archive=home/ARCHIVE; assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE_SHA
html=index.read_text(encoding='utf-8'); assert '</head>' in html and '/assets/index-' in html
tag='<script src="/assets/featured-balanced-rotation-v1.js"></script>'
updated=html if tag in html else html.replace('</head>','    '+tag+'\n  </head>',1)
backup_root=home/'deploy-backups'; backup_root.mkdir(exist_ok=True)
backup=Path(tempfile.mkdtemp(prefix='featured-balance-static-',dir=backup_root))
(backup/'index.html').write_bytes(index.read_bytes()); existed=asset.exists()
if existed: (backup/'featured-balanced-rotation-v1.js').write_bytes(asset.read_bytes())
(backup/'state.json').write_text(json.dumps({'asset_existed':existed}))
def replace(path,data):
 fd,name=tempfile.mkstemp(prefix='.gca-featured-',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as stream: stream.write(data)
  os.chmod(name,stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644); os.replace(name,path)
 finally: Path(name).unlink(missing_ok=True)
try:
 with zipfile.ZipFile(archive) as package: data=package.read(ASSET_NAME)
 assert hashlib.sha256(data).hexdigest()==ASSET_SHA
 replace(asset,data); replace(index,updated.encode())
 assert tag in index.read_text(encoding='utf-8') and hashlib.sha256(asset.read_bytes()).hexdigest()==ASSET_SHA
except Exception:
 replace(index,(backup/'index.html').read_bytes())
 if existed: replace(asset,(backup/'featured-balanced-rotation-v1.js').read_bytes())
 else: asset.unlink(missing_ok=True)
 raise
record={'account':home.name,'root':str(root),'backup':str(backup),'asset_sha256':ASSET_SHA,'installed_at':time.time()}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''

API_REMOTE = r'''
import hashlib,json,os,shlex,signal,stat,subprocess,sys,tempfile,importlib.util
from pathlib import Path
home=Path.home(); assert home.name=='gca-backend'
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
models_path=root/'core/models.py'; views_path=root/'core/views.py'; migration_path=root/'core/migrations/0028_featured_directory_rotation.py'
original_models=models_path.read_bytes(); original_views=views_path.read_bytes()
assert hashlib.sha256(original_models).hexdigest()==BASE_MODELS_SHA, 'Production models changed; stopped safely.'
assert hashlib.sha256(original_views).hexdigest()==BASE_VIEWS_SHA, 'Production views changed; stopped safely.'
assert not migration_path.exists(), 'Migration already exists; stopped safely.'
models=original_models.decode().replace('\r\n','\n'); views=original_views.decode().replace('\r\n','\n')
assert models.count('class BusinessDailyMetricVisitor(models.Model):')==1
models=models.replace('class BusinessDailyMetricVisitor(models.Model):',MODEL_BLOCK+'\n\n\nclass BusinessDailyMetricVisitor(models.Model):',1)
assert views.count('from django.db import transaction\n')==1
views=views.replace('from django.db import transaction\n','from django.db import transaction\nfrom django.core.cache import cache\n',1)
assert views.count('    BusinessDailyMetric,\n')==1
views=views.replace('    BusinessDailyMetric,\n','    BusinessDailyMetric,\n    BusinessFeaturedExposure,\n    FeaturedDirectoryRotation,\n',1)
old='        featured_ids = self._randomized_directory_ids(queryset.filter(is_featured=True), order_seed)'
new='        rotation_key = self._featured_rotation_key(request, query)\n        featured_ids = self._balanced_featured_ids(queryset.filter(is_featured=True), rotation_key, order_seed)'
assert views.count(old)==1; views=views.replace(old,new,1)
anchor='    @staticmethod\n    def _directory_order(ids):'; assert views.count(anchor)==1
views=views.replace(anchor,ROTATION_METHODS+'\n\n'+anchor,1)
nl='\r\n' if b'\r\n' in original_models else '\n'; updated_models=models.replace('\n',nl).encode()
nl='\r\n' if b'\r\n' in original_views else '\n'; updated_views=views.replace('\n',nl).encode()
compile(updated_models,str(models_path),'exec'); compile(updated_views,str(views_path),'exec'); compile(MIGRATION,str(migration_path),'exec')
envfile=root.parent/'.env'; ini=root.parent/'etc/uwsgi/uwsgi.ini'
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'project/settings.py',envfile,ini)}
backup=Path(tempfile.mkdtemp(prefix='featured-balance-api-',dir=home/'deploy-backups'))
(backup/'core/migrations').mkdir(parents=True); (backup/'core/models.py').write_bytes(original_models); (backup/'core/views.py').write_bytes(original_views)
for line in envfile.read_text().splitlines():
 key,sep,value=line.strip().removeprefix('export ').partition('=')
 if sep and key and not key.startswith('#'):
  parts=shlex.split(value,comments=True)
  if parts: os.environ[key.strip()]=parts[0]
for line in ini.read_text().splitlines():
 key,sep,value=line.strip().partition('=')
 if sep and key.strip()=='env':
  name,_,content=value.strip().partition('=')
  if name: os.environ[name]=content.strip()
os.chdir(root); sys.path.insert(0,str(root)); os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
import django; django.setup()
from django.conf import settings
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
assert 'postgresql' in settings.DATABASES['default']['ENGINE']
assert ('core','0027_business_audience_survey') in MigrationRecorder(connection).applied_migrations()
spec=importlib.util.spec_from_file_location('gca_pg_backup',home/'operations/backup_postgresql.py')
backup_module=importlib.util.module_from_spec(spec); spec.loader.exec_module(backup_module)
database_backup=backup_module.backup(root,backup/'database')['backup']
def replace(path,data):
 fd,name=tempfile.mkstemp(prefix='.gca-featured-',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as stream: stream.write(data)
  os.chmod(name,stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644); os.replace(name,path)
 finally: Path(name).unlink(missing_ok=True)
migrated=False
try:
 replace(models_path,updated_models); replace(views_path,updated_views); replace(migration_path,MIGRATION.encode())
 migration=subprocess.run([sys.executable,'manage.py','migrate','core','0028','--noinput'],cwd=root,env=os.environ.copy(),capture_output=True,text=True)
 assert migration.returncode==0,migration.stderr; migrated=True
 check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,env=os.environ.copy(),capture_output=True,text=True)
 assert check.returncode==0,check.stderr
 smoke_code="\n".join([
  'import django','django.setup()','from django.db import transaction','from rest_framework.test import APIClient',
  'class RollbackProbe(Exception): pass','try:','    with transaction.atomic():',
  '        client=APIClient(); url="/api/businesses/directory/?page=1&page_size=6&order_seed=9007199254740881"',
  '        first=client.get(url,HTTP_HOST="guiacomararaquara.com.br")',
  '        page_two=client.get(url.replace("page=1","page=2"),HTTP_HOST="guiacomararaquara.com.br")',
  '        repeated=client.get(url,HTTP_HOST="guiacomararaquara.com.br")',
  '        assert first.status_code==page_two.status_code==repeated.status_code==200',
  '        ids=[item["id"] for item in first.data["featured"]]',
  '        assert len(ids)<=3 and ids==[item["id"] for item in page_two.data["featured"]]',
  '        assert ids==[item["id"] for item in repeated.data["featured"]]',
  '        raise RollbackProbe()','except RollbackProbe: pass',
 ])
 smoke=subprocess.run([sys.executable,'-c',smoke_code],cwd=root,env=os.environ.copy(),capture_output=True,text=True)
 assert smoke.returncode==0,smoke.stderr
 assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest for path,digest in protected.items())
 family={}
 for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
  pid,parent,name=line.split()
  if name=='uwsgi': family[int(pid)]=int(parent)
 masters=[pid for pid,parent in family.items() if parent not in family]; assert len(masters)==1
 os.kill(masters[0],signal.SIGHUP)
except Exception:
 if migrated:
  rollback=subprocess.run([sys.executable,'manage.py','migrate','core','0027','--noinput'],cwd=root,env=os.environ.copy(),capture_output=True,text=True)
  assert rollback.returncode==0,rollback.stderr
 replace(views_path,original_views); replace(models_path,original_models); migration_path.unlink(missing_ok=True)
 raise
record={'backup':str(backup),'database_backup':database_backup,'files':['core/models.py','core/views.py','core/migrations/0028_featured_directory_rotation.py'],
        'migration':migration.stdout.strip(),'check':check.stdout.strip(),'selection_test':'three maximum; stable across pagination; writes rolled back',
        'protected_configuration_unchanged':True}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''


def publish():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    archive=OUTPUT/'featured-balanced-rotation.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as package: package.write(ASSET,ASSET_NAME)
    archive_sha=hashlib.sha256(archive.read_bytes()).hexdigest(); asset_sha=hashlib.sha256(ASSET.read_bytes()).hexdigest()
    archive_name='featured-balance-'+archive_sha[:12]+'.zip'
    static_records=[]
    for account, identity in [('app33','codex_cloudez_app33'),('gca-backend','cloudez_gca_backend')]:
        static_host=account+'@ip-45-79-2-160.cloudezapp.io'
        static_opts=['-P','22122','-o','BatchMode=yes','-o','ConnectTimeout=15','-i',str(Path.home()/'.ssh'/identity)]
        subprocess.run(['scp',*static_opts,str(archive),static_host+':'+archive_name],check=True)
        static_code='ASSET_NAME='+repr(ASSET_NAME)+'\nARCHIVE='+repr(archive_name)+'\nARCHIVE_SHA='+repr(archive_sha)+'\nASSET_SHA='+repr(asset_sha)+'\n'+STATIC_REMOTE
        result=subprocess.run(['ssh',*static_opts,static_host,'python3 -'],input=static_code,text=True,encoding='utf-8',capture_output=True)
        if result.returncode: raise RuntimeError(result.stderr.strip() or account+' static rotation installation failed.')
        static_records.append(json.loads(result.stdout))
    (OUTPUT/'static-deployment.json').write_text(json.dumps(static_records,indent=2))
    if '--static-only' in __import__('sys').argv[1:]:
        existing=OUTPUT/'deployment.json'
        record=json.loads(existing.read_text()) if existing.exists() else {}
        record['static']=static_records
        existing.write_text(json.dumps(record,indent=2))
        print(json.dumps({'static':static_records},indent=2))
        return

    api_host='gca-backend@ip-45-79-2-160.cloudezapp.io'
    api_opts=['-P','22122','-o','BatchMode=yes','-o','ConnectTimeout=15','-i',str(Path.home()/'.ssh/cloudez_gca_backend')]
    api_code=('BASE_MODELS_SHA='+repr('6dfff62b5ad181bfb2a99ca297a0f352c1b1a8674b195c31d7c7ff994b3d6569')+'\n'
              +'BASE_VIEWS_SHA='+repr('265f29623a8d24b60fd29f62b452a02fa3ba45081c59a27394b7d4b4fc12d7cc')+'\n'
              +'MODEL_BLOCK='+repr(MODEL_BLOCK)+'\nROTATION_METHODS='+repr(ROTATION_METHODS)+'\nMIGRATION='+repr(MIGRATION)+'\n'+API_REMOTE)
    python='/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python'
    result=subprocess.run(['ssh',*api_opts,api_host,python+' -'],input=api_code,text=True,encoding='utf-8',capture_output=True)
    if result.returncode: raise RuntimeError(result.stderr.strip() or 'Balanced featured API installation failed.')
    api_record=json.loads(result.stdout); (OUTPUT/'api-deployment.json').write_text(json.dumps(api_record,indent=2))
    record={'static':static_records,'api':api_record}; (OUTPUT/'deployment.json').write_text(json.dumps(record,indent=2))
    print(json.dumps(record,indent=2))


if __name__ == '__main__':
    publish()
