"""Verify production consent and business-event writes, then roll them back."""
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
SSH = [
    "ssh", "-P", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
    "-i", str(Path.home() / ".ssh/cloudez_gca_backend"),
    "gca-backend@ip-45-79-2-160.cloudezapp.io",
    "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -",
]
SETUP = r'''
import os, shlex, sys
from pathlib import Path
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
for line in (root.parent/'.env').read_text().splitlines():
    key,sep,value=line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts=shlex.split(value,comments=True)
        if parts: os.environ[key.strip()]=parts[0]
for process in Path('/proc').iterdir():
    if not process.name.isdigit(): continue
    try:
        if process.stat().st_uid==os.getuid() and (process/'comm').read_text().strip()=='uwsgi':
            for item in (process/'environ').read_bytes().split(b'\0'):
                key,sep,value=item.partition(b'=')
                if sep: os.environ[key.decode()]=value.decode()
            break
    except (OSError,UnicodeError): pass
os.chdir(root); sys.path.insert(0,str(root)); os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
import django; django.setup()
'''
CHECK = r'''
import json
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.test import APIClient
from core.models import Business, BusinessDailyMetric

assert 'postgresql' in connection.settings_dict['ENGINE']
business=Business.objects.filter(status=Business.Status.ACTIVE).exclude(instagram='').order_by('pk').first()
assert business is not None, 'No active business with Instagram URL available for verification.'
day=timezone.localdate()
def count(event):
    return BusinessDailyMetric.objects.filter(business=business,day=day,event=event).values_list('count',flat=True).first() or 0
baseline={event:count(event) for event in ('whatsapp','instagram','map','about','reviews')}
class RollbackProbe(Exception): pass
try:
    with transaction.atomic():
        allowed=APIClient()
        allowed_session=allowed.session
        allowed_session['gca_cookie_consent']={'version':3,'analytics':True,'marketing':False,'external':False}
        allowed_session.save()
        allowed.cookies['sessionid']=allowed_session.session_key
        session=allowed.get('/api/privacy/cookie-consent/',HTTP_HOST='guiacomararaquara.com.br',secure=True)
        assert session.status_code==200 and session.data and session.data.get('consent') and session.data['consent'].get('version')==3 and session.data['consent'].get('analytics') is True, {'status':session.status_code,'data':session.data}
        written={}
        for event in ('whatsapp','instagram','map','about','reviews'):
            response=allowed.post(f'/api/businesses/{business.slug}/events/',{'event':event},format='json',HTTP_HOST='guiacomararaquara.com.br',secure=True)
            assert response.status_code==204, (event,response.status_code,getattr(response,'data',None))
            written[event]=count(event)
            assert written[event]==baseline[event]+1,(event,baseline[event],written[event])

        denied=APIClient()
        denied_session=denied.session
        denied_session['gca_cookie_consent']={'version':3,'analytics':False,'marketing':False,'external':False}
        denied_session.save()
        denied.cookies['sessionid']=denied_session.session_key
        no_consent=denied.get('/api/privacy/cookie-consent/',HTTP_HOST='guiacomararaquara.com.br',secure=True)
        assert no_consent.status_code==200 and no_consent.data['consent']['analytics'] is False
        for event in ('whatsapp','instagram','map','about','reviews'):
            response=denied.post(f'/api/businesses/{business.slug}/events/',{'event':event},format='json',HTTP_HOST='guiacomararaquara.com.br',secure=True)
            assert response.status_code==204 and count(event)==written[event], (event,response.status_code,count(event))
        raise RollbackProbe()
except RollbackProbe:
    pass
after={event:count(event) for event in ('whatsapp','instagram','map','about','reviews')}
assert after==baseline,(baseline,after)
print(json.dumps({'database':'postgresql','business_slug':business.slug,'day':str(day),'consent_enabled_events_incremented':True,'consent_disabled_events_ignored':True,'counts_before_rollback':baseline,'counts_after_rollback':after,'rollback_clean':True}))
'''


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 2 and sys.argv[1] == "--info":
        info = """
import json
from django.conf import settings
print(json.dumps({'session_engine':settings.SESSION_ENGINE,'session_cookie_name':settings.SESSION_COOKIE_NAME,'session_cookie_domain':settings.SESSION_COOKIE_DOMAIN,'session_cookie_secure':settings.SESSION_COOKIE_SECURE,'session_save_every_request':settings.SESSION_SAVE_EVERY_REQUEST}))
"""
        result = subprocess.run(SSH, input=SETUP + info, text=True, encoding="utf-8", capture_output=True)
        if result.returncode:
            raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Production session configuration inspection failed.")
        print(json.dumps(json.loads(result.stdout), indent=2, ensure_ascii=False))
        raise SystemExit(0)
    if len(sys.argv) == 2 and sys.argv[1] == "--consent-api":
        probe = r"""
import json
from django.conf import settings
from django.contrib.sessions.models import Session
from importlib import import_module
from rest_framework.test import APIClient
client=APIClient()
response=client.post('/api/privacy/cookie-consent/',{'analytics':True,'marketing':False,'external':False},format='json',HTTP_HOST='studioz.guiacomararaquara.com.br',secure=True)
key=client.cookies.get(settings.SESSION_COOKIE_NAME).value if settings.SESSION_COOKIE_NAME in client.cookies else ''
row=Session.objects.filter(session_key=key).first()
result={'status':response.status_code,'body':response.data,'session_key_present':bool(key),'session_row_present':row is not None,'decoded_session':row.get_decoded() if row else None,'raw_session_data':row.session_data if row else None}
get=client.get('/api/privacy/cookie-consent/',HTTP_HOST='studioz.guiacomararaquara.com.br',secure=True)
result['read_back']=get.data
SessionStore=import_module(settings.SESSION_ENGINE).SessionStore
if key: SessionStore(session_key=key).delete()
result['temporary_session_removed']=not SessionStore(session_key=key).exists(key) if key else True
print(json.dumps(result))
"""
        result = subprocess.run(SSH, input=SETUP + probe, text=True, encoding="utf-8", capture_output=True)
        if result.returncode:
            raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Production consent API verification failed.")
        print(json.dumps(json.loads(result.stdout), indent=2, ensure_ascii=False))
        raise SystemExit(0)
    if len(sys.argv) == 2 and sys.argv[1] == "--remote-source":
        inspect = r"""
from pathlib import Path
source=(Path('/srv/gca-backend.2d4f02a0.configr.cloud/www/core/views.py')).read_text()
start=source.index('def cookie_consent')
print(source[start:start+1200])
"""
        result = subprocess.run(SSH, input=SETUP + inspect, text=True, encoding="utf-8", capture_output=True)
        if result.returncode:
            raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Production source inspection failed.")
        print(result.stdout)
        raise SystemExit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--business-count":
        slug = sys.argv[2]
        query = f"""
import json
from datetime import timedelta
from django.utils import timezone
from core.models import Business,BusinessDailyMetric
business=Business.objects.filter(public_subdomain={slug!r}).first() or Business.objects.filter(slug={slug!r}).first()
assert business is not None,'Business slug not found.'
today=timezone.localdate(); start=today-timedelta(days=29)
rows=BusinessDailyMetric.objects.filter(business=business,day__range=(start,today)).values('event','count').order_by('event')
counts={{row['event']:row['count'] for row in rows}}
print(json.dumps({{'business':business.name,'slug':business.slug,'today':str(today),'range_start':str(start),'range_end':str(today),'last_30_days':counts,'totals_today':{{row['event']:row['count'] for row in BusinessDailyMetric.objects.filter(business=business,day=today).values('event','count')}}}}))
"""
        result = subprocess.run(SSH, input=SETUP + query, text=True, encoding="utf-8", capture_output=True)
        if result.returncode:
            raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Business metric read failed.")
        print(json.dumps(json.loads(result.stdout), indent=2, ensure_ascii=False))
        raise SystemExit(0)
    if len(sys.argv) == 2:
        key = sys.argv[1]
        cleanup = f"""
import json
from django.conf import settings
from importlib import import_module
SessionStore=import_module(settings.SESSION_ENGINE).SessionStore
store=SessionStore(session_key={key!r})
data=store.load()
record={{'session_engine':settings.SESSION_ENGINE,'has_consent':bool(data.get('gca_cookie_consent')),'analytics_consent':data.get('gca_cookie_consent',{{}}).get('analytics')}}
store.delete()
record['temporary_session_removed']=not SessionStore(session_key={key!r}).exists({key!r})
print(json.dumps(record))
"""
        result = subprocess.run(SSH, input=SETUP + cleanup, text=True, encoding="utf-8", capture_output=True)
        if result.returncode:
            raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Production session inspection failed.")
        print(json.dumps(json.loads(result.stdout), indent=2, ensure_ascii=False))
        raise SystemExit(0)
    result = subprocess.run(SSH, input=SETUP + CHECK, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Production analytics verification failed.")
    report = json.loads(result.stdout)
    output = ROOT / "output/analytics-click-tracking-2026-12-03/verification.json"
    data = json.loads(output.read_text(encoding="utf-8"))
    data["production_api_database_rollback_verification"] = report
    data["source"] = "Production PostgreSQL audit, production browser checks with metric POSTs intercepted, and APIClient write/consent verification rolled back in a database transaction"
    output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
