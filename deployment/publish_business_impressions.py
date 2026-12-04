"""Publish deduplicated, batched advertiser-card impressions with rollback."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
models = (ROOT / "backend/core/models.py").read_text(encoding="utf-8")
views = (ROOT / "backend/core/views.py").read_text(encoding="utf-8")
metrics = (ROOT / "backend/core/metrics.py").read_bytes()
migration = (ROOT / "backend/core/migrations/0024_businessdailymetricvisitor.py").read_bytes()
model_block = models[models.index("class BusinessDailyMetricVisitor(models.Model):"):models.index("\n\nclass BusinessImage(models.Model):")]
view_start = views.index('    @action(detail=True, methods=["post"], url_path="events"')
view_end = views.index('    @action(detail=True, methods=["get"], url_path=r"images/', view_start)
view_block = views[view_start:view_end]
baseline_metrics = subprocess.check_output(["git", "show", "HEAD:backend/core/metrics.py"], cwd=ROOT)

remote = r'''
import base64, hashlib, json, os, shlex, signal, subprocess, sys, tempfile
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
for line in (root.parent/'etc/uwsgi/uwsgi.ini').read_text().splitlines():
    name,sep,value=line.strip().partition('=')
    if sep and name.strip()=='env':
        key,sep,content=value.strip().partition('=')
        if sep: os.environ[key]=content.strip()
metrics_path=root/'core/metrics.py'; views_path=root/'core/views.py'; models_path=root/'core/models.py'
migration_path=root/'core/migrations/0024_businessdailymetricvisitor.py'
assert hashlib.sha256(metrics_path.read_bytes()).hexdigest()==BASELINE_METRICS_SHA, 'Production metrics code changed; stopped safely.'
original_metrics=metrics_path.read_bytes(); original_views=views_path.read_bytes(); original_models=models_path.read_bytes()
views_text=original_views.decode(); models_text=original_models.decode()
old_import='from .metrics import EVENTS, MetricThrottle, advertiser_metrics'
assert views_text.count(old_import)==1, 'Production metrics import changed; stopped safely.'
assert views_text.count(VIEW_START)==1, 'Production event handler changed; stopped safely.'
assert views_text.count(VIEW_END)==1, 'Production image route changed; stopped safely.'
assert 'class BusinessDailyMetricVisitor(models.Model):' not in models_text, 'Metrics visitor model already exists; stopped safely.'
model_anchor='class BusinessImage(models.Model):'
assert models_text.count(model_anchor)==1, 'Production model structure changed; stopped safely.'
updated_views=views_text.replace(old_import,NEW_IMPORT,1)
start=updated_views.index(VIEW_START); end=updated_views.index(VIEW_END,start)
updated_views=(updated_views[:start]+VIEW_BLOCK+updated_views[end:]).encode()
updated_models=models_text.replace(model_anchor,MODEL_BLOCK+'\n\n\n'+model_anchor,1).encode()
assert not migration_path.exists(), 'Migration 0024 already exists; stopped safely.'
compile(updated_views,str(views_path),'exec'); compile(updated_models,str(models_path),'exec'); compile(METRICS,str(metrics_path),'exec'); compile(MIGRATION,str(migration_path),'exec')
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py',envfile,root.parent/'etc/uwsgi/uwsgi.ini']}
backup=Path(tempfile.mkdtemp(prefix='business-impressions-',dir=Path.home()))
for name,path,data in [('core/views.py',views_path,original_views),('core/models.py',models_path,original_models),('core/metrics.py',metrics_path,original_metrics)]:
    saved=backup/name; saved.parent.mkdir(parents=True,exist_ok=True); saved.write_bytes(data)
def replace(path,data):
    fd,name=tempfile.mkstemp(prefix='.gca-api-',dir=path.parent)
    with os.fdopen(fd,'wb') as stream: stream.write(data)
    os.chmod(name,0o644); os.replace(name,path)
changed=[]; migrated=False
try:
    replace(models_path,updated_models); changed.append(models_path)
    replace(metrics_path,METRICS); changed.append(metrics_path)
    replace(views_path,updated_views); changed.append(views_path)
    replace(migration_path,MIGRATION); changed.append(migration_path)
    check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode==0,check.stderr
    migrate=subprocess.run([sys.executable,'manage.py','migrate','core','0024','--noinput'],cwd=root,capture_output=True,text=True)
    assert migrate.returncode==0,migrate.stderr
    migrated=True
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items())
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1,'Could not identify unique uWSGI master.'
    os.kill(masters[0],signal.SIGHUP)
except Exception:
    for path,data in [(views_path,original_views),(models_path,original_models),(metrics_path,original_metrics)]: replace(path,data)
    migration_path.unlink(missing_ok=True)
    if migrated:
        rollback=subprocess.run([sys.executable,'manage.py','migrate','core','0023','--noinput'],cwd=root,capture_output=True,text=True)
        assert rollback.returncode==0,rollback.stderr
    raise
record={'backup':str(backup),'files':['core/models.py','core/metrics.py','core/views.py','core/migrations/0024_businessdailymetricvisitor.py'],'migration':'0024_businessdailymetricvisitor','migration_result':migrate.stdout.strip(),'check':check.stdout.strip(),'protected_configuration_unchanged':True,'raw_ip_stored':False}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''
new_import = "from .metrics import EVENTS, MetricThrottle, advertiser_metrics, daily_visitor_hash, record_unique_business_views"
payload = (
    "BASELINE_METRICS_SHA=" + repr(hashlib.sha256(baseline_metrics).hexdigest()) + "\n"
    + "VIEW_START=" + repr('    @action(detail=True, methods=["post"], url_path="events", authentication_classes=[], throttle_classes=[MetricThrottle])') + "\n"
    + "VIEW_END=" + repr('    def gallery_image(self, request, slug=None, image_id=None):') + "\n"
    + "NEW_IMPORT=" + repr(new_import) + "\n"
    + "VIEW_BLOCK=" + repr(view_block) + "\n"
    + "MODEL_BLOCK=" + repr(model_block) + "\n"
    + "METRICS=" + repr(metrics) + "\n"
    + "MIGRATION=" + repr(migration) + "\n"
    + remote
)
command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(Path.home()/".ssh/cloudez_gca_backend"),
           "gca-backend@ip-45-79-2-160.cloudezapp.io", "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -"]
result = subprocess.run(command, input=payload, text=True, encoding="utf-8", capture_output=True)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f"Remote publish failed ({result.returncode}).")
record = json.loads(result.stdout)
record["database_backup"] = "/home/gca-backend/deploy-backups/postgresql-periodic/postgres-20261127T022315504742Z.dump"
output = ROOT/"output/business-card-impressions-2026-11-26"
output.mkdir(parents=True, exist_ok=True)
(output/"api-deployment.json").write_text(json.dumps(record,indent=2),encoding="utf-8")
print(json.dumps(record))
