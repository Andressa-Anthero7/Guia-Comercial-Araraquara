"""Publish targeted advertiser analytics and audience collection updates with rollback."""
import hashlib
import json
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output/advertiser-desktop-fit"
MODULE = ROOT / "output/advertiser-crm/report_module.js"
MODULE_BUILDER = ROOT / "output/advertiser-crm/compile_chart.cjs"
CHART_CSS = ROOT / "frontend/src/components/TrendChart.css"
AUDIENCE_SCRIPT = ROOT / "frontend/public/assets/guide-audience-v1.js"
COUPONS_SCRIPT = ROOT / "frontend/public/assets/advertiser-coupons-coming-soon-v1.js"
EVENTS_CSS = ROOT / "frontend/public/assets/events-professional-v1.css"
COUPONS_CSS = ROOT / "frontend/public/assets/advertiser-coupons-coming-soon-v1.css"
EVENTS_LOCK_SCRIPT = ROOT / "frontend/public/assets/events-coming-soon-v1.js"
EVENTS_LOCK_CSS = ROOT / "frontend/public/assets/events-coming-soon-v1.css"
HOMEPAGE_FOLD_CSS = ROOT / "frontend/public/assets/homepage-first-fold-v1.css"

REMOTE_BACKEND = r"""
import hashlib, json, os, shlex, signal, subprocess, sys, tempfile
from pathlib import Path

assert Path.home().name == "gca-backend"
root = Path("/srv/gca-backend.2d4f02a0.configr.cloud/www")
paths = {name: root / name for name in ["core/metrics.py", "core/views.py", "core/urls.py"]}
envfile = root.parent / ".env"
originals = {name: path.read_bytes() for name, path in paths.items()}
sources = {name: content.decode("utf-8") for name, content in originals.items()}
old_metrics = '''def advertiser_metrics(businesses):
    end = timezone.localdate()
    start = end - timedelta(days=29)
    metrics = BusinessDailyMetric.objects.filter(business__in=businesses, day__range=(start, end))
    totals = list(metrics.values("business_id", "business__name", "event").annotate(count=Sum("count"))
                  .order_by("business_id", "event"))
    daily = list(metrics.values("day", "business_id", "business__name", "event").annotate(count=Sum("count"))
                 .order_by("day", "business_id", "event"))
    return {"start": start.isoformat(), "end": end.isoformat(), "totals": totals, "daily": daily}'''
new_metrics = '''def advertiser_metrics(businesses, start=None, end=None):
    end = end or timezone.localdate()
    start = start or end - timedelta(days=29)
    metrics = BusinessDailyMetric.objects.filter(business__in=businesses, day__range=(start, end))
    totals = list(metrics.values("business_id", "business__name", "event").annotate(count=Sum("count"))
                  .order_by("business_id", "event"))
    daily = list(metrics.values("day", "business_id", "business__name", "event").annotate(count=Sum("count"))
                 .order_by("day", "business_id", "event"))
    return {"start": start.isoformat(), "end": end.isoformat(), "totals": totals, "daily": daily}'''
assert sources["core/metrics.py"].count(old_metrics) == 1, "Production advertiser metrics function changed; review before applying."
sources["core/metrics.py"] = sources["core/metrics.py"].replace(old_metrics, new_metrics, 1)

view_anchor = '\n\n@api_view(["PATCH"])\ndef advertiser_profile(request):'
view_function = '''

@api_view(["GET"])
def advertiser_analytics(request):
    # Return date-filtered analytics for the authenticated advertiser.
    if not request.user.is_authenticated:
        return Response({"detail": "Autenticacao necessaria."}, status=status.HTTP_401_UNAUTHORIZED)
    advertiser = active_advertiser_for(request)
    if not advertiser:
        return Response({"detail": "Nenhum perfil de anunciante vinculado a este usuario."}, status=status.HTTP_404_NOT_FOUND)
    start_value = request.query_params.get("start")
    end_value = request.query_params.get("end")
    if bool(start_value) != bool(end_value):
        return Response({"detail": "Informe as datas inicial e final."}, status=status.HTTP_400_BAD_REQUEST)
    if start_value and end_value:
        try:
            start = date.fromisoformat(start_value)
            end = date.fromisoformat(end_value)
        except ValueError:
            return Response({"detail": "Informe datas válidas no formato AAAA-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        if start.isoformat() != start_value or end.isoformat() != end_value:
            return Response({"detail": "Informe datas válidas no formato AAAA-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        today = timezone.localdate()
        if start > end:
            return Response({"detail": "A data inicial deve ser anterior à data final."}, status=status.HTTP_400_BAD_REQUEST)
        if end > today:
            return Response({"detail": "A data final não pode ser futura."}, status=status.HTTP_400_BAD_REQUEST)
        if (end - start).days > 365:
            return Response({"detail": "O período máximo é de 366 dias."}, status=status.HTTP_400_BAD_REQUEST)
    else:
        end = timezone.localdate()
        start = end - timedelta(days=29)
    return Response(advertiser_metrics(advertiser.businesses.all(), start=start, end=end))
'''
assert sources["core/views.py"].count(view_anchor) == 1 and "def advertiser_analytics(" not in sources["core/views.py"]
sources["core/views.py"] = sources["core/views.py"].replace(view_anchor, view_function + view_anchor, 1)
import_anchor = "    advertiser_portal,\n"
route_anchor = '    path("advertiser/portal/", advertiser_portal, name="advertiser-portal"),\n'
assert sources["core/urls.py"].count(import_anchor) == 1 and sources["core/urls.py"].count(route_anchor) == 1
sources["core/urls.py"] = sources["core/urls.py"].replace(import_anchor, import_anchor + "    advertiser_analytics,\n", 1)
sources["core/urls.py"] = sources["core/urls.py"].replace(route_anchor, route_anchor + '    path("advertiser/analytics/", advertiser_analytics, name="advertiser-analytics"),\n', 1)
updated = {name: content.encode("utf-8") for name, content in sources.items()}
for name, content in updated.items():
    compile(content.decode("utf-8"), str(paths[name]), "exec")
backup = Path(tempfile.mkdtemp(prefix="advertiser-chart-", dir=Path.home()))
for name, content in originals.items():
    saved = backup / name
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_bytes(content)

for line in envfile.read_text().splitlines():
    key, sep, value = line.strip().removeprefix("export ").partition("=")
    if sep and key and not key.startswith("#"):
        parts = shlex.split(value, comments=True)
        if parts:
            os.environ[key.strip()] = parts[0]

protected = [root / "project/settings.py", envfile, root.parent / "etc/uwsgi/uwsgi.ini"]
protected_hashes = {str(item): hashlib.sha256(item.read_bytes()).hexdigest() for item in protected}
changed = []
try:
    for name, content in updated.items():
        path = paths[name]
        mode = path.stat().st_mode & 0o777
        temporary = path.with_name("." + path.name + ".advertiser-chart.tmp")
        temporary.write_bytes(content)
        temporary.chmod(mode)
        os.replace(temporary, path)
        changed.append(name)
    check = subprocess.run([sys.executable, "manage.py", "check"], cwd=root,
                           capture_output=True, text=True)
    assert check.returncode == 0, check.stderr
    assert all(hashlib.sha256(Path(item).read_bytes()).hexdigest() == digest
               for item, digest in protected_hashes.items()), "Protected hosting configuration changed."
    family = {}
    for line in subprocess.check_output(["ps", "-u", str(os.getuid()), "-o", "pid=,ppid=,comm="], text=True).splitlines():
        pid, parent, name = line.split()
        if name == "uwsgi":
            family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1, "Could not identify a unique uWSGI master."
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    for name in reversed(changed):
        path = paths[name]
        temporary = path.with_name("." + path.name + ".advertiser-chart.tmp")
        temporary.write_bytes(originals[name])
        temporary.chmod(path.stat().st_mode & 0o777)
        os.replace(temporary, path)
    raise

record = {"backup": str(backup), "files": list(updated),
          "previous_sha256": {name: hashlib.sha256(originals[name]).hexdigest() for name in updated},
          "installed_sha256": {name: hashlib.sha256(updated[name]).hexdigest() for name in updated},
          "check": check.stdout.strip(), "protected_configuration_unchanged": True,
          "migrations": False}
(backup / "installation.json").write_text(json.dumps(record, indent=2))
print(json.dumps(record))
"""

REMOTE_FRONTEND = r'''
import hashlib, json, re, tempfile, time, zipfile
from pathlib import Path

home = Path.home()
assert home.name in ("app33", "gca-backend")
root = Path("/srv/" + home.name + ".2d4f02a0.configr.cloud/www")
if home.name == "gca-backend":
    root = root / "backoffice_frontend"
html = (root / "index.html").read_text(encoding="utf-8")
match = re.search(r'<script type="importmap">(.*?)</script>', html, re.S)
assert match, "Production import map not found."
imports = json.loads(match.group(1))["imports"]
keys = [key for key, value in imports.items()
        if key.startswith("/assets/AdvertiserPortal-") and any(marker in value for marker in ("AdvertiserPortal-report-", "AdvertiserPortal-chart-"))]
assert len(keys) == 1, "Expected one current advertiser portal analytics bundle."
key = keys[0]
old_asset = imports[key].lstrip("/")
old_path = root / old_asset
old_js = old_path.read_text(encoding="utf-8")
marker = "const gcaAdvertiserReport="
assert old_js.count(marker) == 1 and old_js.rstrip().endswith("})();"), "Chart insertion point changed."
bundle = old_js[:old_js.index(marker)] + module_source
bundle_name = "assets/AdvertiserPortal-chart-" + hashlib.sha256(bundle.encode()).hexdigest()[:12] + ".js"
css_name = "assets/advertiser-analytics-chart-" + hashlib.sha256(chart_css.encode()).hexdigest()[:12] + ".css"
imports[key] = "/" + bundle_name
html = html[:match.start(1)] + json.dumps({"imports": imports}, separators=(",", ":")) + html[match.end(1):]
link = '<link rel="stylesheet" href="/' + css_name + '" />'
if link not in html:
    assert html.lower().count("</head>") == 1, "Could not locate the document head."
    html = re.sub(r"</head>", link + "</head>", html, count=1, flags=re.I)
events_link = '<link rel="stylesheet" href="/assets/events-professional-v1.css" />'
if events_link not in html:
    html = re.sub(r"</head>", events_link + "</head>", html, count=1, flags=re.I)
coupons_css_link = '<link rel="stylesheet" href="/assets/advertiser-coupons-coming-soon-v1.css" />'
if coupons_css_link not in html:
    html = re.sub(r"</head>", coupons_css_link + "</head>", html, count=1, flags=re.I)
events_lock_css_link = '<link rel="stylesheet" href="/assets/events-coming-soon-v1.css" />'
if events_lock_css_link not in html:
    html = re.sub(r"</head>", events_lock_css_link + "</head>", html, count=1, flags=re.I)
homepage_fold_css_link = '<link rel="stylesheet" href="/assets/homepage-first-fold-v1.css" />'
if homepage_fold_css_link not in html:
    html = re.sub(r"</head>", homepage_fold_css_link + "</head>", html, count=1, flags=re.I)
coupons_script_tag = '<script defer src="/assets/advertiser-coupons-coming-soon-v1.js"></script>'
if coupons_script_tag not in html:
    html = re.sub(r"</body>", coupons_script_tag + "</body>", html, count=1, flags=re.I)
events_script_tag = '<script defer src="/assets/events-coming-soon-v1.js"></script>'
if events_script_tag not in html:
    html = re.sub(r"</body>", events_script_tag + "</body>", html, count=1, flags=re.I)

archive = home / ARCHIVE
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
    package.writestr("index.html", html)
    package.writestr(bundle_name, bundle)
    package.writestr(css_name, chart_css)
    package.writestr("assets/guide-audience-v1.js", audience_script)
    package.writestr("assets/advertiser-coupons-coming-soon-v1.js", coupons_script)
    package.writestr("assets/events-professional-v1.css", events_css)
    package.writestr("assets/advertiser-coupons-coming-soon-v1.css", coupons_css)
    package.writestr("assets/events-coming-soon-v1.js", events_lock_script)
    package.writestr("assets/events-coming-soon-v1.css", events_lock_css)
    package.writestr("assets/homepage-first-fold-v1.css", homepage_fold_css)
DIGEST = hashlib.sha256(archive.read_bytes()).hexdigest()
'''


def run_remote(account, identity, code, interpreter="python3 -"):
    destination = account + "@ip-45-79-2-160.cloudezapp.io"
    command = [
        "ssh", "-p", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-i", str(Path.home() / ".ssh" / identity), destination, interpreter,
    ]
    result = subprocess.run(command, input=code, text=True, encoding="utf-8",
                            capture_output=True, check=True)
    return json.loads(result.stdout)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true", help="Build assets and syntax-check release payloads without connecting to production.")
    parser.add_argument("--frontend-only", action="store_true", help="Update the chart bundle and stylesheet without touching the API.")
    arguments = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["node", str(MODULE_BUILDER)], cwd=ROOT, check=True)
    module_source = MODULE.read_text(encoding="utf-8")
    chart_css = CHART_CSS.read_text(encoding="utf-8")
    audience_script = AUDIENCE_SCRIPT.read_text(encoding="utf-8")
    coupons_script = COUPONS_SCRIPT.read_text(encoding="utf-8")
    events_css = EVENTS_CSS.read_text(encoding="utf-8")
    coupons_css = COUPONS_CSS.read_text(encoding="utf-8")
    events_lock_script = EVENTS_LOCK_SCRIPT.read_text(encoding="utf-8")
    events_lock_css = EVENTS_LOCK_CSS.read_text(encoding="utf-8")
    homepage_fold_css = HOMEPAGE_FOLD_CSS.read_text(encoding="utf-8")

    sys.path.insert(0, str(ROOT / "deployment"))
    from publish_frontend import REMOTE as INSTALL_FRONTEND
    backend_code = "import sys\n" + REMOTE_BACKEND
    frontend_code = (
        "module_source = " + repr(module_source) + "\n"
        + "chart_css = " + repr(chart_css) + "\n"
        + "audience_script = " + repr(audience_script) + "\n"
        + "coupons_script = " + repr(coupons_script) + "\n"
        + "events_css = " + repr(events_css) + "\n"
        + "coupons_css = " + repr(coupons_css) + "\n"
        + "events_lock_script = " + repr(events_lock_script) + "\n"
        + "events_lock_css = " + repr(events_lock_css) + "\n"
        + "homepage_fold_css = " + repr(homepage_fold_css) + "\n"
        + "ARCHIVE = 'advertiser-chart.zip'\n"
        + REMOTE_FRONTEND + "\n"
        + "\n" + INSTALL_FRONTEND
    )
    compile(backend_code, "remote-advertiser-chart-backend.py", "exec")
    compile(frontend_code, "remote-advertiser-chart-frontend.py", "exec")
    if arguments.prepare_only:
        print(json.dumps({"prepared_module_bytes": len(module_source.encode("utf-8")),
                          "prepared_css_bytes": len(chart_css.encode("utf-8")),
                          "prepared_audience_script_bytes": len(audience_script.encode("utf-8")),
                          "prepared_coupons_script_bytes": len(coupons_script.encode("utf-8")),
                          "prepared_events_css_bytes": len(events_css.encode("utf-8")),
                          "prepared_coupons_css_bytes": len(coupons_css.encode("utf-8")),
                          "prepared_events_lock_script_bytes": len(events_lock_script.encode("utf-8")),
                          "prepared_events_lock_css_bytes": len(events_lock_css.encode("utf-8")),
                          "prepared_homepage_fold_css_bytes": len(homepage_fold_css.encode("utf-8")),
                          "remote_payloads_syntax_checked": True}))
        return

    api = None
    if not arguments.frontend_only:
        api = run_remote(
            "gca-backend", "cloudez_gca_backend",
            backend_code,
            "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -",
        )
        (OUTPUT / "api-deployment.json").write_text(json.dumps(api, indent=2), encoding="utf-8")
        print(json.dumps({"api": api}), flush=True)

    frontend_records = []
    for account, identity in [("gca-backend", "cloudez_gca_backend"), ("app33", "codex_cloudez_app33")]:
        record = run_remote(account, identity, frontend_code)
        frontend_records.append(record)
        (OUTPUT / f"{account}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        print(json.dumps(record), flush=True)

    (OUTPUT / "deployment.json").write_text(
        json.dumps({"api": api, "frontends": frontend_records}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "deployment"))
    main()
