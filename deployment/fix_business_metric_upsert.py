"""Correctly qualify the aggregate counter in the public metrics upsert."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
new_metrics = (ROOT / "backend/core/metrics.py").read_bytes()
remote = r'''
import hashlib, json, os, shlex, signal, subprocess, sys, tempfile
from pathlib import Path
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www'); assert Path.home().name=='gca-backend'
os.chdir(root); sys.path.insert(0,str(root))
for line in (root.parent/'.env').read_text().splitlines():
    key,sep,value=line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts=shlex.split(value,comments=True)
        if parts: os.environ[key.strip()]=parts[0]
path=root/'core/metrics.py'; original=path.read_bytes(); source=original.decode()
old='INSERT INTO {table} (business_id, day, event, count) VALUES {values} '
new='INSERT INTO {table} AS current_metric (business_id, day, event, count) VALUES {values} '
old_set='SET count = count + EXCLUDED.count'
new_set='SET count = current_metric.count + EXCLUDED.count'
assert source.count(old)==1 and source.count(old_set)==1, 'Production upsert changed; stopped safely.'
source=source.replace(old,new,1).replace(old_set,new_set,1); updated=source.encode(); compile(updated,str(path),'exec')
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py',root.parent/'.env',root.parent/'etc/uwsgi/uwsgi.ini']}
backup=Path(tempfile.mkdtemp(prefix='metric-upsert-',dir=Path.home())); (backup/'metrics.py').write_bytes(original)
def replace(data):
    fd,name=tempfile.mkstemp(prefix='.gca-api-',dir=path.parent)
    with os.fdopen(fd,'wb') as stream: stream.write(data)
    os.chmod(name,0o644); os.replace(name,path)
try:
    replace(NEW_METRICS)
    check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode==0,check.stderr
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items())
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1
    os.kill(masters[0],signal.SIGHUP)
except Exception:
    replace(original); raise
record={'backup':str(backup),'file':'core/metrics.py','check':check.stdout.strip(),'protected_configuration_unchanged':True}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''
code = "NEW_METRICS=" + repr(new_metrics) + "\n" + remote
command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(Path.home()/".ssh/cloudez_gca_backend"),
           "gca-backend@ip-45-79-2-160.cloudezapp.io", "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -"]
result = subprocess.run(command, input=code, text=True, encoding="utf-8", capture_output=True)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f"Remote publish failed ({result.returncode}).")
record = json.loads(result.stdout)
output = ROOT/"output/business-card-impressions-2026-11-26"
output.mkdir(parents=True, exist_ok=True)
(output/"upsert-fix-deployment.json").write_text(json.dumps(record,indent=2),encoding="utf-8")
print(json.dumps(record))
