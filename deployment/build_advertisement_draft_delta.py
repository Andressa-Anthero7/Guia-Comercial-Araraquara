"""Create a reversible API/frontend delta without republishing map files."""
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "2.3.21"
REVISION = "r2"
DIST = ROOT / "frontend" / "dist"
OUTPUT = ROOT / "output" / "backoffice-v2"
PACKAGE = OUTPUT / f"gca-backoffice-{VERSION}-{REVISION}.zip"
PREVIOUS = ROOT / "docs" / "records" / "2.3.20-advertisement-form-r4" / "deployment.json"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

assert (DIST / "index.html").is_file(), "Build the frontend before packaging."
previous = json.loads(PREVIOUS.read_text(encoding="utf-8"))["files"]
files = {}
for source in DIST.rglob("*"):
    if not source.is_file():
        continue
    relative = source.relative_to(DIST).as_posix()
    for target in ("api/backoffice_frontend", "public"):
        name = f"{target}/{relative}"
        if previous.get(name) != digest(source):
            files[name] = source
serializer = ROOT / "backend" / "core" / "serializers.py"
files["api/core/serializers.py"] = serializer
assert files, "There are no changed files to package."
assert not any("map" in name.lower() for name in files if name.startswith(("api/backoffice_frontend/assets/", "public/assets/"))), "Do not republish map-related assets."
manifest = {"version": f"{VERSION}-{REVISION}", "migrate_core": False, "files": {name: digest(path) for name, path in files.items()}}
OUTPUT.mkdir(parents=True, exist_ok=True)
assert not PACKAGE.exists(), f"Release package already exists: {PACKAGE}"
with zipfile.ZipFile(PACKAGE, "w", zipfile.ZIP_DEFLATED) as archive:
    for name, source in files.items():
        archive.write(source, name)
    archive.writestr("manifest.json", json.dumps(manifest, indent=2))
    archive.write(ROOT / "deployment" / "install_backoffice_release.py", "install.py")
    archive.write(ROOT / "deployment" / f"PORTAL-{VERSION}-{REVISION}.md", "LEIA-ME.md")
package_sha = digest(PACKAGE)
PACKAGE.with_suffix(".sha256").write_text(f"{package_sha}  {PACKAGE.name}\n", encoding="utf-8")
print(json.dumps({"package": str(PACKAGE), "sha256": package_sha, "files": sorted(files), "migrate_core": False}, indent=2))
