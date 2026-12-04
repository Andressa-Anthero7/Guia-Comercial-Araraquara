"""Publish a compact dashboard summary and remove notification read N+1 queries."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
HOST = "ip-45-79-2-160.cloudezapp.io"
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"

REMOTE = r"""
import hashlib, json, os, shlex, signal, subprocess, sys, tempfile, time
from pathlib import Path

DRY_RUN = False
root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
assert Path.home().name == 'gca-backend'
os.chdir(root)
sys.path.insert(0, str(root))
envfile = root.parent/'.env'
for line in envfile.read_text().splitlines():
    key, sep, value = line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts = shlex.split(value, comments=True)
        if parts: os.environ[key.strip()] = parts[0]
for line in (root.parent/'etc/uwsgi/uwsgi.ini').read_text().splitlines():
    name, sep, value = line.strip().partition('=')
    if sep and name.strip() == 'env':
        key, sep, content = value.strip().partition('=')
        if sep: os.environ[key] = content.strip()

relative = ['core/views.py', 'core/urls.py', 'core/serializers.py']
paths = {name: root/name for name in relative}
original = {name: path.read_bytes() for name, path in paths.items()}
line_endings = {name: '\r\n' if b'\r\n' in data else '\n' for name, data in original.items()}
texts = {name: data.decode('utf-8').replace('\r\n', '\n') for name, data in original.items()}

views = texts['core/views.py']
old_import = 'from django.contrib.auth import authenticate, login, logout\n'
new_import = 'from django.contrib.auth import authenticate, get_user_model, login, logout\n'
assert views.count(old_import) == 1, 'Unexpected auth import baseline in core/views.py.'
views = views.replace(old_import, new_import, 1)
old_models = 'from django.db.models import Case, F, IntegerField, Prefetch, Q, Sum, When\n'
new_models = 'from django.db.models import Case, Count, DecimalField, ExpressionWrapper, F, IntegerField, Prefetch, Q, Sum, When\n'
assert views.count(old_models) == 1, 'Unexpected aggregate import baseline in core/views.py.'
views = views.replace(old_models, new_models, 1)
marker = '@api_view(["GET"])\ndef backoffice_analytics(request):'
assert views.count(marker) == 1 and 'def backoffice_dashboard_summary(request):' not in views
summary = '''@api_view(["GET"])
def backoffice_dashboard_summary(request):
    # Return only the aggregate values needed by the staff dashboard.
    if not request.user.is_authenticated or not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)

    today = timezone.localdate()
    business_counts = Business.objects.aggregate(
        total_businesses=Count("pk"),
        paid_businesses=Count("pk", filter=Q(plan_type=Business.PlanType.PAID)),
        pending_businesses=Count("pk", filter=Q(status=Business.Status.PENDING)),
    )
    overdue_filter = Q(status=Invoice.Status.OVERDUE) | Q(
        status=Invoice.Status.OPEN, due_date__lt=today
    )
    invoice_total = ExpressionWrapper(
        F("amount") - F("discount") + F("late_fee"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )
    invoice_counts = Invoice.objects.filter(
        status__in=[Invoice.Status.OPEN, Invoice.Status.OVERDUE]
    ).aggregate(
        open_count=Count("pk"),
        open_amount=Sum(invoice_total),
        overdue_count=Count("pk", filter=overdue_filter),
        overdue_amount=Sum(invoice_total, filter=overdue_filter),
    )
    return Response({
        **business_counts,
        "published_businesses": public_businesses().count(),
        "pending_reviews": Review.objects.filter(is_approved=False).count(),
        "ads_in_review": Advertisement.objects.filter(status=Advertisement.Status.REVIEW).count(),
        "open_count": invoice_counts["open_count"],
        "open_amount": invoice_counts["open_amount"] or 0,
        "overdue_count": invoice_counts["overdue_count"],
        "overdue_amount": invoice_counts["overdue_amount"] or 0,
    })


'''
views = views.replace(marker, summary + marker, 1)
old_notifications = '        ).prefetch_related("read_by")'
new_notifications = '''        ).prefetch_related(Prefetch(
            "read_by",
            queryset=get_user_model().objects.filter(pk=self.request.user.pk),
            to_attr="_read_by_current_user",
        ))'''
assert views.count(old_notifications) == 1, 'Unexpected notification queryset baseline in core/views.py.'
views = views.replace(old_notifications, new_notifications, 1)
texts['core/views.py'] = views

urls = texts['core/urls.py']
assert urls.count('    finance_summary,\n') == 1
urls = urls.replace('    finance_summary,\n', '    finance_summary,\n    backoffice_dashboard_summary,\n', 1)
route = '    path("backoffice/finance-summary/", finance_summary, name="finance-summary"),\n'
assert urls.count(route) == 1 and 'backoffice/dashboard-summary/' not in urls
urls = urls.replace(route, route + '    path("backoffice/dashboard-summary/", backoffice_dashboard_summary, name="backoffice-dashboard-summary"),\n', 1)
texts['core/urls.py'] = urls

serializers = texts['core/serializers.py']
old_read_method = '''    def get_is_read(self, obj):
        user = self.context["request"].user
        return obj.read_by.filter(pk=user.pk).exists()'''
new_read_method = '''    def get_is_read(self, obj):
        prefetched = getattr(obj, "_read_by_current_user", None)
        if prefetched is not None:
            return bool(prefetched)
        user = self.context["request"].user
        return obj.read_by.filter(pk=user.pk).exists()'''
assert serializers.count(old_read_method) == 1
serializers = serializers.replace(old_read_method, new_read_method, 1)
texts['core/serializers.py'] = serializers

updated = {name: text.replace('\n', line_endings[name]).encode('utf-8') for name, text in texts.items()}
for name, data in updated.items(): compile(data.decode('utf-8'), str(paths[name]), 'exec')
protected_paths = [root/'project/settings.py', envfile, root.parent/'etc/uwsgi/uwsgi.ini']
protected = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in protected_paths}
if DRY_RUN:
    print(json.dumps({'dry_run': True, 'files': relative, 'migrations': False, 'configuration_unchanged': True}))
    raise SystemExit(0)

backup = Path(tempfile.mkdtemp(prefix='backoffice-summary-', dir=Path.home()))
for name, data in original.items():
    saved = backup/name
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_bytes(data)

def replace(path, data):
    fd, temporary = tempfile.mkstemp(prefix='.gca-backoffice-summary-', dir=path.parent)
    with os.fdopen(fd, 'wb') as stream: stream.write(data)
    os.chmod(temporary, 0o644)
    os.replace(temporary, path)

changed = []
try:
    for name, data in updated.items():
        replace(paths[name], data)
        changed.append(name)
    check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    migrations = subprocess.run([sys.executable, 'manage.py', 'makemigrations', '--check', '--dry-run'], cwd=root, capture_output=True, text=True)
    assert migrations.returncode == 0, migrations.stderr
    assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest for path, digest in protected.items())

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'project.settings')
    import django
    django.setup()
    from django.contrib.auth import get_user_model
    from django.db import connection
    from django.test.utils import CaptureQueriesContext
    from rest_framework.test import APIClient
    user = get_user_model().objects.filter(is_active=True, is_staff=True).order_by('pk').first()
    assert user is not None, 'No active staff account available for safe endpoint validation.'
    client = APIClient()
    client.force_authenticate(user=user)
    measured = {}
    for path in ('/api/backoffice/dashboard-summary/', '/api/backoffice/notifications/'):
        started = time.perf_counter()
        with CaptureQueriesContext(connection) as queries:
            response = client.get(path, HTTP_HOST='guiacomararaquara.com.br', secure=True)
        measured[path] = {'status': response.status_code, 'bytes': len(response.content), 'queries': len(queries), 'ms': round((time.perf_counter()-started)*1000, 1)}
        assert response.status_code == 200, response.content[:500]
        if path.endswith('dashboard-summary/'):
            expected = {'total_businesses', 'published_businesses', 'paid_businesses', 'pending_businesses', 'pending_reviews', 'ads_in_review', 'open_amount', 'open_count', 'overdue_amount', 'overdue_count'}
            assert set(response.data) == expected, response.data.keys()
            assert len(response.content) < 5000, 'Dashboard summary unexpectedly large.'
        else:
            assert len(queries) <= 6, 'Notification query count remains high: ' + str(len(queries))
    assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest for path, digest in protected.items())
    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi': family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    for name in reversed(changed): replace(paths[name], original[name])
    raise

record = {'backup': str(backup), 'files': relative, 'check': check.stdout.strip(),
          'migrations': migrations.stdout.strip(), 'configuration_unchanged': True,
          'endpoint_validation': measured, 'restart': 'uWSGI master received SIGHUP'}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
"""


def main(dry_run=False):
    remote = REMOTE.replace('DRY_RUN = False', 'DRY_RUN = True', 1) if dry_run else REMOTE
    command = [
        'ssh', '-p', '22122', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
        '-i', str(Path.home()/'.ssh/cloudez_gca_backend'),
        f'gca-backend@{HOST}', f'{API_PYTHON} -',
    ]
    result = subprocess.run(command, input=remote, text=True, encoding='utf-8', capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f'Backoffice summary publish failed ({result.returncode}).')
    record = json.loads(result.stdout)
    if not dry_run:
        output = ROOT/'output/backoffice-audit-2026-12-03'
        output.mkdir(parents=True, exist_ok=True)
        (output/'backend-deployment.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    print(json.dumps(record))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    main(parser.parse_args().dry_run)
