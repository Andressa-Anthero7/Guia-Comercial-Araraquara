"""Add cookie preferences and require opt-in for first-party analytics."""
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
paths={name:root/name for name in ['core/metrics.py','core/views.py','core/urls.py']}
original={name:path.read_bytes() for name,path in paths.items()}
metrics=original['core/metrics.py'].decode()
views=original['core/views.py'].decode()
urls=original['core/urls.py'].decode()
start='def daily_visitor_hash(request, day=None):'
end='\n\ndef record_unique_business_views('
assert metrics.count(start)==1 and metrics.count(end)==1 and 'REMOTE_ADDR' in metrics[metrics.index(start):metrics.index(end)]
replacement="""def daily_visitor_hash(request, day=None):
    'Return a daily rotating HMAC for an opted-in anonymous session.'
    if not request.session.get("gca_cookie_consent", {}).get("analytics"):
        return None
    session_key = request.session.session_key
    if not session_key:
        return None
    day = day or timezone.localdate()
    daily_key = hmac.new(settings.SECRET_KEY.encode(), day.isoformat().encode(), hashlib.sha256).digest()
    return hmac.new(daily_key, session_key.encode(), hashlib.sha256).hexdigest()"""
metrics=metrics.replace(metrics[metrics.index(start):metrics.index(end)],replacement,1)
for marker in ['    def record_event(self, request, slug=None):\n','    def record_impressions(self, request):\n']:
    assert views.count(marker)==1
    guard=marker+'        if not request.session.get("gca_cookie_consent", {}).get("analytics"):\n            return Response(status=status.HTTP_204_NO_CONTENT)\n'
    views=views.replace(marker,guard,1)
import_line='from .metrics import EVENTS, MetricThrottle, advertiser_metrics, daily_visitor_hash, record_unique_business_views'
assert views.count(import_line)==1
consent="""

@api_view(["GET", "POST"])
def cookie_consent(request):
    'Store only the visitor cookie choices in the server-side session.'
    if request.method == "GET":
        return Response({"consent": request.session.get("gca_cookie_consent")})

    analytics = request.data.get("analytics")
    marketing = request.data.get("marketing")
    if not isinstance(analytics, bool) or not isinstance(marketing, bool):
        return Response({"detail": "Informe as preferencias de analytics e marketing."}, status=status.HTTP_400_BAD_REQUEST)
    consent = {"version": 1, "analytics": analytics, "marketing": marketing}
    request.session["gca_cookie_consent"] = consent
    request.session.save()
    return Response({"consent": consent})
"""
health="""@api_view(["GET"])
def health_check(request):
    return Response({"status": "ok", "service": "Guia Comercial Araraquara API"})
"""
assert views.count(health)==1 and 'def cookie_consent(request)' not in views
views=views.replace(health,health+consent,1)
assert urls.count('    csrf_cookie,\n')==1
urls=urls.replace('    csrf_cookie,\n','    csrf_cookie,\n    cookie_consent,\n',1)
route='    path("auth/csrf/", csrf_cookie, name="csrf-cookie"),\n'
assert urls.count(route)==1
urls=urls.replace(route,route+'    path("privacy/cookie-consent/", cookie_consent, name="cookie-consent"),\n',1)
updated={'core/metrics.py':metrics.encode(),'core/views.py':views.encode(),'core/urls.py':urls.encode()}
for name,data in updated.items(): compile(data.decode(),str(paths[name]),'exec')
protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py',envfile,root.parent/'etc/uwsgi/uwsgi.ini']}
backup=Path(tempfile.mkdtemp(prefix='cookie-analytics-',dir=Path.home()))
for name,data in original.items():
    saved=backup/name; saved.parent.mkdir(parents=True,exist_ok=True); saved.write_bytes(data)
def replace(path,data):
    fd,name=tempfile.mkstemp(prefix='.gca-cookie-',dir=path.parent)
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
record={'backup':str(backup),'files':list(updated),'check':check.stdout.strip(),'protected_configuration_unchanged':True,'raw_ip_used_for_analytics':False,'migrations':False}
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
    raise RuntimeError(result.stderr.strip() or f"Cookie analytics API publish failed ({result.returncode}).")
record = json.loads(result.stdout)
output = ROOT / "output/cookie-analytics-2026-11-27"
output.mkdir(parents=True, exist_ok=True)
(output / "api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
print(json.dumps(record))
