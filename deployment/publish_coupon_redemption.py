"""Atomic API publication with an additive migration and a private database backup."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile
from publish_frontend import ROOT, REMOTE

OUTPUT = ROOT / "output/backoffice-v2/coupon-redemption"
FILES = ["core/models.py", "core/urls.py", "core/serializers.py", "core/views.py",
         "core/coupon_redemption.py", "core/migrations/0019_couponvoucher.py"]

PREFLIGHT = r'''
import signal, sqlite3, subprocess, sys, shlex
for name, expected in BASELINE.items():
    target = root/name
    if expected is None:
        assert not target.exists(), 'Unexpected file: '+name
    else:
        assert hashlib.sha256(target.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==expected, 'Source diverged: '+name
protected = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py', root.parent/'.env', root.parent/'etc/uwsgi/uwsgi.ini']}
for line in (root.parent/'.env').read_text().splitlines():
    key,sep,value=line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts=shlex.split(value,comments=True)
        if parts: os.environ[key.strip()]=parts[0]
for line in (root.parent/'etc/uwsgi/uwsgi.ini').read_text().splitlines():
    key,sep,value=line.strip().partition('=')
    if sep and key.strip()=='env':
        name,_,content=value.strip().partition('=')
        os.environ[name]=content.strip()
os.chdir(root)
sys.path.insert(0, str(root))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
import django
django.setup()
from django.conf import settings
database_engine = settings.DATABASES['default']['ENGINE']
assert database_engine in {'django.db.backends.sqlite3', 'django.db.backends.postgresql'}
if database_engine == 'django.db.backends.sqlite3':
    assert Path(settings.DATABASES['default']['NAME']).resolve()==(root/'db.sqlite3').resolve()
family={}
for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
    pid,parent,name=line.split()
    if name=='uwsgi': family[int(pid)]=int(parent)
masters=[pid for pid,parent in family.items() if parent not in family]
assert len(masters)==1
'''


def main(output=None, files=None, migration_target="0019"):
    output = Path(output) if output else OUTPUT
    files = files if files is not None else FILES
    baseline = json.loads((output / "baseline.json").read_text())
    for name in files:
        baseline.setdefault(name, None)
    archive = output / "coupon-api.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
        for name in files:
            package.write(ROOT / "backend" / name, name)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    remote_name = "coupon-api-" + digest[:12] + ".zip"
    destination = "gca-backend@ip-45-79-2-160.cloudezapp.io"
    options = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(Path.home()/".ssh/cloudez_gca_backend")]
    code = REMOTE.replace("if home.name == 'gca-backend':\n    root = root / 'backoffice_frontend'", "assert home.name == 'gca-backend'")
    code = code.replace("archive = home / ARCHIVE", PREFLIGHT + "\narchive = home / ARCHIVE")
    code = code.replace("previous, entries, changed = {}, [], []", """if database_engine == 'django.db.backends.postgresql':
    import importlib.util
    spec = importlib.util.spec_from_file_location('gca_pg_backup', home/'operations/backup_postgresql.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    database_backup = module.backup(root, backup)['backup']
else:
    with sqlite3.connect(str(root/'db.sqlite3')) as source, sqlite3.connect(str(backup/'database.sqlite3')) as saved:
        source.backup(saved)
    (backup/'database.sqlite3').chmod(0o600)
    database_backup = str(backup/'database.sqlite3')
previous, entries, changed = {}, [], []""")
    code = code.replace("content = package.read(name)", "content = package.read(name)\n        if name.endswith('.py'): compile(content, name, 'exec')")
    code = code.replace("    except Exception:", """        migration = subprocess.run([sys.executable, 'manage.py', 'migrate', 'core', '0019', '--noinput'], cwd=root, text=True, capture_output=True)
        assert migration.returncode==0, migration.stderr
        check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root, text=True, capture_output=True)
        assert check.returncode==0, check.stderr
    except Exception:""")
    code = code.replace("    print(json.dumps(record))", """    record['database_backup'] = database_backup
    record['migration'] = migration.stdout.strip()
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==d for p,d in protected.items())
    os.kill(masters[0],signal.SIGHUP)
    print(json.dumps(record))""")
    code = code.replace("'core', '0019', '--noinput'", "'core', " + repr(migration_target) + ", '--noinput'")
    subprocess.run(["scp", *options, str(archive), destination+":"+remote_name], check=True)
    header = "ARCHIVE = " + repr(remote_name) + "\nDIGEST = " + repr(digest) + "\nBASELINE = " + repr(baseline) + "\n"
    python = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"
    result = subprocess.run(["ssh", *options, destination, python+" -"], input=header+code, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr)
    record = json.loads(result.stdout)
    (output / "api-deployment.json").write_text(json.dumps(record, indent=2))
    print(json.dumps(record))


if __name__ == "__main__":
    main()
