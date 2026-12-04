"""Apply the privacy-review backend changes without replacing unrelated API code."""
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
HOST = "ip-45-79-2-160.cloudezapp.io"
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"

REMOTE = r'''
import hashlib, json, os, re, shlex, signal, subprocess, sys, tempfile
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

relative_files = [
    'core/business_audience.py',
    'core/guide_analytics.py',
    'core/metrics.py',
    'core/views.py',
    'core/templates/core/guide_report.html',
]
original = {name: (root/name).read_bytes() for name in relative_files}
texts = {name: data.decode('utf-8') for name, data in original.items()}

def replace_once(text, pattern, replacement, label, flags=0):
    updated, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    assert count == 1, 'Expected one match for ' + label
    return updated

audience = texts['core/business_audience.py']
audience = replace_once(
    audience,
    r'@api_view\(\["POST"\]\)\r?\n@throttle_classes\(\[MetricThrottle\]\)\r?\ndef submit\(request, business_ref\):[\s\S]*?(?=\r?\n\r?\ndef _period)',
    '@api_view(["POST"])\n@throttle_classes([MetricThrottle])\ndef submit(request, business_ref):\n'
    '    """The public audience questionnaire is suspended during privacy review."""\n'
    '    _cleanup(timezone.localdate())\n'
    '    return Response({"detail": "Pesquisa de publico desativada durante revisao de privacidade."}, status=status.HTTP_410_GONE)\n',
    'audience submission handler',
)
audience = replace_once(
    audience,
    r'@api_view\(\["GET"\]\)\r?\ndef advertiser_report\(request\):[\s\S]*\Z',
    '@api_view(["GET"])\n'
    'def advertiser_report(request):\n'
    '    """Hide audience survey data while collection is suspended."""\n'
    '    if not request.user.is_authenticated:\n'
    '        return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)\n'
    '    advertiser = Advertiser.objects.filter(user=request.user, status=Advertiser.Status.ACTIVE).first()\n'
    '    if advertiser is None:\n'
    '        return Response({"detail": "No active advertiser profile is linked to this user."}, status=status.HTTP_404_NOT_FOUND)\n'
    '    start, end, error = _period(request)\n'
    '    if error:\n'
    '        return error\n'
    '    business_id = request.query_params.get("business_id")\n'
    '    if business_id:\n'
    '        if not business_id.isdecimal():\n'
    '            return Response({"detail": "Invalid business."}, status=status.HTTP_400_BAD_REQUEST)\n'
    '        if not advertiser.businesses.filter(pk=int(business_id)).exists():\n'
    '            return Response({"detail": "Business does not belong to this advertiser."}, status=status.HTTP_404_NOT_FOUND)\n'
    '    _cleanup(timezone.localdate())\n'
    '    response = Response({"start": start.isoformat(), "end": end.isoformat(), '
    '"groups": {field: [] for field in ("region", "profile", "age", "gender", "device", "source")}, "has_data": False})\n'
    '    response["Cache-Control"] = "private, no-store"\n'
    '    return response\n',
    'advertiser report handler',
)
texts['core/business_audience.py'] = audience

guide = texts['core/guide_analytics.py']
for field in ('region', 'profile', 'age'):
    guide = replace_once(guide, rf'(?m)^\s*"{field}":.*\r?\n', '', 'guide report ' + field + ' dimension')
guide = replace_once(
    guide,
    r'    if not isinstance\(data, dict\):\r?\n        return Response\(status=400\)\r?\n',
    '    if not isinstance(data, dict):\n        return Response(status=400)\n'
    '    if any(field in data for field in ("region", "profile", "age")):\n'
    '        return Response({"detail": "Pesquisa de perfil desativada."}, status=410)\n',
    'guide survey rejection',
)
guide = replace_once(
    guide,
    r'\r?\n    for field in \("region", "profile", "age"\):\r?\n        if field in data:\r?\n            updates\[field\] = data\[field\]\r?\n',
    '\n',
    'guide demographic write removal',
)
guide = replace_once(
    guide,
    r'        groups\.append\(\(title, \[\(label, counts\.get\(key, 0\)\) for key, label in labels\.items\(\)\]\r?\n\s+\+ \(\[\(".*?", counts\.get\("", 0\)\)\] if field in \("region", "profile", "age"\) else \[\]\)\)\)',
    '        groups.append((title, [(label, counts.get(key, 0)) for key, label in labels.items()]))',
    'guide demographic report removal',
)
guide = replace_once(
    guide,
    r'    if not session\.get\("gca_cookie_consent", \{\}\)\.get\("analytics"\) or not session\.session_key:',
    '    consent = session.get("gca_cookie_consent", {})\n'
    '    if consent.get("version") != 2 or not consent.get("analytics") or not session.session_key:',
    'guide consent version guard',
)
texts['core/guide_analytics.py'] = guide

metrics = texts['core/metrics.py']
metrics = replace_once(
    metrics,
    r'    if not request\.session\.get\("gca_cookie_consent", \{\}\)\.get\("analytics"\):',
    '    consent = request.session.get("gca_cookie_consent", {})\n'
    '    if consent.get("version") != 2 or not consent.get("analytics"):',
    'metric consent version guard',
)
texts['core/metrics.py'] = metrics

views = texts['core/views.py']
views = replace_once(
    views,
    r'consent = \{"version": 1, "analytics": analytics, "marketing": marketing\}',
    'consent = {"version": 2, "analytics": analytics, "marketing": marketing}',
    'cookie consent version',
)
views = replace_once(
    views,
    r'        if not request\.session\.get\("gca_cookie_consent", \{\}\)\.get\("analytics"\):',
    '        consent = request.session.get("gca_cookie_consent", {})\n'
    '        if consent.get("version") != 2 or not consent.get("analytics"):',
    'first metrics consent guard',
)
views = replace_once(
    views,
    r'        if not request\.session\.get\("gca_cookie_consent", \{\}\)\.get\("analytics"\):',
    '        consent = request.session.get("gca_cookie_consent", {})\n'
    '        if consent.get("version") != 2 or not consent.get("analytics"):',
    'second metrics consent guard',
)
texts['core/views.py'] = views

report = texts['core/templates/core/guide_report.html']
report = replace_once(
    report,
    r'<small>Localidade, motivo e idade[\s\S]*?</small>',
    '<small>Pesquisa de perfil suspensa durante revisao de privacidade. O relatorio exibe apenas visitas, dispositivo, origem e interacoes agregadas.</small>',
    'privacy report note',
)
texts['core/templates/core/guide_report.html'] = report

for name, text in texts.items():
    if name.endswith('.py'):
        compile(text.removeprefix('\ufeff'), name, 'exec')
if DRY_RUN:
    print(json.dumps({'mode': 'dry-run', 'files': list(texts)}))
    raise SystemExit(0)

protected_paths = [root/'project/settings.py', envfile, root.parent/'etc/uwsgi/uwsgi.ini']
protected = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in protected_paths}
backup = Path(tempfile.mkdtemp(prefix='privacy-review-', dir=Path.home()))
for name, data in original.items():
    saved = backup/name
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_bytes(data)

def replace(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.gca-privacy-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream: stream.write(data)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)

changed = []
try:
    for name, text in texts.items():
        target = root/name
        replace(target, text.encode('utf-8'))
        changed.append(name)
    check = subprocess.run([sys.executable, 'manage.py', 'check'], cwd=root, capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    plan = subprocess.run([sys.executable, 'manage.py', 'makemigrations', '--check', '--dry-run'], cwd=root, capture_output=True, text=True)
    assert plan.returncode == 0, plan.stderr
    assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest for path, digest in protected.items()), 'Protected configuration changed.'
    family = {}
    for line in subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True).splitlines():
        pid, parent, name = line.split()
        if name == 'uwsgi': family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, 'Could not identify unique uWSGI master.'
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    for name in reversed(changed):
        replace(root/name, original[name])
    raise

record = {
    'backup': str(backup), 'files': list(texts),
    'check': check.stdout.strip(), 'migration_check': plan.stdout.strip(),
    'protected_configuration_unchanged': True, 'database_migrations': False,
    'survey_submissions': 'HTTP 410', 'survey_reports': 'empty',
}
(backup/'installation.json').write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''


def main(dry_run=False):
    command = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(Path.home()/".ssh/cloudez_gca_backend"),
        f"gca-backend@{HOST}", f"{API_PYTHON} -",
    ]
    remote = REMOTE.replace("DRY_RUN = False", "DRY_RUN = True", 1) if dry_run else REMOTE
    result = subprocess.run(command, input=remote, text=True, encoding="utf-8", capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"Privacy review backend publish failed ({result.returncode}).")
    record = json.loads(result.stdout)
    if dry_run:
        print(json.dumps(record))
        return
    output = ROOT/"output/privacy-review-2026-12-03"
    output.mkdir(parents=True, exist_ok=True)
    (output/"backend-deployment.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record))


if __name__ == "__main__":
    main()
