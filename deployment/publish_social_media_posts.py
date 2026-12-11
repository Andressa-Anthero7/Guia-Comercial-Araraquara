"""Publish only the social publishing workflow, preserving the local-only map."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
HOST = "ip-45-79-2-160.cloudezapp.io"
IDENTITIES = {"gca-backend": "cloudez_gca_backend", "app33": "codex_cloudez_app33"}
API_ROOT = "/srv/gca-backend.2d4f02a0.configr.cloud/www"
PUBLIC_ROOT = "/srv/app33.2d4f02a0.configr.cloud/www"
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"
RELEASE = "social-media-posts-2026-12-09-r2"
OUTPUT = ROOT / "output" / RELEASE
PACKAGE = OUTPUT / f"{RELEASE}.zip"
API_FILES = [
    "core/social_media.py", "core/models.py", "core/urls.py", "core/organic_search.py",
    "core/migrations/0030_social_media_share_text.py", "core/migrations/0031_social_media_post.py",
    "backoffice_frontend/index.html", "backoffice_frontend/assets/social-media-posts-v1.js",
    "backoffice_frontend/assets/social-media-posts-v1.css",
]
PUBLIC_FILES = ["assets/social-media-posts-v1.js", "assets/social-media-posts-v1.css"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def make_package():
    files = {
        "api/core/social_media.py": ROOT / "backend/core/social_media.py",
        "api/core/migrations/0030_social_media_share_text.py": ROOT / "backend/core/migrations/0030_social_media_share_text.py",
        "api/core/migrations/0031_social_media_post.py": ROOT / "backend/core/migrations/0031_social_media_post.py",
        "api/backoffice_frontend/assets/social-media-posts-v1.js": ROOT / "frontend/public/assets/social-media-posts-v1.js",
        "api/backoffice_frontend/assets/social-media-posts-v1.css": ROOT / "frontend/public/assets/social-media-posts-v1.css",
        "public/assets/social-media-posts-v1.js": ROOT / "frontend/public/assets/social-media-posts-v1.js",
        "public/assets/social-media-posts-v1.css": ROOT / "frontend/public/assets/social-media-posts-v1.css",
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    manifest = {name: digest(path.read_bytes()) for name, path in files.items()}
    with zipfile.ZipFile(PACKAGE, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in files.items():
            archive.write(path, name)
        archive.writestr("manifest.json", json.dumps({"release": RELEASE, "files": manifest}, indent=2))
    PACKAGE.with_suffix(".sha256").write_text(digest(PACKAGE.read_bytes()) + "  " + PACKAGE.name + "\n", encoding="utf-8")
    return manifest


def upload(account):
    identity = Path.home() / ".ssh" / IDENTITIES[account]
    host = f"{account}@{HOST}"
    subprocess.run(["scp", "-P", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(identity), str(PACKAGE), host + ":" + PACKAGE.name], check=True)


def remote(account, code):
    identity = Path.home() / ".ssh" / IDENTITIES[account]
    command = ["ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(identity), f"{account}@{HOST}", (API_PYTHON if account == "gca-backend" else "python3") + " -"]
    result = subprocess.run(command, input=code, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return json.loads(lines[-1]) if lines else {}


def remote_common(account, app_root, sha):
    python = API_PYTHON if account == "gca-backend" else "python3"
    return f"ACCOUNT={account!r}\nAPP_ROOT={app_root!r}\nARCHIVE={PACKAGE.name!r}\nARCHIVE_SHA={sha!r}\nAPI_PYTHON={API_PYTHON!r}\nPYTHON={python!r}\n" + r'''
import hashlib, json, os, shutil, signal, subprocess, tempfile, zipfile
from pathlib import Path
home=Path.home()
root=Path(APP_ROOT).resolve(strict=True)
archive=home/ARCHIVE
assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE_SHA
stage_parent=home/'deploy-staging'; stage_parent.mkdir(mode=0o700,exist_ok=True)
stage=stage_parent/('social-media-posts-'+ARCHIVE_SHA[:10])
if stage.exists(): shutil.rmtree(stage)
stage.mkdir(mode=0o700)
with zipfile.ZipFile(archive) as z:
    for info in z.infolist():
        target=(stage/info.filename).resolve()
        assert stage.resolve() in target.parents
    z.extractall(stage)
manifest=json.loads((stage/'manifest.json').read_text())
for name,expected in manifest['files'].items():
    assert hashlib.sha256((stage/name).read_bytes()).hexdigest()==expected

def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

def protected_hashes():
    paths=[root/'project/settings.py',root.parent/'.env',root.parent/'etc/uwsgi/uwsgi.ini']
    return {str(path):file_hash(path) for path in paths if path.is_file()}

def app_counts():
    import sys
    sys.path.insert(0,str(root))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
    import django
    django.setup()
    from django.apps import apps
    names=['Business','BusinessDailyMetric','BusinessAudienceSurvey','CouponVoucher','Event','GuideVisit']
    counts={name:apps.get_model('core',name).objects.count() for name in names}
    if apps.all_models['core'].get('socialmediapost'):
        counts['SocialMediaPost']=apps.get_model('core','SocialMediaPost').objects.count()
    return counts

def reload_api():
    family={}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid,parent,name=line.split()
        if name=='uwsgi': family[int(pid)]=int(parent)
    masters=[pid for pid,parent in family.items() if parent not in family]
    assert len(masters)==1, 'Expected one uWSGI master for this account.'
    os.kill(masters[0],signal.SIGHUP)
    return masters[0]

def atomic_write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.social-release-',dir=path.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(data)
        if path.exists(): temp.chmod(path.stat().st_mode & 0o777)
        else: temp.chmod(0o644)
        os.replace(temp,path)
    finally: temp.unlink(missing_ok=True)

def make_backup(paths):
    parent=home/'deploy-backups'/Path(ARCHIVE).stem
    parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    backup=Path(tempfile.mkdtemp(prefix=ACCOUNT+'-files-',dir=parent))
    entries=[]
    for relative in paths:
        target=(root/relative).resolve()
        assert root in target.parents
        existed=target.is_file()
        if existed:
            saved=backup/relative; saved.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(target,saved)
        entries.append({'path':relative,'existed':existed,'sha256':file_hash(target)})
    (backup/'backup-manifest.json').write_text(json.dumps({'root':str(root),'files':entries},indent=2))
    return backup,entries

def db_backup():
    import shlex
    sys_path=str(root); import sys; sys.path.insert(0,sys_path)
    from project.database_config import database_url
    import dj_database_url
    for line in (root.parent/'.env').read_text().splitlines():
        key,sep,value=line.strip().removeprefix('export ').partition('=')
        if sep and key.strip()=='DATABASE_URL':
            import os as _os
            tokens=shlex.split(value,comments=True)
            if tokens: _os.environ.setdefault('DATABASE_URL',tokens[0])
    config=dj_database_url.parse(database_url(root))
    assert 'postgresql' in config['ENGINE'], 'Expected production PostgreSQL.'
    folder=home/'deploy-backups'/Path(ARCHIVE).stem
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    os.umask(0o077)
    env=dict(os.environ,PGHOST=config['HOST'],PGPORT=str(config.get('PORT') or 5432),PGDATABASE=config['NAME'],PGUSER=config['USER'],PGPASSWORD=config['PASSWORD'])
    target=folder/('postgres-' + __import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.dump')
    partial=target.with_suffix('.partial')
    subprocess.run(['pg_dump','--format=custom','--no-owner','--no-acl','--file',str(partial)],env=env,check=True,capture_output=True)
    listing=subprocess.run(['pg_restore','--list',str(partial)],check=True,capture_output=True)
    assert listing.stdout and partial.stat().st_size>0
    partial.replace(target)
    return {'backup':str(target),'bytes':target.stat().st_size,'sha256':file_hash(target),'archive_readable':True}
'''


def preflight_api(sha):
    code=remote_common("gca-backend",API_ROOT,sha)+r'''
import os, subprocess
assert home.name=='gca-backend'
protected=protected_hashes()
import sys; sys.path.insert(0,str(root))
os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
import django; django.setup()
from django.apps import apps
assert apps.get_model('core','GuideSocialMediaSettings').objects.count()==1
applied=subprocess.check_output([API_PYTHON,'manage.py','showmigrations','core'],cwd=root,text=True)
applied_count=sum(' [X]' in line for line in applied.splitlines())
assert applied_count in (29,31), 'Unexpected initial production migration state: '+str(applied_count)
plan=subprocess.check_output([API_PYTHON,'manage.py','migrate','core','--plan'],cwd=root,text=True)
pending=[line.strip() for line in plan.splitlines() if line.strip().startswith('core.')]
assert pending==[], 'Production has pending migrations: '+repr(pending)
result={'account':ACCOUNT,'root':str(root),'protected':protected,'applied_core_migrations':applied_count,'data_counts':app_counts(),
        'social_settings':list(apps.get_model('core','GuideSocialMediaSettings').objects.values('facebook_enabled','instagram_enabled','instagram_url').values_list('facebook_enabled','instagram_enabled','instagram_url'))}
print(json.dumps(result))
'''
    return remote("gca-backend",code)


def preflight_public(sha):
    code=remote_common("app33",PUBLIC_ROOT,sha)+r'''
assert home.name=='app33'
index=root/'index.html'
assert index.is_file() and 'Guia Comercial Araraquara' in index.read_text()
assert 'social-media-posts-v1.js' not in index.read_text()
result={'account':ACCOUNT,'root':str(root),'index_sha_before':file_hash(index),
        'assets_before':{name:file_hash(root/name) for name in ['assets/social-media-posts-v1.js','assets/social-media-posts-v1.css']}}
print(json.dumps(result))
'''
    return remote("app33",code)


def backup_database(sha):
    code=remote_common("gca-backend",API_ROOT,sha)+"import json\nprint(json.dumps(db_backup()))\n"
    return remote("gca-backend",code)


def install_api(sha,preflight,db):
    code=remote_common("gca-backend",API_ROOT,sha)
    code+="BEFORE="+repr(preflight)+"\nDB_BACKUP="+repr(db)+"\n"
    code+=r'''
import re, sys
assert home.name=='gca-backend'
paths=['core/social_media.py','core/models.py','core/urls.py','core/organic_search.py','core/migrations/0030_social_media_share_text.py','core/migrations/0031_social_media_post.py','backoffice_frontend/index.html','backoffice_frontend/assets/social-media-posts-v1.js','backoffice_frontend/assets/social-media-posts-v1.css']
backup,entries=make_backup(paths)
before=app_counts()
protected=protected_hashes()
try:
    models=(root/'core/models.py').read_text(encoding='utf-8')
    if 'share_text = models.CharField(max_length=300' not in models:
        marker='    cover_image = models.TextField(blank=True)\n'
        assert models.count(marker)==1, 'Could not safely locate social settings model field.'
        models=models.replace(marker,marker+'    share_text = models.CharField(max_length=300, default="Encontre comércios, empresas e serviços em Araraquara no Guia Comercial Araraquara.")\n')
    post_model=chr(10).join([
        "class SocialMediaPost(models.Model):", "    caption = models.TextField(blank=True)",
        "    cta_text = models.CharField(max_length=100)", "    cta_url = models.URLField(max_length=500, blank=True)",
        "    image_data = models.TextField()", "    share_count = models.PositiveIntegerField(default=0)",
        "    last_shared_at = models.DateTimeField(null=True, blank=True)", "    created_at = models.DateTimeField(auto_now_add=True)",
        "    updated_at = models.DateTimeField(auto_now=True)", "", "    class Meta:",
        "        ordering = ['-updated_at', '-pk']", "", "    def __str__(self):",
        "        return self.cta_text", "", ""
    ])
    marker='class TransactionalEmail(models.Model):\n'
    if 'class SocialMediaPost(models.Model):' not in models:
        assert models.count(marker)==1
        models=models.replace(marker,post_model+marker)
    urls=(root/'core/urls.py').read_text(encoding='utf-8')
    marker='    path("social-media/cover/", social_media.cover_image, name="social-media-cover"),\n'
    if 'path("social-media/posts/"' not in urls:
        assert urls.count(marker)==1, 'Could not safely locate the social media routes.'
        urls=urls.replace(marker,marker+'    path("social-media/posts/", social_media.posts, name="social-media-posts"),\n    path("social-media/posts/<int:post_id>/", social_media.post_detail, name="social-media-post-detail"),\n    path("social-media/posts/<int:post_id>/image/", social_media.post_image, name="social-media-post-image"),\n')
    seo=(root/'core/organic_search.py').read_text(encoding='utf-8')
    old='    return public_html(TITLE, DESCRIPTION, ORIGIN + "/", body, image=image)'
    new='    return public_html(TITLE, guide_settings.share_text or DESCRIPTION, ORIGIN + "/", body, image=image)'
    if new not in seo:
        assert seo.count(old)==1, 'Could not safely update the homepage sharing description.'
        seo=seo.replace(old,new)
    front_index=root/'backoffice_frontend/index.html'
    front_html=front_index.read_text(encoding='utf-8')
    if 'social-media-posts-v1.js' not in front_html:
        assert '</body>' in front_html
        front_html=front_html.replace('</body>','    <script defer src="/assets/social-media-posts-v1.js"></script>\n  </body>',1)
    atomic_write(root/'core/models.py',models.encode())
    atomic_write(root/'core/urls.py',urls.encode())
    atomic_write(root/'core/organic_search.py',seo.encode())
    atomic_write(front_index,front_html.encode())
    for relative in ['assets/social-media-posts-v1.js','assets/social-media-posts-v1.css']:
        atomic_write(root/'backoffice_frontend'/relative,(stage/'api/backoffice_frontend'/relative).read_bytes())
    for relative in ['core/social_media.py','core/migrations/0030_social_media_share_text.py','core/migrations/0031_social_media_post.py']:
        atomic_write(root/relative,(stage/'api'/relative).read_bytes())
    env=dict(os.environ,DJANGO_SETTINGS_MODULE='project.settings')
    subprocess.run([API_PYTHON,'manage.py','check'],cwd=root,env=env,check=True)
    plan=subprocess.check_output([API_PYTHON,'manage.py','migrate','core','--plan'],cwd=root,env=env,text=True)
    pending=[line.strip() for line in plan.splitlines() if line.strip().startswith('core.')]
    expected_pending=['core.0030_social_media_share_text','core.0031_social_media_post'] if BEFORE['applied_core_migrations']==29 else []
    assert pending==expected_pending, 'Unexpected migration plan: '+repr(pending)
    subprocess.run([API_PYTHON,'manage.py','migrate','core','--noinput'],cwd=root,env=env,check=True)
    migration_count=sum(' [X]' in line for line in subprocess.check_output([API_PYTHON,'manage.py','showmigrations','core'],cwd=root,env=env,text=True).splitlines())
    assert migration_count==31, 'Unexpected migration state after install.'
    after=app_counts()
    assert {k:v for k,v in before.items() if k!='SocialMediaPost'}=={k:v for k,v in after.items() if k!='SocialMediaPost'}, 'Existing production row counts changed.'
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute('SELECT COUNT(*) FROM core_socialmediapost')
        post_count=cursor.fetchone()[0]
    assert post_count==0
    after['SocialMediaPost']=post_count
    assert protected_hashes()==protected, 'Hosting configuration changed.'
    pid=reload_api()
    record={'account':ACCOUNT,'root':str(root),'backup':str(backup),'database_backup':DB_BACKUP,
            'files':[{'path':e['path'],'existed':e['existed'],'before_sha256':e['sha256'],'after_sha256':file_hash(root/e['path'])} for e in entries],
            'uwsgi_master_pid':pid,'applied_core_migrations':migration_count,'data_counts_before':before,'data_counts_after':after,'protected_after':protected_hashes()}
    print(json.dumps(record))
except Exception:
    # Restore application code. Additive database migrations, if already applied, remain in place.
    for entry in reversed(entries):
        path=root/entry['path']; saved=backup/entry['path']
        if entry['existed'] and saved.is_file(): atomic_write(path,saved.read_bytes())
        elif not entry['existed'] and not entry['path'].startswith('core/migrations/'): path.unlink(missing_ok=True)
    try: reload_api()
    except Exception: pass
    raise
'''
    return remote("gca-backend",code)


def install_public(sha,preflight):
    code=remote_common("app33",PUBLIC_ROOT,sha)+"BEFORE="+repr(preflight)+"\n"
    code+=r'''
assert home.name=='app33'
paths=['assets/social-media-posts-v1.js','assets/social-media-posts-v1.css']
backup,entries=make_backup(paths)
try:
    for relative in paths: atomic_write(root/relative,(stage/'public'/relative).read_bytes())
    record={'account':ACCOUNT,'root':str(root),'backup':str(backup),'files':[{'path':e['path'],'existed':e['existed'],'before_sha256':e['sha256'],'after_sha256':file_hash(root/e['path'])} for e in entries]}
    print(json.dumps(record))
except Exception:
    for entry in reversed(entries):
        path=root/entry['path']; saved=backup/entry['path']
        if entry['existed'] and saved.is_file(): atomic_write(path,saved.read_bytes())
        elif not entry['existed']: path.unlink(missing_ok=True)
    raise
'''
    return remote("app33",code)


def verify_public():
    result={}
    for path in ["/api/health/","/","/backoffice/","/assets/social-media-posts-v1.js","/assets/social-media-posts-v1.css"]:
        with urllib.request.urlopen("https://guiacomararaquara.com.br"+path,timeout=25) as response:
            assert response.status==200,path
            body=response.read()
            result[path]={'status':response.status,'bytes':len(body)}
            if path.endswith("social-media-posts-v1.js"):
                text=body.decode('utf-8')
                assert 'navigator.share' in text and 'social-media-posts-panel' in text
                assert 'AdvertiserMap' not in text and 'map/businesses' not in text
            if path=="/backoffice/":
                assert b"social-media-posts-v1.js" in body
    with urllib.request.urlopen("https://guiacomararaquara.com.br/api/social-media/settings/",timeout=25) as response:
        settings=json.load(response)
        assert 'share_text' in settings
        result['social_media_settings']='ok'
    try:
        urllib.request.urlopen("https://guiacomararaquara.com.br/api/social-media/posts/",timeout=25)
        raise AssertionError("Social publications endpoint must require staff authentication.")
    except urllib.error.HTTPError as error:
        assert error.code==403
        result['social_posts_auth']=403
    try:
        urllib.request.urlopen("https://guiacomararaquara.com.br/mapa/",timeout=25)
        raise AssertionError("Local-only advertiser map became publicly accessible.")
    except urllib.error.HTTPError as error:
        assert error.code==404
        result['local_only_map']=404
    return result


def main():
    manifest=make_package()
    sha=digest(PACKAGE.read_bytes())
    upload("gca-backend")
    upload("app33")
    api_pre=preflight_api(sha)
    public_pre=preflight_public(sha)
    db=backup_database(sha)
    api_record=install_api(sha,api_pre,db)
    public_record=install_public(sha,public_pre)
    checks=verify_public()
    record={'release':RELEASE,'package':str(PACKAGE),'sha256':sha,'files':manifest,'database_backup':db,
            'preflight':{'api':api_pre,'public':public_pre},'api_install':api_record,'public_install':public_record,
            'public_checks':checks,'completed_at':datetime.now(timezone.utc).isoformat()}
    (OUTPUT/'deployment.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record,indent=2))


if __name__=='__main__':
    main()
