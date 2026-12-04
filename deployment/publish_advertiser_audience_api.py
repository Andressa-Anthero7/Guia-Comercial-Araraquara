"""Install the anonymous advertiser audience survey API and its isolated table."""
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
MODEL_SOURCE = ROOT / "backend/core/models.py"
URL_SOURCE = ROOT / "backend/core/urls.py"
AUDIENCE_SOURCE = ROOT / "backend/core/business_audience.py"
MIGRATION_SOURCE = ROOT / "backend/core/migrations/0027_business_audience_survey.py"
MODEL_START = "class BusinessAudienceSurvey(models.Model):"
MODEL_END = "\n\nclass BusinessImage(models.Model):"
URL_IMPORT_OLD = "from . import business_video"
URL_IMPORT_NEW = "from . import business_video\nfrom . import business_audience"
URL_ANCHOR = '    path("guide/visit/", guide_analytics.collect),\n'
URL_ROUTES = (
    '    path("business-audience/<str:business_ref>/", business_audience.submit, name="business-audience-submit"),\n'
    '    path("advertiser/audience/", business_audience.advertiser_report, name="advertiser-audience-report"),\n'
)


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
for line in (root.parent/'etc/uwsgi/uwsgi.ini').read_text().splitlines():
    name,sep,value=line.strip().partition('=')
    if sep and name.strip()=='env':
        key,sep,content=value.strip().partition('=')
        if sep: os.environ[key]=content.strip()

models_path=root/'core/models.py'; urls_path=root/'core/urls.py'
audience_path=root/'core/business_audience.py'; migration_path=root/'core/migrations/0027_business_audience_survey.py'
original_models=models_path.read_bytes(); original_urls=urls_path.read_bytes()
models_text=original_models.decode('utf-8'); urls_text=original_urls.decode('utf-8')
original_audience=audience_path.read_bytes() if audience_path.exists() else None
model_exists=MODEL_START in models_text
routes_exist='business-audience/' in urls_text and 'advertiser/audience/' in urls_text
migration_exists=migration_path.exists()
if original_audience is not None or migration_exists or model_exists or routes_exist:
    assert original_audience is not None and migration_exists and model_exists and routes_exist and URL_IMPORT_NEW in urls_text, 'Audience API deployment is incomplete or production structure changed.'
    mode='update'
    updated_models=original_models
    updated_urls=original_urls
else:
    assert models_text.count(MODEL_END)==1, 'Production model structure changed.'
    assert urls_text.count(URL_IMPORT_OLD)==1 and URL_IMPORT_NEW not in urls_text, 'Production API imports changed.'
    assert urls_text.count(URL_ANCHOR)==1, 'Production API routes changed.'
    mode='install'
    updated_models=models_text.replace(MODEL_END, '\n\n'+MODEL_BLOCK+MODEL_END, 1).encode('utf-8')
    updated_urls=urls_text.replace(URL_IMPORT_OLD, URL_IMPORT_NEW, 1).replace(URL_ANCHOR, URL_ANCHOR+URL_ROUTES, 1).encode('utf-8')
for data,path in [(updated_models,models_path),(updated_urls,urls_path),(AUDIENCE_SOURCE,audience_path),(MIGRATION_SOURCE,migration_path)]:
    if mode=='install' or path==audience_path:
        compile(data.decode('utf-8') if isinstance(data,bytes) else data, str(path), 'exec')

protected={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py',envfile,root.parent/'etc/uwsgi/uwsgi.ini']}
backup=Path(tempfile.mkdtemp(prefix='advertiser-audience-',dir=Path.home()))
(backup/'core/models.py').parent.mkdir(parents=True,exist_ok=True)
(backup/'core/models.py').write_bytes(original_models)
(backup/'core/urls.py').write_bytes(original_urls)
if original_audience is not None: (backup/'core/business_audience.py').write_bytes(original_audience)
(backup/'installation-payload.json').write_text(json.dumps({'model_block_sha256':hashlib.sha256(MODEL_BLOCK.encode()).hexdigest(),'api_sha256':hashlib.sha256(AUDIENCE_SOURCE.encode()).hexdigest(),'migration_sha256':hashlib.sha256(MIGRATION_SOURCE.encode()).hexdigest()},indent=2))

def replace(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.gca-audience-',dir=path.parent)
    with os.fdopen(fd,'wb') as stream: stream.write(data)
    os.chmod(name,0o644); os.replace(name,path)

changed=[]; migrated=False
try:
    if mode=='install':
        replace(models_path,updated_models); changed.append(models_path)
        replace(urls_path,updated_urls); changed.append(urls_path)
    replace(audience_path,AUDIENCE_SOURCE.encode()); changed.append(audience_path)
    if mode=='install':
        replace(migration_path,MIGRATION_SOURCE.encode()); changed.append(migration_path)
    check=subprocess.run([sys.executable,'manage.py','check'],cwd=root,capture_output=True,text=True)
    assert check.returncode==0,check.stderr
    if mode=='install':
        migration=subprocess.run([sys.executable,'manage.py','migrate','core','0027','--noinput'],cwd=root,capture_output=True,text=True)
        assert migration.returncode==0,migration.stderr
        migrated=True
    plan=subprocess.run([sys.executable,'manage.py','makemigrations','--check','--dry-run'],cwd=root,capture_output=True,text=True)
    assert plan.returncode==0,plan.stderr
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest for p,digest in protected.items()), 'Protected production configuration changed.'
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1,'Could not identify unique uWSGI master.'
    os.kill(masters[0],signal.SIGHUP)
except Exception:
    if migrated:
        rollback=subprocess.run([sys.executable,'manage.py','migrate','core','0026','--noinput'],cwd=root,capture_output=True,text=True)
        assert rollback.returncode==0,rollback.stderr
    if mode=='install':
        for path,data in [(models_path,original_models),(urls_path,original_urls)]: replace(path,data)
        audience_path.unlink(missing_ok=True); migration_path.unlink(missing_ok=True)
    elif original_audience is not None:
        replace(audience_path,original_audience)
    raise

record={'mode':mode,'backup':str(backup),'files':['core/models.py','core/urls.py','core/business_audience.py','core/migrations/0027_business_audience_survey.py'] if mode=='install' else ['core/business_audience.py'],'migration':'0027_business_audience_survey' if mode=='install' else 'unchanged','migration_result':migration.stdout.strip() if mode=='install' else 'already applied','check':check.stdout.strip(),'migration_check':plan.stdout.strip(),'protected_configuration_unchanged':True,'raw_ip_or_identity_stored':False,'minimum_group_size':5,'retention_days':35}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''


def main():
    models = MODEL_SOURCE.read_text(encoding="utf-8")
    urls = URL_SOURCE.read_text(encoding="utf-8")
    model_block = models[models.index(MODEL_START):models.index(MODEL_END, models.index(MODEL_START))]
    audience_source = AUDIENCE_SOURCE.read_text(encoding="utf-8")
    migration_source = MIGRATION_SOURCE.read_text(encoding="utf-8")
    payload = (
        "MODEL_BLOCK=" + repr(model_block) + "\n"
        + "MODEL_START=" + repr(MODEL_START) + "\n"
        + "MODEL_END=" + repr(MODEL_END) + "\n"
        + "URL_IMPORT_OLD=" + repr(URL_IMPORT_OLD) + "\n"
        + "URL_IMPORT_NEW=" + repr(URL_IMPORT_NEW) + "\n"
        + "URL_ANCHOR=" + repr(URL_ANCHOR) + "\n"
        + "URL_ROUTES=" + repr(URL_ROUTES) + "\n"
        + "AUDIENCE_SOURCE=" + repr(audience_source) + "\n"
        + "MIGRATION_SOURCE=" + repr(migration_source) + "\n"
        + REMOTE
    )
    compile(payload, "remote-advertiser-audience-api.py", "exec")
    command = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(Path.home() / ".ssh" / "cloudez_gca_backend"),
        "gca-backend@ip-45-79-2-160.cloudezapp.io",
        "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -",
    ]
    result = subprocess.run(command, input=payload, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"Audience API publish failed ({result.returncode}).")
    record = json.loads(result.stdout)
    output = ROOT / "output/advertiser-audience"
    output.mkdir(parents=True, exist_ok=True)
    (output / "api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
