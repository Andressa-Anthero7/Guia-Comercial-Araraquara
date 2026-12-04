"""Publish staff-only, site-wide analytics in the backoffice."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REMOTE = r'''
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
paths={name:root/name for name in ['core/views.py','core/urls.py']}
original={name:path.read_bytes() for name,path in paths.items()}
views=original['core/views.py'].decode(); urls=original['core/urls.py'].decode()
old_start='@api_view(["GET"])\ndef backoffice_analytics(request):'
old_end='\n\n\n@api_view(["GET"])\ndef advertiser_portal(request):'
assert views.count(old_start)==1 and views.count(old_end)==1 and 'advertiser_metrics' in views
old_function=views[views.index(old_start):views.index(old_end)]
function="""@api_view(["GET"])
def backoffice_analytics(request):
    # Return site-wide daily business metrics to staff only.
    if not request.user.is_authenticated or not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    end_value = request.query_params.get("end")
    start_value = request.query_params.get("start")
    try:
        end = date.fromisoformat(end_value) if end_value else timezone.localdate()
        start = date.fromisoformat(start_value) if start_value else end - timedelta(days=29)
    except ValueError:
        return Response({"detail": "Informe as datas no formato AAAA-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
    if start > end or (end - start).days > 365:
        return Response({"detail": "O periodo deve ter ate 366 dias e a data inicial nao pode passar da final."}, status=status.HTTP_400_BAD_REQUEST)
    metrics = BusinessDailyMetric.objects.filter(day__range=(start, end))
    totals = list(metrics.values("business_id", "business__name", "event").annotate(count=Sum("count")).order_by("business__name", "event"))
    daily = list(metrics.values("day", "business_id", "business__name", "event").annotate(count=Sum("count")).order_by("day", "business__name", "event"))
    businesses = list(Business.objects.order_by("name").values("id", "name"))
    return Response({"start": start.isoformat(), "end": end.isoformat(), "totals": totals, "daily": daily, "businesses": businesses})
"""
views=views.replace(old_function,function,1)
date_import='from datetime import timedelta\n'
if views.count(date_import)==1:
    views=views.replace(date_import,'from datetime import date, timedelta\n',1)
else:
    assert views.count('from datetime import date, timedelta\n')==1
import_anchor='    finance_summary,\n'
assert urls.count(import_anchor)==1
urls=urls.replace(import_anchor,import_anchor+'    backoffice_analytics,\n',1)
route_anchor='    path("backoffice/finance-summary/", finance_summary, name="finance-summary"),\n'
assert urls.count(route_anchor)==1
urls=urls.replace(route_anchor,route_anchor+'    path("backoffice/analytics/", backoffice_analytics, name="backoffice-analytics"),\n',1)
updated={'core/views.py':views.encode(),'core/urls.py':urls.encode()}
for name,data in updated.items(): compile(data.decode(),str(paths[name]),'exec')
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py',envfile,root.parent/'etc/uwsgi/uwsgi.ini']}
backup=Path(tempfile.mkdtemp(prefix='backoffice-analytics-',dir=Path.home()))
for name,data in original.items():
    saved=backup/name; saved.parent.mkdir(parents=True,exist_ok=True); saved.write_bytes(data)
def replace(path,data):
    fd,name=tempfile.mkstemp(prefix='.gca-analytics-',dir=path.parent)
    with os.fdopen(fd,'wb') as stream: stream.write(data)
    os.chmod(name,0o644); os.replace(name,path)
changed=[]
try:
    for name,data in updated.items(): replace(paths[name],data); changed.append(name)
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
    for name in reversed(changed): replace(paths[name],original[name])
    raise
record={'backup':str(backup),'files':list(updated),'check':check.stdout.strip(),'protected_configuration_unchanged':True,'migrations':False,'access':'staff only'}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''
command = [
    "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
    "-i", str(Path.home()/".ssh/cloudez_gca_backend"),
    "gca-backend@ip-45-79-2-160.cloudezapp.io",
    "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -",
]
result = subprocess.run(command, input=REMOTE, text=True, encoding="utf-8", capture_output=True)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f"Backoffice analytics API publish failed ({result.returncode}).")
record = json.loads(result.stdout)
output = ROOT / "output/backoffice-analytics-2026-11-27"
output.mkdir(parents=True, exist_ok=True)
(output / "api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
print(json.dumps(record))
