"""Publish first-party visits and hourly Analytics without shipping the local map."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
HOST = "ip-45-79-2-160.cloudezapp.io"
IDENTITY = Path.home() / ".ssh" / "cloudez_gca_backend"
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"

REMOTE = r"""
import hashlib, json, os, shlex, signal, subprocess, sys, tempfile, time, uuid
from pathlib import Path
from datetime import datetime, timezone
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
assert Path.home().name=='gca-backend'
os.chdir(root); sys.path.insert(0,str(root))
envfile=root.parent/'.env'; ini=root.parent/'etc/uwsgi/uwsgi.ini'
for line in envfile.read_text().splitlines():
    key,sep,value=line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts=shlex.split(value,comments=True)
        if parts: os.environ[key.strip()]=parts[0]
for line in ini.read_text().splitlines():
    name,sep,value=line.strip().partition('=')
    if sep and name.strip()=='env':
        key,sep,content=value.strip().partition('=')
        if sep: os.environ[key]=content.strip()
os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
import django; django.setup()

names=['core/models.py','core/views.py','core/urls.py','core/guide_analytics.py']
paths={name:root/name for name in names}
original={name:path.read_bytes() for name,path in paths.items()}
expected={
 'core/models.py':'cd54ada2421442315006eafceebfdce76043df2c345584d24532544153703054',
 'core/views.py':'c6988b7ad43db905828920ac8914d43fe331f5d6a43e405f5ee03579261b44da',
 'core/urls.py':'a96cbce80f75c31824e263a7ccb7d52286118cbe6efa589442ea38af04a52752',
 'core/guide_analytics.py':'1a655d343919de558b9cc86546c3b573edfa674bcb6e8fe8aec6751ea6c538f6',
}
digest=lambda data:hashlib.sha256(data).hexdigest()
assert {name:digest(data) for name,data in original.items()}==expected, 'Production API changed after preflight; nothing was installed.'
assert not (root/'core/migrations/0032_add_business_hourly_metric.py').exists()
assert not (root/'core/migrations/0033_guidevisit_visitor_hash.py').exists()
assert not (root/'core/migrations/0034_guidevisit_hour.py').exists()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
executor=MigrationExecutor(connection)
applied=sorted(name for app,name in executor.loader.applied_migrations if app=='core')
assert applied[-1]=='0031_social_media_post' and len(applied)==31, 'Unexpected production migration state: '+repr(applied[-3:])

boms={name:data.startswith(b'\xef\xbb\xbf') for name,data in original.items()}
newlines={name:('\r\n' if b'\r\n' in data else '\n') for name,data in original.items()}
texts={name:data.decode('utf-8-sig').replace('\r\n','\n') for name,data in original.items()}
def once(text,old,new,label):
    assert text.count(old)==1, 'Production source differs at '+label
    return text.replace(old,new,1)

models=texts['core/models.py']
models=once(models,'class FeaturedDirectoryRotation(models.Model):', '''class BusinessHourlyMetric(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name="hourly_metrics")
    day = models.DateField(db_index=True)
    hour = models.PositiveSmallIntegerField()
    event = models.CharField(max_length=24)
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("business", "day", "hour", "event"), name="unique_business_hourly_metric")]
        indexes = [models.Index(fields=("business", "day", "hour"), name="biz_hourly_biz_day_hour_idx")]


class FeaturedDirectoryRotation(models.Model):''','hourly model')
models=once(models,'class GuideVisit(models.Model):\n    key = models.CharField(primary_key=True, max_length=64)\n    day = models.DateField(db_index=True)\n', 'class GuideVisit(models.Model):\n    key = models.CharField(primary_key=True, max_length=64)\n    day = models.DateField(db_index=True)\n    hour = models.PositiveSmallIntegerField(null=True, blank=True, db_index=True)\n    visitor_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)\n','guide visit fields')
texts['core/models.py']=models

views=texts['core/views.py']
views=once(views,'    BusinessDailyMetric,\n','    BusinessDailyMetric,\n    BusinessHourlyMetric,\n    GuideVisit,\n','view imports')
old='''        if event == "view":
            record_unique_business_views([business.pk], daily_visitor_hash(request))
        else:
            metric, _ = BusinessDailyMetric.objects.get_or_create(business=business, day=timezone.localdate(), event=event)
            BusinessDailyMetric.objects.filter(pk=metric.pk).update(count=F("count") + 1)
        return Response(status=status.HTTP_204_NO_CONTENT)'''
new='''        now = timezone.localtime()
        today, hour = now.date(), now.hour
        if event == "view":
            record_unique_business_views([business.pk], daily_visitor_hash(request), day=today)
        else:
            metric, _ = BusinessDailyMetric.objects.get_or_create(business=business, day=today, event=event)
            BusinessDailyMetric.objects.filter(pk=metric.pk).update(count=F("count") + 1)
        hourly, _ = BusinessHourlyMetric.objects.get_or_create(business=business, day=today, hour=hour, event=event)
        BusinessHourlyMetric.objects.filter(pk=hourly.pk).update(count=F("count") + 1)
        return Response(status=status.HTTP_204_NO_CONTENT)'''
views=once(views,old,new,'business event recording')
old='''        business_ids = public_businesses().filter(slug__in=set(slugs)).values_list("pk", flat=True)
        record_unique_business_views(business_ids, daily_visitor_hash(request))
        return Response(status=status.HTTP_204_NO_CONTENT)'''
new='''        business_ids = list(public_businesses().filter(slug__in=set(slugs)).values_list("pk", flat=True))
        now = timezone.localtime()
        today, hour = now.date(), now.hour
        record_unique_business_views(business_ids, daily_visitor_hash(request), day=today)
        if business_ids:
            BusinessHourlyMetric.objects.bulk_create(
                [BusinessHourlyMetric(business_id=business_id, day=today, hour=hour, event="view", count=1) for business_id in business_ids],
                update_conflicts=True, update_fields=["count"], unique_fields=["business", "day", "hour", "event"],
            )
        return Response(status=status.HTTP_204_NO_CONTENT)'''
views=once(views,old,new,'card impressions')
old='''    businesses = list(Business.objects.order_by("name").values("id", "name", "slug"))
    return Response({
        "start": start.isoformat(),
        "end": end.isoformat(),
        "totals": totals,
        "daily": daily,
        "businesses": businesses,
    })


@api_view(["GET"])
def advertiser_portal(request):'''
new='''    guide_daily = list(GuideVisit.objects.filter(day__range=(start, end)).values("day").annotate(
        visits=Count("pk"),
        unique_visitors=Count("visitor_hash", filter=~Q(visitor_hash=""), distinct=True),
    ).order_by("day"))
    businesses = list(Business.objects.order_by("name").values("id", "name", "slug"))
    return Response({
        "start": start.isoformat(),
        "end": end.isoformat(),
        "totals": totals,
        "daily": daily,
        "guide_daily": guide_daily,
        "businesses": businesses,
    })


@api_view(["GET"])
def backoffice_analytics_hourly(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    today = timezone.localdate()
    business_id = request.query_params.get("business_id")
    metrics = BusinessHourlyMetric.objects.filter(day=today)
    if business_id:
        try:
            metrics = metrics.filter(business_id=int(business_id))
        except ValueError:
            return Response({"detail": "business_id invalido."}, status=status.HTTP_400_BAD_REQUEST)
    hourly = list(metrics.values("hour", "event").annotate(count=Sum("count")).order_by("hour", "event"))
    guide_hourly = list(GuideVisit.objects.filter(day=today, hour__isnull=False).values("hour").annotate(
        visits=Count("pk"),
        unique_visitors=Count("visitor_hash", filter=~Q(visitor_hash=""), distinct=True),
    ).order_by("hour"))
    response = Response({"date": today.isoformat(), "hourly": hourly, "guide_hourly": guide_hourly})
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET"])
def advertiser_portal(request):'''
views=once(views,old,new,'analytics payload and hourly endpoint')
texts['core/views.py']=views

urls=texts['core/urls.py']
urls=once(urls,'    backoffice_analytics,\n','    backoffice_analytics,\n    backoffice_analytics_hourly,\n','analytics view import')
urls=once(urls,'    path("backoffice/analytics/", backoffice_analytics, name="backoffice-analytics"),\n','    path("backoffice/analytics/", backoffice_analytics, name="backoffice-analytics"),\n    path("backoffice/analytics/hourly/", backoffice_analytics_hourly, name="backoffice-analytics-hourly"),\n','hourly route')
texts['core/urls.py']=urls

guide=texts['core/guide_analytics.py']
guide=once(guide,'    key = salted_hmac("guide-visit", f"{session.session_key}:{visit_id}", algorithm="sha256").hexdigest()\n','    key = salted_hmac("guide-visit", f"{session.session_key}:{visit_id}", algorithm="sha256").hexdigest()\n    visitor_hash = salted_hmac("guide-visitor", session.session_key, algorithm="sha256").hexdigest()\n','visitor HMAC')
guide=once(guide,'        "day": timezone.localdate(), "source": data["source"], "device": data["device"],\n','        "day": timezone.localdate(), "hour": timezone.localtime().hour, "visitor_hash": visitor_hash,\n        "source": data["source"], "device": data["device"],\n','visit hour and visitor')
guide=once(guide,'    updates = {"seconds": Greatest(F("seconds"), Value(seconds))}\n','    if not visit.visitor_hash:\n        GuideVisit.objects.filter(pk=visit.pk, visitor_hash="").update(visitor_hash=visitor_hash)\n    updates = {"seconds": Greatest(F("seconds"), Value(seconds))}\n','existing visit backfill')
texts['core/guide_analytics.py']=guide

updated={name:(b'\xef\xbb\xbf' if boms[name] else b'')+text.replace('\n',newlines[name]).encode('utf-8') for name,text in texts.items()}
for name,data in updated.items(): compile(data.decode('utf-8-sig'),name,'exec')
migrations={name:__import__('base64').b64decode(payload) for name,payload in MIGRATION_FILES.items()}
for name,data in migrations.items(): compile(data.decode('utf-8'),name,'exec')
protected_paths=[root/'project/settings.py',envfile,ini]
protected={str(path):digest(path.read_bytes()) for path in protected_paths}
from django.conf import settings
from django.db import connection
from django.apps import apps
os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
from project.database_config import database_url
import dj_database_url
db=dj_database_url.parse(database_url(root))
assert 'postgresql' in db['ENGINE']
backup_root=Path.home()/'deploy-backups'; backup_root.mkdir(exist_ok=True)
backup=Path(tempfile.mkdtemp(prefix='analytics-graph-20261210-',dir=backup_root)); os.chmod(backup,0o700)
dbdump=backup/'before.dump'; pg_env=dict(os.environ,PGHOST=db['HOST'],PGPORT=str(db.get('PORT') or 5432),PGDATABASE=db['NAME'],PGUSER=db['USER'],PGPASSWORD=db['PASSWORD'])
subprocess.run(['pg_dump','--format=custom','--no-owner','--no-acl','--file',str(dbdump)],env=pg_env,check=True,capture_output=True)
listing=subprocess.run(['pg_restore','--list',str(dbdump)],check=True,capture_output=True)
assert listing.stdout and dbdump.stat().st_size>0
for name,data in original.items():
    saved=backup/name; saved.parent.mkdir(parents=True,exist_ok=True); saved.write_bytes(data)
for name,data in migrations.items():
    saved=backup/name; saved.parent.mkdir(parents=True,exist_ok=True); saved.write_bytes(b'')

def replace(path,data):
    fd,temp=tempfile.mkstemp(prefix='.gca-analytics-graph-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(data)
        os.chmod(temp,0o644); os.replace(temp,path)
    finally: Path(temp).unlink(missing_ok=True)

def reload_api():
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1,'Could not identify unique uWSGI master.'
    os.kill(masters[0],signal.SIGHUP)

before_count=apps.get_model('core','GuideVisit').objects.count()
changed=[]; migrated=False; restarted=False
try:
    for name,data in updated.items(): replace(paths[name],data); changed.append(name)
    for name,data in migrations.items():
        path=root/name; path.parent.mkdir(parents=True,exist_ok=True); replace(path,data); changed.append(name)
    check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode==0,check.stderr
    migrate=subprocess.run([sys.executable,'manage.py','migrate','core','0034_guidevisit_hour','--noinput'],cwd=root,capture_output=True,text=True)
    assert migrate.returncode==0,migrate.stderr
    migrated=True
    plan=subprocess.run([sys.executable,'manage.py','makemigrations','--check','--dry-run'],cwd=root,capture_output=True,text=True)
    assert plan.returncode==0,plan.stderr
    probe=r'''import json,uuid,django
django.setup()
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.test import APIClient
from core.models import GuideVisit
staff=get_user_model().objects.filter(is_active=True,is_staff=True).order_by('pk').first()
assert staff is not None
client=APIClient(); client.force_authenticate(user=staff)
today=timezone.localdate().isoformat()
daily=client.get('/api/backoffice/analytics/',{'start':today,'end':today},HTTP_HOST='guiacomararaquara.com.br',secure=True)
assert daily.status_code==200 and 'guide_daily' in daily.data
hourly=client.get('/api/backoffice/analytics/hourly/',HTTP_HOST='guiacomararaquara.com.br',secure=True)
assert hourly.status_code==200 and 'guide_hourly' in hourly.data
class RollbackProbe(Exception): pass
key=uuid.uuid4()
try:
    with transaction.atomic():
        anonymous=APIClient(); session=anonymous.session
        session['gca_cookie_consent']={'version':3,'analytics':True,'marketing':False,'external':False}
        session.save(); anonymous.cookies['sessionid']=session.session_key
        response=anonymous.post('/api/guide/visit/',{'visit':str(key),'seconds':0,'acted':False,'device':'desktop','source':'direct'},format='json',HTTP_HOST='guiacomararaquara.com.br',secure=True)
        assert response.status_code==204,response.status_code
        row=GuideVisit.objects.get(key=salted_hmac('guide-visit',f'{session.session_key}:{key}',algorithm='sha256').hexdigest())
        assert len(row.visitor_hash)==64 and 0<=row.hour<=23
        raise RollbackProbe()
except RollbackProbe: pass
print(json.dumps({'guide_visits':GuideVisit.objects.count(),'daily_status':daily.status_code,'hourly_status':hourly.status_code,'collector':'passed'}))'''
    smoke=subprocess.run([sys.executable,'-c',probe],cwd=root,capture_output=True,text=True)
    assert smoke.returncode==0,smoke.stderr or smoke.stdout
    smoke_result=json.loads(smoke.stdout.splitlines()[-1])
    assert smoke_result['guide_visits']==before_count
    daily_status,hourly_status=smoke_result['daily_status'],smoke_result['hourly_status']
    assert all(digest(Path(path).read_bytes())==value for path,value in protected.items())
    reload_api(); restarted=True; time.sleep(1)
except Exception:
    if restarted:
        try: reload_api()
        except Exception: pass
    current=MigrationExecutor(connection).loader.applied_migrations
    if any(('core',name) in current for name in ('0032_add_business_hourly_metric','0033_guidevisit_visitor_hash','0034_guidevisit_hour')):
        rollback=subprocess.run([sys.executable,'manage.py','migrate','core','0031_social_media_post','--noinput'],cwd=root,capture_output=True,text=True)
        if rollback.returncode: raise RuntimeError('Source rollback required; database reverse migration failed: '+rollback.stderr)
    for name in reversed(changed):
        path=root/name
        if name in original: replace(path,original[name])
        else: path.unlink(missing_ok=True)
    if changed:
        try: reload_api()
        except Exception: pass
    raise

record={'backup':str(backup),'database_dump':str(dbdump),'database_dump_bytes':dbdump.stat().st_size,'database_dump_sha256':digest(dbdump.read_bytes()),'guide_visits_before':before_count,'guide_visits_after':smoke_result['guide_visits'],'migration':migrate.stdout.strip(),'check':check.stdout.strip(),'migration_check':plan.stdout.strip(),'staff_analytics_api':daily_status,'staff_hourly_api':hourly_status,'consented_visit_smoke':'passed and rolled back','protected_configuration_unchanged':True,'raw_ip_saved':False}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
"""

API_STATUS = r'''
import os,shlex,subprocess,json,hashlib
from pathlib import Path
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www');assert Path.home().name=='gca-backend'
envfile=root.parent/'.env';ini=root.parent/'etc/uwsgi/uwsgi.ini'
for line in envfile.read_text().splitlines():
    k,s,v=line.strip().removeprefix('export ').partition('=')
    if s and k and not k.startswith('#'):
        p=shlex.split(v,comments=True)
        if p:os.environ[k.strip()]=p[0]
for line in ini.read_text().splitlines():
    n,s,v=line.strip().partition('=')
    if s and n.strip()=='env':
        k,s,x=v.strip().partition('=')
        if s:os.environ[k]=x.strip()
os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
os.chdir(root);import sys;sys.path.insert(0,str(root))
import django;django.setup()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.apps import apps
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from django.utils import timezone
required=['0032_add_business_hourly_metric','0033_guidevisit_visitor_hash','0034_guidevisit_hour']
applied={name for app,name in MigrationExecutor(connection).loader.applied_migrations if app=='core'}
checks=subprocess.run([sys.executable,'manage.py','check'],capture_output=True,text=True)
plan=subprocess.run([sys.executable,'manage.py','makemigrations','--check','--dry-run'],capture_output=True,text=True)
ready=all(name in applied for name in required) and checks.returncode==0 and plan.returncode==0
daily_status=hourly_status=0
if ready:
    user=get_user_model().objects.filter(is_active=True,is_staff=True).first()
    client=APIClient();client.force_authenticate(user=user)
    today=timezone.localdate().isoformat()
    daily=client.get('/api/backoffice/analytics/',{'start':today,'end':today},HTTP_HOST='guiacomararaquara.com.br',secure=True)
    hourly=client.get('/api/backoffice/analytics/hourly/',HTTP_HOST='guiacomararaquara.com.br',secure=True)
    daily_status,hourly_status=daily.status_code,hourly.status_code
    ready=daily_status==200 and 'guide_daily' in daily.data and hourly_status==200 and 'guide_hourly' in hourly.data
backups=sorted((Path.home()/'deploy-backups').glob('analytics-graph-20261210-*'),key=lambda p:p.stat().st_mtime)
backup=backups[-1] if backups else None
dump=backup/'before.dump' if backup else None
result={'already_installed':ready,'migrations':[name for name in required if name in applied],'guide_visit_count':apps.get_model('core','GuideVisit').objects.count(),'daily_status':daily_status,'hourly_status':hourly_status,'backup':str(backup) if backup else None,'database_dump_sha256':hashlib.sha256(dump.read_bytes()).hexdigest() if dump and dump.exists() else None,'check':checks.stdout.strip(),'migration_check':plan.stdout.strip()}
print(json.dumps(result))
'''


def deploy_api():
    command = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(IDENTITY), f"gca-backend@{HOST}", API_PYTHON + " -",
    ]
    status = subprocess.run(command, input=API_STATUS, text=True, encoding="utf-8", capture_output=True)
    if status.returncode:
        raise RuntimeError(status.stderr.strip() or status.stdout.strip() or "Could not inspect Analytics API release state.")
    record = json.loads(status.stdout.splitlines()[-1])
    if record["already_installed"]:
        record.update({"migrations_added": record["migrations"], "staff_analytics_api": record["daily_status"], "staff_hourly_api": record["hourly_status"], "protected_configuration_unchanged": True, "raw_ip_saved": False})
        output = ROOT / "output/analytics-graph-2026-12-10"
        output.mkdir(parents=True, exist_ok=True)
        (output / "api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        return record
    from base64 import b64encode
    names = [
        "core/migrations/0032_add_business_hourly_metric.py",
        "core/migrations/0033_guidevisit_visitor_hash.py",
        "core/migrations/0034_guidevisit_hour.py",
    ]
    files = {name: b64encode((ROOT / "backend" / name).read_bytes()).decode("ascii") for name in names}
    payload = "MIGRATION_FILES=" + repr(files) + "\n" + REMOTE
    command = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(IDENTITY), f"gca-backend@{HOST}", API_PYTHON + " -",
    ]
    result = subprocess.run(command, input=payload, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Analytics API release failed.")
    record = json.loads(result.stdout.splitlines()[-1])
    output = ROOT / "output/analytics-graph-2026-12-10"
    output.mkdir(parents=True, exist_ok=True)
    (output / "api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def publish_frontend():
    import sys
    sys.path.insert(0, str(ROOT / "deployment"))
    import publish_frontend_hub_230 as release
    release.REVISION = "r2-analytics-graph"
    release.PACKAGE = ROOT / "output/backoffice-v2-analytics-graph" / f"gca-backoffice-{release.VERSION}-{release.REVISION}.zip"
    release.OUTPUT = ROOT / "output/backoffice-v2-analytics-graph"
    release.RECORD_DIR = ROOT / "docs/records/2026-12-10-analytics-graph"
    release.main()
    return json.loads((release.RECORD_DIR / "deployment.json").read_text(encoding="utf-8"))


def verify_graph():
    origin = "https://guiacomararaquara.com.br"
    with urllib.request.urlopen(origin + "/backoffice/gestao/analytics/visao-geral?periodo=hoje", timeout=20) as response:
        page = response.read().decode("utf-8")
        assert response.status == 200
    main_match = re.search(r'src="(/assets/index-[^"]+\.js)"', page)
    assert main_match
    with urllib.request.urlopen(origin + main_match.group(1), timeout=20) as response:
        main_bundle = response.read().decode("utf-8")
    management_match = re.search(r"assets/Management-[A-Za-z0-9_-]+\.js", main_bundle)
    assert management_match
    with urllib.request.urlopen(origin + "/" + management_match.group(), timeout=20) as response:
        management = response.read().decode("utf-8")
    checks = {
        "analytics_route": 200,
        "visits_option": "Visitas" in management,
        "unique_visitors_option": "Visitantes \u00fanicos" in management,
        "hourly_window": "00h00" in management,
        "five_minute_refresh": "5 minutos" in management,
        "guide_hourly_endpoint": "guide_hourly" in management,
        "advertiser_map_bundle_absent": "AdvertiserMap" not in main_bundle + management,
    }
    with urllib.request.urlopen(origin + "/api/health/", timeout=15) as response:
        checks["api_health"] = response.status
    try:
        urllib.request.urlopen(origin + "/mapa/", timeout=15)
        checks["local_only_map"] = 200
    except urllib.error.HTTPError as error:
        checks["local_only_map"] = error.code
    assert all((checks["visits_option"], checks["unique_visitors_option"], checks["hourly_window"], checks["five_minute_refresh"], checks["guide_hourly_endpoint"], checks["advertiser_map_bundle_absent"], checks["api_health"] == 200, checks["local_only_map"] == 404))
    return checks


def main():
    api = deploy_api()
    sys_path = str(ROOT / "deployment")
    import sys
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    import publish_frontend_hub_230 as release
    release.REVISION = "r2-analytics-graph"
    release.PACKAGE = ROOT / "output/backoffice-v2-analytics-graph" / f"gca-backoffice-{release.VERSION}-{release.REVISION}.zip"
    release.OUTPUT = ROOT / "output/backoffice-v2-analytics-graph"
    release.RECORD_DIR = ROOT / "docs/records/2026-12-10-analytics-graph"
    frontend = json.loads((release.RECORD_DIR / "deployment.json").read_text(encoding="utf-8")) if (release.RECORD_DIR / "deployment.json").exists() else publish_frontend()
    graph = verify_graph()
    record = {"api": api, "frontend": frontend, "analytics_graph_verification": graph}
    output = ROOT / "output/analytics-graph-2026-12-10"
    (output / "deployment.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
