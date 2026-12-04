"""Publish crawlable SEO profiles for active businesses with atomic rollback."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RECORD_DIR = ROOT / "docs/records/2026-12-02-searchable-business-profiles"
SOURCES = {
    "www/core/organic_search.py": ROOT / "backend/core/organic_search.py",
    "www/core/templates/core/seo/home.html": ROOT / "backend/core/templates/core/seo/home.html",
    "www/core/templates/core/seo/business.html": ROOT / "backend/core/templates/core/seo/business.html",
}

REMOTE = r'''
import base64, hashlib, json, os, re, shlex, signal, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path
from xml.etree import ElementTree

home = Path.home()
assert home.name == "gca-backend"
root = Path("/srv/gca-backend.2d4f02a0.configr.cloud")
app = root / "www"
payload = {name: base64.b64decode(content) for name, content in PAYLOAD.items()}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

def environment():
    env = dict(os.environ)
    for line in (root / ".env").read_text().splitlines():
        key, separator, value = line.strip().removeprefix("export ").partition("=")
        if separator and key and not key.startswith("#"):
            parts = shlex.split(value, comments=True)
            if parts:
                env[key.strip()] = parts[0]
    for line in (root / "etc/uwsgi/uwsgi.ini").read_text().splitlines():
        name, separator, value = line.strip().partition("=")
        if separator and name.strip() == "env":
            key, separator, value = value.strip().partition("=")
            if separator:
                env[key] = value.strip()
    return env

protected_paths = [root / ".env", root / "etc/uwsgi/uwsgi.ini", root / "etc/nginx/server.conf",
                   root / "etc/nginx/domain_ssl.conf", root / "etc/nginx/dynamic_ssl.conf"]
protected_before = {str(path): digest(path) for path in protected_paths if path.is_file() and os.access(path, os.R_OK)}
targets = {name: (app / name.removeprefix("www/")).resolve() for name in payload}
for target in targets.values():
    assert app.resolve() in target.parents
for name, content in payload.items():
    if name.endswith(".py"):
        compile(content, name, "exec")

backup = Path(tempfile.mkdtemp(prefix="gca-seo-profiles-", dir=home))
previous = {name: {"exists": target.is_file(), "sha256": digest(target)} for name, target in targets.items()}
for name, target in targets.items():
    if target.is_file():
        saved = backup / name
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(target.read_bytes())
(backup / "previous.json").write_text(json.dumps(previous, indent=2))

def replace(target, content):
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=".gca-seo-profile-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.chmod(temporary_name, 0o644)
        os.replace(temporary_name, target)
    finally:
        Path(temporary_name).unlink(missing_ok=True)

def reload_backend():
    family = {}
    for line in subprocess.check_output(["ps", "-u", str(os.getuid()), "-o", "pid=,ppid=,comm="], text=True).splitlines():
        pid, parent, name = line.split()
        if name == "uwsgi":
            family[int(pid)] = int(parent)
    masters = [pid for pid, parent in family.items() if parent not in family]
    assert len(masters) == 1
    os.kill(masters[0], signal.SIGHUP)

def fetch(url):
    with urllib.request.urlopen(url, timeout=20) as response:
        return response.status, response.headers, response.read()

changed = []
try:
    for name, content in payload.items():
        replace(targets[name], content)
        changed.append(name)
    assert {str(path): digest(path) for path in protected_paths if path.is_file() and os.access(path, os.R_OK)} == protected_before
    check = subprocess.run([sys.executable, "manage.py", "check"], cwd=app, env=environment(),
                           capture_output=True, text=True)
    assert check.returncode == 0, check.stdout + check.stderr
    reload_backend()

    # Verify the public contract directly, without fixtures or database writes.
    code, _, sitemap_body = fetch("https://guiacomararaquara.com.br/sitemap.xml")
    assert code == 200
    urls = [node.text for node in ElementTree.fromstring(sitemap_body).findall("{*}url/{*}loc")]
    assert len(urls) >= 500 and "https://guiacomararaquara.com.br/empresa/casa-do-burguer/" in urls

    code, headers, page_body = fetch("https://guiacomararaquara.com.br/empresa/casa-do-burguer/")
    page = page_body.decode("utf-8")
    assert code == 200 and 'rel="canonical" href="https://guiacomararaquara.com.br/empresa/casa-do-burguer/"' in page
    assert "hamburguer" in page.lower() and "Especialidades" in page
    assert not re.search(r"<script\b(?=[^>]*\btype=[\"']module[\"'])", page, re.I)
    structured = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    assert structured, "Missing LocalBusiness structured data"
    schema = json.loads(structured.group(1))
    assert schema["@type"] == "LocalBusiness" and schema["url"] in urls
    assert any("hamburguer" in topic.lower() for topic in schema["knowsAbout"])

    code, _, home_body = fetch("https://guiacomararaquara.com.br/")
    home_page = home_body.decode("utf-8")
    assert code == 200 and '/empresa/casa-do-burguer/' in home_page and "hamburguer" in home_page.lower()

    code, _, modal_body = fetch("https://guiacomararaquara.com.br/?visualizar=casa-do-burguer")
    modal_page = modal_body.decode("utf-8")
    assert code == 200 and 'rel="canonical" href="https://guiacomararaquara.com.br/"' in modal_page
    assert re.search(r"<script\b(?=[^>]*\btype=[\"']module[\"'])", modal_page, re.I)

    try:
        fetch("https://guiacomararaquara.com.br/mapa/")
        raise AssertionError("The production map unexpectedly became available")
    except urllib.error.HTTPError as error:
        assert error.code == 404 and error.headers.get("X-Robots-Tag") == "noindex, follow"
    code, _, health_body = fetch("https://guiacomararaquara.com.br/api/health/")
    assert code == 200 and json.loads(health_body)["status"] == "ok"
except Exception:
    for name in reversed(changed):
        target = targets[name]
        old = previous[name]
        if old["exists"]:
            replace(target, (backup / name).read_bytes())
        else:
            target.unlink(missing_ok=True)
    if changed:
        reload_backend()
    raise

record = {
    "files": {name: digest(target) for name, target in targets.items()},
    "previous_files": previous,
    "backup": str(backup),
    "protected_hosting_configuration_preserved": True,
    "database_changed": False,
    "sitemap_url_count": len(urls),
    "verified_free_business_slug": "casa-do-burguer",
    "verified_localbusiness_schema": True,
    "verified_modal_share_url": True,
    "verified_production_map_remains_local_only": True,
    "health": "ok",
    "installed_at": time.time(),
}
(backup / "installation.json").write_text(json.dumps(record, indent=2))
print(json.dumps(record))
'''


def main():
    RECORD_DIR.mkdir(parents=True, exist_ok=True)
    record_path = RECORD_DIR / "deployment.json"
    assert not record_path.exists(), "A deployment record already exists; retain its rollback data."
    payload = {name: base64.b64encode(path.read_bytes()).decode("ascii") for name, path in SOURCES.items()}
    remote_source = "PAYLOAD = " + repr(payload) + "\n" + REMOTE
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".py", delete=False) as script:
        script.write(remote_source)
        script_path = Path(script.name)
    try:
        result = subprocess.run(
            [sys.executable, str(ROOT / "deployment/remote.py"), str(script_path)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    finally:
        script_path.unlink(missing_ok=True)
    if result.returncode:
        raise SystemExit(result.stderr or result.stdout or "SEO profile release failed")
    record = json.loads(result.stdout)
    record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
