import hashlib
import json
import re
import subprocess
import tarfile
import textwrap
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deployment" / "live-host-2026-12-03"
ARCHIVE = OUT / "live-application-2026-12-03.tar.gz"
MANIFEST = OUT / "manifest.json"
TARGET = "gca-backend@ip-45-79-2-160.cloudezapp.io"
IDENTITY = Path.home() / ".ssh" / "cloudez_gca_backend"
REMOTE_APP = Path("/srv/gca-backend.2d4f02a0.configr.cloud/www")
API_PYTHON = "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python"

REMOTE = textwrap.dedent(r"""
    import re, sys, tarfile, urllib.parse
    from collections import deque
    from pathlib import Path

    app = Path("/srv/gca-backend.2d4f02a0.configr.cloud/www").resolve()
    web = app / "backoffice_frontend"
    root_index = web / "index.html"
    static_names = {"index.html", "404.html", "robots.txt", "sw.js"}
    keep = set()
    for name in ("manage.py", "requirements.txt", "core", "project/urls.py", "project/database_config.py", "project/wsgi.py", "project/asgi.py"):
        path = app / name
        if path.exists():
            keep.add(path)

    def safe_add(path):
        path = path.resolve()
        if path.is_file() and app in path.parents:
            keep.add(path)

    def candidate(raw, base):
        if not raw or raw.startswith(("data:", "blob:", "javascript:", "mailto:", "tel:", "#")):
            return None
        parsed = urllib.parse.urlsplit(urllib.parse.urljoin(base, raw))
        if parsed.netloc and parsed.netloc != "guiacomararaquara.com.br":
            return None
        path = urllib.parse.unquote(parsed.path)
        if not (path.startswith("/assets/") or path in ("/sw.js", "/robots.txt", "/404.html")):
            return None
        local = (web / path.lstrip("/")).resolve()
        return local if web.resolve() in local.parents and local.is_file() else None

    for name in static_names:
        safe_add(web / name)
    queue = deque()
    if root_index.is_file():
        html = root_index.read_text(encoding="utf-8", errors="replace")
        for ref in re.findall(r'''(?:src|href)\s*=\s*["']([^"']+)["']''', html, re.I):
            item = candidate(ref, "https://guiacomararaquara.com.br/")
            if item:
                queue.append(item)
    seen = set()
    while queue:
        path = queue.popleft().resolve()
        if path in seen:
            continue
        seen.add(path)
        safe_add(path)
        text = path.read_text(encoding="utf-8", errors="ignore")
        refs = []
        if path.suffix.lower() == ".css":
            refs += re.findall(r'''url\(\s*["']?([^"')\s]+)''', text, re.I)
            refs += re.findall(r'''@import\s+["']([^"']+)["']''', text, re.I)
        if path.suffix.lower() in (".js", ".mjs"):
            refs += re.findall(r'''(?:import|from)\s*["']([^"']+)["']''', text)
            refs += re.findall(r'''["']([^"']+\.js(?:\?[^"']*)?)["']''', text)
        for ref in refs:
            item = candidate(ref, "https://guiacomararaquara.com.br/assets/" + path.relative_to(web).as_posix())
            if item:
                queue.append(item)

    def filter_member(member):
        name = member.name.replace("\\", "/")
        if "__pycache__/" in name or name.endswith((".pyc", ".pyo")) or "/settings.py" in name or "/media/" in name or name.endswith("/.env"):
            return None
        return member

    with tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz") as archive:
        for path in sorted(keep):
            rel = path.relative_to(app).as_posix()
            arcname = "api/" + rel
            archive.add(path, arcname=arcname, recursive=True, filter=filter_member)
""")

OUT.mkdir(parents=True, exist_ok=True)
command = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-i", str(IDENTITY), TARGET, API_PYTHON, "-"]
with ARCHIVE.open("wb") as stream:
    result = subprocess.run(command, input=REMOTE, stdout=stream, stderr=subprocess.PIPE, text=True)
if result.returncode:
    ARCHIVE.unlink(missing_ok=True)
    raise SystemExit(result.stderr.strip() or "SSH snapshot failed")
files = {}
with tarfile.open(ARCHIVE, "r:gz") as archive:
    for member in archive.getmembers():
        if member.isfile():
            data = archive.extractfile(member).read()
            files[member.name] = hashlib.sha256(data).hexdigest()
if not any(name.startswith("api/core/") for name in files):
    raise SystemExit("Snapshot did not contain backend core source")
if not any(name.startswith("api/backoffice_frontend/assets/") for name in files):
    raise SystemExit("Snapshot did not contain active backoffice assets")
manifest = {
    "captured_at_utc": datetime.now(timezone.utc).isoformat(),
    "source_host": TARGET,
    "scope": "Current backend application source and active backoffice frontend files; host settings, environment, database, user uploads, and stale unreferenced assets excluded.",
    "archive_sha256": hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
    "file_count": len(files),
    "files": files,
}
MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps({"archive": str(ARCHIVE), "file_count": len(files), "archive_sha256": manifest["archive_sha256"]}, indent=2))
