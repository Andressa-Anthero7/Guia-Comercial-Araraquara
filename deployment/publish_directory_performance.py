"""Publish only the public-directory query optimization with rollback backup."""
import base64
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
models = (ROOT / "backend/core/models.py").read_text(encoding="utf-8")
views = (ROOT / "backend/core/views.py").read_text(encoding="utf-8")
model_block = models[models.index("    @property\n    def average_rating"):models.index("\n    def save(self", models.index("    @property\n    def average_rating"))]
old_model_block = '''    @property
    def average_rating(self):
        approved_reviews = self.reviews.filter(is_approved=True)
        if not approved_reviews.exists():
            return 0
        total = sum(review.rating for review in approved_reviews)
        return round(total / approved_reviews.count(), 1)

    @property
    def reviews_count(self):
        return self.reviews.filter(is_approved=True).count()'''
old_query = '''            .prefetch_related("tags", "images")'''
new_query = '''            .prefetch_related(
                "tags",
                "images",
                Prefetch(
                    "reviews",
                    queryset=Review.objects.filter(is_approved=True),
                    to_attr="_approved_reviews",
                ),
                Prefetch(
                    "subscriptions",
                    queryset=AdvertisingSubscription.objects.select_related("plan", "advertiser").order_by("-start_date", "-pk"),
                    to_attr="_benefit_subscriptions",
                ),
            )'''
assert model_block in models
assert new_query in views

remote = r'''
import hashlib, json, os, shlex, signal, subprocess, sys, tempfile
from pathlib import Path
root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
assert Path.home().name == 'gca-backend'
envfile = root.parent / '.env'
for line in envfile.read_text().splitlines():
    key, sep, value = line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts = shlex.split(value, comments=True)
        if parts: os.environ[key.strip()] = parts[0]
models_path, views_path = root/'core/models.py', root/'core/views.py'
original_models, original_views = models_path.read_bytes(), views_path.read_bytes()
models_text, views_text = original_models.decode(), original_views.decode()
old_model = OLD_MODEL.decode()
new_model = NEW_MODEL.decode()
assert models_text.count(old_model) == 1, 'Production model source changed; stopped safely.'
assert views_text.count(OLD_QUERY) == 1, 'Production view source changed; stopped safely.'
updated_models = models_text.replace(old_model, new_model, 1).encode()
updated_views = views_text.replace(OLD_QUERY, NEW_QUERY, 1).encode()
compile(updated_models, str(models_path), 'exec'); compile(updated_views, str(views_path), 'exec')
protected = {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py', envfile, root.parent/'etc/uwsgi/uwsgi.ini']}
backup = Path(tempfile.mkdtemp(prefix='directory-performance-', dir=Path.home()))
(backup/'core/models.py').parent.mkdir(parents=True)
(backup/'core/models.py').write_bytes(original_models); (backup/'core/views.py').write_bytes(original_views)
def replace(path, data):
    fd, name = tempfile.mkstemp(prefix='.gca-api-', dir=path.parent)
    with os.fdopen(fd, 'wb') as stream: stream.write(data)
    os.chmod(name, 0o644); os.replace(name, path)
try:
    replace(models_path, updated_models); replace(views_path, updated_views)
    check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == digest for p,digest in protected.items())
    family = {}
    for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi': family[int(pid)] = int(parent)
    masters = [pid for pid,parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    replace(models_path, original_models); replace(views_path, original_views)
    raise
record = {'backup':str(backup), 'files':['core/models.py','core/views.py'], 'check':check.stdout.strip(), 'protected_configuration_unchanged':True, 'migrations':False}
(backup/'installation.json').write_text(json.dumps(record,indent=2)); print(json.dumps(record))
'''
payload = (
    "OLD_MODEL = " + repr(old_model_block.encode()) + "\n"
    + "NEW_MODEL = " + repr(model_block.encode()) + "\n"
    + "OLD_QUERY = " + repr(old_query) + "\n"
    + "NEW_QUERY = " + repr(new_query) + "\n"
    + remote
)
result = subprocess.run(
    ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(Path.home()/".ssh/cloudez_gca_backend"),
     "gca-backend@ip-45-79-2-160.cloudezapp.io", "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -"],
    input=payload, text=True, encoding="utf-8", capture_output=True,
)
if result.returncode:
    raise RuntimeError(result.stderr.strip() or f"Remote publish failed ({result.returncode}).")
record = json.loads(result.stdout)
output = ROOT / "output/directory-performance-2026-11-26"
output.mkdir(parents=True, exist_ok=True)
(output/"api-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
print(json.dumps(record))
