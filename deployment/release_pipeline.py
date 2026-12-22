"""Build an allowlisted delta; deploy with backups and durable rollback journals."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from urllib.parse import urlsplit, unquote

try:
    from .capture_production import ACCOUNTS, HOST
except ImportError:
    from capture_production import ACCOUNTS, HOST

ROOT = Path(__file__).resolve().parents[1]
API_PYTHON = '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def active_files(web):
    web = web.resolve()
    queue = [web/name for name in ('index.html', '404.html', 'robots.txt', 'sw.js') if (web/name).is_file()]
    seen = set()
    while queue:
        p = queue.pop().resolve()
        if p in seen: continue
        if web not in p.parents: raise ValueError('Asset outside build')
        seen.add(p)
        if p.suffix not in ('.html', '.js', '.css'): continue
        content = p.read_text(errors='ignore')
        refs = re.findall(r'''["']([^"'\s<>]+\.(?:js|css|svg|png|jpg|jpeg|webp|gif|woff2?)(?:\?[^"']*)?)["']''', content)
        refs += re.findall(r'''url\(["']?([^\s)"']+)''', content)
        for ref in refs:
            parsed = urlsplit(ref)
            if parsed.scheme or parsed.netloc: continue
            rel = unquote(parsed.path)
            asset = (web/rel.lstrip('/') if rel.startswith(('/', 'assets/')) else p.parent/rel).resolve()
            if web in asset.parents and asset.is_file() and asset not in seen: queue.append(asset)
    return sorted(seen)


def build(baseline, output, revision):
    if not re.fullmatch(r'r[1-9][0-9]*', revision):
        raise ValueError('Invalid revision')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    baseline = json.loads(Path(baseline).read_text())['files']
    policy = json.loads((ROOT/'deployment/release_policy.json').read_text())
    version = json.loads((ROOT/'frontend/package.json').read_text())['version']+'-'+revision
    package = output/f'gca-{version}.zip'
    if package.exists(): raise ValueError('Release already exists')
    files = {}
    for rel in policy['api_files']:
        if '..' in Path(rel).parts or rel.startswith('/') or 'map' in rel.lower():
            raise ValueError('Forbidden API file')
        name = 'api/'+rel
        data = (ROOT/'backend'/rel).read_bytes()
        if digest(data) != baseline.get(name): files[name] = data
    for p in active_files(ROOT/'frontend/dist'):
        rel = p.relative_to(ROOT/'frontend/dist').as_posix()
        for prefix in ('api/backoffice_frontend/', 'public/'):
            name = prefix+rel
            data = p.read_bytes()
            # Keep an entrypoint in both targets even for an API-only release.
            if digest(data) == baseline.get(name) and rel != 'index.html': continue
            if 'map' in rel.lower():
                raise ValueError('Map asset changed: '+name)
            files[name] = data
    if not files: raise ValueError('No changes to publish')
    if any(re.search(r'Advertiser(?:Map|Portal|Login)-', n) for n in files):
        raise ValueError('Local-only advertiser chunk')
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    manifest = {'version': version, 'source_commit': source, 'migrate_core': policy['migrate_core'],
                'files': {n:digest(d) for n,d in files.items()}, 'baseline': baseline}
    with zipfile.ZipFile(package, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name,data in files.items(): archive.writestr(name, data)
        archive.writestr('manifest.json', json.dumps(manifest, indent=2))
        archive.write(ROOT/'deployment/install_backoffice_release.py', 'install.py')
        archive.write(ROOT/'deployment/backup_postgresql.py', 'backup_postgresql.py')
    package.with_suffix('.sha256').write_text(f'{digest(package.read_bytes())}  {package.name}\n')
    (output/'release.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({'package':str(package), 'files':len(files), 'source_commit':source}))


def ssh(target, code):
    account,key,_ = ACCOUNTS[target]
    result = subprocess.run(['ssh','-p','22122','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
        '-o','ConnectTimeout=20','-i',str(Path.home()/'.ssh'/key),f'{account}@{HOST}',
        (API_PYTHON if target == 'api' else 'python3')+' -'],input=code,text=True,capture_output=True)
    if result.returncode: raise RuntimeError(result.stderr or result.stdout)
    return json.loads(result.stdout.splitlines()[-1])


WORKER = r'''
import hashlib, json, os, shutil, signal, subprocess, sys, tempfile, zipfile
from pathlib import Path
root=Path(APP_ROOT).resolve(strict=True)
home=Path.home()
os.umask(0o077)
stage=home/'deploy-staging'/RELEASE
stage.mkdir(parents=True,exist_ok=True)
journal=stage/'journal.json'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
def reload_api():
    rows=[r.split() for r in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines()]
    family={int(p):int(pp) for p,pp,name in rows if name=='uwsgi'}
    masters=[p for p,pp in family.items() if pp not in family]
    assert len(masters)==1
    os.kill(masters[0],signal.SIGHUP)
def protected():
    return {str(p):sha(p) for p in [root/'project/settings.py',root.parent/'.env',root.parent/'etc/uwsgi/uwsgi.ini'] if p.is_file()}
def restore():
    if not journal.exists(): return {'restored':False,'reason':'installation not started'}
    state=json.loads(journal.read_text())
    backup=Path(state['backup']).resolve(strict=True)
    assert root.parent in backup.parents
    for rel,expected in state['expected'].items():
        p=(root/rel).resolve()
        assert root in p.parents
        assert sha(p) in (expected,state['before'][rel]), 'File changed externally: '+rel
    for rel,before in state['before'].items():
        p=root/rel
        if before is None: p.unlink(missing_ok=True)
        else:
            assert sha(backup/rel)==before
            shutil.copy2(backup/rel,p)
    if TARGET=='api': reload_api()
    return {'restored':True,'backup':str(backup),'database_restored':False}
if ACTION=='rollback':
    print(json.dumps(restore()))
    sys.exit(0)
archive=home/ARCHIVE
assert sha(archive)==SHA
with zipfile.ZipFile(archive) as z:
    for name in z.namelist():
        p=(stage/name).resolve()
        assert stage.resolve() in p.parents
    z.extractall(stage)
manifest=json.loads((stage/'manifest.json').read_text())
assert hashlib.sha256(archive.read_bytes()).hexdigest()==SHA
selected={n[len(TARGET)+1:]:v for n,v in manifest['files'].items() if n.startswith(TARGET+'/')}
assert selected
for rel,h in selected.items():
    assert sha(stage/TARGET/rel)==h
    assert root in (root/rel).resolve().parents
    assert rel not in ('project/settings.py','.env') and 'map' not in rel.lower()
for name,expected in manifest['baseline'].items():
    if name.startswith(TARGET+'/'):
        assert sha(root/name[len(TARGET)+1:])==expected, 'Host drift: '+name
for rel in list(selected):
    if TARGET+'/'+rel not in manifest['baseline']:
        destination = root/rel
        asset_prefix = 'backoffice_frontend/assets/' if TARGET == 'api' else 'assets/'
        if (rel.startswith(asset_prefix) and not destination.is_symlink()
                and sha(destination) == selected[rel]):
            # A previous release may have retained this exact immutable asset.
            # Leave it untouched, including during rollback.
            del selected[rel]
            continue
        assert not (root/rel).exists(), 'Unexpected destination: '+rel
configuration=protected()
if ACTION=='preflight':
    if TARGET=='api':
        subprocess.run([PYTHON,'manage.py','check'],cwd=root,check=True,capture_output=True)
        plan=subprocess.run([PYTHON,'manage.py','showmigrations','core','--plan'],cwd=root,check=True,capture_output=True,text=True).stdout
        assert not any(line.lstrip().startswith('[ ]') for line in plan.splitlines()), 'The host already has unapplied migrations'
    print(json.dumps({'preflight':True,'protected':configuration}))
    sys.exit(0)
assert not journal.exists(), 'Release already attempted; use a new revision'
db=None
if TARGET=='api':
    backup_code = 'import runpy,json; from pathlib import Path; m=runpy.run_path('+repr(str(stage/'backup_postgresql.py'))+'); print(json.dumps(m["backup"](Path('+repr(str(root))+'),Path('+repr(str(home/'deploy-backups'/RELEASE))+'))))'
    result=subprocess.run([PYTHON,'-c',backup_code],cwd=root,text=True,capture_output=True,check=True)
    db=json.loads(result.stdout.splitlines()[-1])
    assert db['archive_readable']
    db['sha256']=sha(Path(db['backup']))
backup=Path(tempfile.mkdtemp(prefix='gca-'+RELEASE+'-',dir=root.parent))
before={rel:sha(root/rel) for rel in selected}
for rel,previous in before.items():
    if previous:
        (backup/rel).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(root/rel,backup/rel)
state={'backup':str(backup),'before':before,'expected':selected,'database_backup':db,'protected':configuration}
journal.write_text(json.dumps(state,indent=2))
try:
    for rel in sorted(selected,key=lambda n:n.endswith('index.html')):
        target=root/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=target.parent,prefix='.gca-release-')
        with os.fdopen(fd,'wb') as stream: stream.write((stage/TARGET/rel).read_bytes())
        os.chmod(tmp,target.stat().st_mode & 0o777 if target.exists() else 0o644)
        os.replace(tmp,target)
    if TARGET=='api':
        subprocess.run([PYTHON,'manage.py','check'],cwd=root,check=True,capture_output=True)
        if manifest['migrate_core']:
            # PostgreSQL rolls back the entire release's schema batch on failure.
            migration_code = "import os,django; os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings'); django.setup(); from django.db import transaction; from django.core.management import call_command\nwith transaction.atomic():\n    call_command('migrate','core',interactive=False)\n"
            subprocess.run([PYTHON,'-c',migration_code],cwd=root,check=True,capture_output=True)
        reload_api()
    assert protected()==configuration
    assert all(sha(root/rel)==h for rel,h in selected.items())
except BaseException:
    restore()
    raise
print(json.dumps(state))
'''


def verify(expected_assets=None, entrypoint=None):
    result={}
    for path in ('/api/health/','/','/eventos/','/backoffice/','/backoffice/gestao/advertisements/novo','/backoffice/gestao/analytics','/robots.txt','/sitemap.xml'):
        request = urllib.request.Request('https://guiacomararaquara.com.br'+path, headers={'Cache-Control':'no-cache'})
        with urllib.request.urlopen(request,timeout=30) as response:
            assert response.status==200
            body = response.read()
            if path=='/api/health/': assert json.loads(body)['status']=='ok'
            if entrypoint and path in ('/', '/backoffice/'):
                assert entrypoint in body.decode(), 'Old frontend still served: '+path
            result[path]=200
    for path in ('/mapa/','/mapa/perto-de-mim/','/anunciante/','/anunciante/login','/area-do-anunciante/','/api/advertiser/portal/','/api/auth/advertiser/login/'):
        try:
            urllib.request.urlopen('https://guiacomararaquara.com.br'+path,timeout=30)
        except urllib.error.HTTPError as error:
            assert error.code==404
            result[path]=404
        else: raise ValueError('Local-only route became public: '+path)
    for name, expected in (expected_assets or {}).items():
        if not name.startswith('public/assets/'): continue
        request = urllib.request.Request('https://guiacomararaquara.com.br/'+name.removeprefix('public/'), headers={'Cache-Control':'no-cache'})
        with urllib.request.urlopen(request, timeout=30) as response:
            assert digest(response.read())==expected, 'Public asset mismatch: '+name
    if expected_assets: result['public_asset_hashes']='verified'
    return result


def deploy(package, output):
    package=Path(package).resolve()
    expected=package.with_suffix('.sha256').read_text().split()[0]
    assert digest(package.read_bytes())==expected
    with zipfile.ZipFile(package) as z:
        manifest=json.loads(z.read('manifest.json'))
        index = z.read('public/index.html').decode()
        entrypoint = re.search(r'src="(/assets/index-[^" ]+\.js)"', index).group(1)
    if os.environ.get('GITHUB_SHA'):
        assert manifest['source_commit']==os.environ['GITHUB_SHA'], 'Artifact belongs to a different source commit'
    # A retry must never reuse a successful deployment's rollback journal.
    release=manifest['version']+'-'+expected[:12]+'-'+uuid.uuid4().hex[:12]
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    def remote(target,action):
        _,_,root=ACCOUNTS[target]
        values={'APP_ROOT':root,'TARGET':target,'RELEASE':release,'ARCHIVE':package.name,'SHA':expected,'ACTION':action,'PYTHON':API_PYTHON}
        return ssh(target,''.join(f'{k}={v!r}\n' for k,v in values.items())+WORKER)
    for target,(account,key,_) in ACCOUNTS.items():
        subprocess.run(['scp','-P','22122','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-i',str(Path.home()/'.ssh'/key),str(package),f'{account}@{HOST}:{package.name}'],check=True)
        remote(target,'preflight')
    attempted=[]
    records={}
    try:
        for target in ACCOUNTS:
            attempted.append(target)
            records[target]=remote(target,'apply')
            (output/(target+'.json')).write_text(json.dumps(records[target],indent=2))
        for attempt in range(6):
            try:
                checks=verify(manifest['files'], entrypoint)
                break
            except Exception:
                if attempt==5: raise
                time.sleep(5)
        record={'version':manifest['version'],'source_commit':manifest['source_commit'],'sha256':expected,'release_id':release,'installations':records,'checks':checks}
        (output/'deployment.json').write_text(json.dumps(record,indent=2)+'\n')
        print(json.dumps({'published':manifest['version'],'checks':checks}))
    except BaseException:
        failures={}
        for target in reversed(attempted):
            try: records[target+'_rollback']=remote(target,'rollback')
            except Exception as error: failures[target]=str(error)
        (output/'failure.json').write_text(json.dumps({'records':records,'rollback_failures':failures},indent=2))
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('build'); p.add_argument('--baseline',required=True); p.add_argument('--output',required=True); p.add_argument('--revision',required=True)
    p=sub.add_parser('deploy'); p.add_argument('--package',required=True); p.add_argument('--output',required=True)
    args=parser.parse_args()
    if args.command=='build': build(args.baseline,args.output,args.revision)
    else: deploy(args.package,args.output)
