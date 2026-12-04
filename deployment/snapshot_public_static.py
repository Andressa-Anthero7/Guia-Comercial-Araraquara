import hashlib
import json
import re
import urllib.parse
import urllib.request
import zipfile
from collections import deque
from pathlib import Path

ORIGIN = "https://guiacomararaquara.com.br"
OUT_DIR = Path(__file__).resolve().parent / "releases" / "2.3.17-r2"
ARCHIVE = OUT_DIR / "public-static-2026-12-03.zip"
MANIFEST = OUT_DIR / "public-static-2026-12-03.json"
HEADERS = {"User-Agent": "GCA-production-snapshot/1.0"}


def fetch(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read()
        if response.status != 200:
            raise RuntimeError(f"{url}: HTTP {response.status}")
        return data


def local_asset(raw, base_url):
    if not raw or raw.startswith(("data:", "blob:", "javascript:", "mailto:", "tel:", "#")):
        return None
    absolute = urllib.parse.urljoin(base_url, raw)
    parsed = urllib.parse.urlsplit(absolute)
    if parsed.netloc and parsed.netloc != "guiacomararaquara.com.br":
        return None
    path = urllib.parse.unquote(parsed.path)
    if not (path.startswith("/assets/") or path in ("/sw.js", "/robots.txt", "/404.html")):
        return None
    return ORIGIN + path + (("?" + parsed.query) if parsed.query else "")


root_url = ORIGIN + "/"
root_data = fetch(root_url)
queue = deque()
for raw in re.findall(r'''(?:src|href)\s*=\s*["']([^"']+)["']''', root_data.decode("utf-8", "replace"), re.I):
    url = local_asset(raw, root_url)
    if url:
        queue.append(url)
for path in ("/sw.js", "/robots.txt", "/404.html"):
    queue.append(ORIGIN + path)

files = {"public/index.html": root_data}
seen = set()
while queue:
    url = queue.popleft()
    parsed = urllib.parse.urlsplit(url)
    key = parsed.path
    if key in seen:
        continue
    seen.add(key)
    data = fetch(url)
    if len(data) > 15 * 1024 * 1024:
        raise RuntimeError(f"asset too large for snapshot: {key}")
    rel = key.lstrip("/")
    files["public/" + rel] = data
    text = data.decode("utf-8", "ignore")
    refs = []
    if key.endswith(".css"):
        refs.extend(re.findall(r'''url\(\s*["']?([^"')\s]+)''', text, re.I))
        refs.extend(re.findall(r'''@import\s+["']([^"']+)["']''', text, re.I))
    if key.endswith(".js") or key.endswith(".mjs"):
        refs.extend(re.findall(r'''(?:import|from)\s*["']([^"']+)["']''', text))
        refs.extend(re.findall(r'''import\([^"']*["']([^"']+)["']\)''', text))
    for raw in refs:
        candidate = local_asset(raw, ORIGIN + key)
        if candidate:
            queue.append(candidate)

OUT_DIR.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name in sorted(files):
        archive.writestr(name, files[name])
manifest = {
    "captured_from": root_url,
    "captured_at_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
    "health_url": ORIGIN + "/api/health/",
    "health_response": json.loads(fetch(ORIGIN + "/api/health/")),
    "file_count": len(files),
    "files": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())},
    "archive_sha256": hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
}
MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(json.dumps({"archive": str(ARCHIVE), "file_count": len(files), "archive_sha256": manifest["archive_sha256"]}, indent=2))

