"""Publish only the advertiser-card hover CSS, with remote backups and rollback."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "frontend/public/assets/homepage-first-fold-v1.css"
OUTPUT = ROOT / "output/advertiser-card-hover-2026-11-27"
START = "/* advertiser-card-hover-v1:start */"
END = "/* advertiser-card-hover-v1:end */"
REMOTE = r'''
import hashlib, json, os, tempfile, time
from pathlib import Path

home = Path.home()
assert home.name in ('app33', 'gca-backend')
root = Path('/srv/' + home.name + '.2d4f02a0.configr.cloud/www')
if home.name == 'gca-backend':
    root = root / 'backoffice_frontend'
asset = root / 'assets/homepage-first-fold-v1.css'
assert asset.is_file()
backup_root = home / 'deploy-backups'
backup = backup_root / RELEASE
marker = b'advertiser-card-hover-v1:start'

def atomic_write(target, data):
    fd, name = tempfile.mkstemp(prefix='.gca-card-hover-', dir=target.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        temporary.chmod(0o644)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)

if ACTION == 'install':
    assert not backup.exists(), str(backup)
    original = asset.read_bytes()
    assert marker not in original, 'card-hover patch already exists'
    backup.mkdir(parents=True)
    (backup / 'homepage-first-fold-v1.css').write_bytes(original)
    updated = original.rstrip() + b'\n\n' + PATCH.encode('utf-8') + b'\n'
    atomic_write(asset, updated)
    assert asset.read_bytes() == updated
    record = dict(account=home.name, root=str(root), asset=str(asset), backup=str(backup),
                  before_sha256=hashlib.sha256(original).hexdigest(),
                  after_sha256=hashlib.sha256(updated).hexdigest(),
                  installed_at=time.time())
    (backup / 'installation.json').write_text(json.dumps(record, indent=2))
    print(json.dumps(record))
elif ACTION == 'rollback':
    backup = (home / 'deploy-backups' / RELEASE).resolve()
    assert (home / 'deploy-backups').resolve() in backup.parents and backup.is_dir()
    original = backup / 'homepage-first-fold-v1.css'
    assert original.is_file()
    atomic_write(asset, original.read_bytes())
    assert asset.read_bytes() == original.read_bytes()
    print(json.dumps(dict(account=home.name, asset=str(asset), restored_from=str(backup),
                          restored_sha256=hashlib.sha256(asset.read_bytes()).hexdigest())))
else:
    raise ValueError(ACTION)
'''
TARGETS = [
    ("gca-backend", "cloudez_gca_backend"),
    ("app33", "codex_cloudez_app33"),
]


def patch_text() -> str:
    text = SOURCE.read_text(encoding="utf-8")
    start = text.index(START)
    end = text.index(END, start) + len(END)
    return text[start:end]


def run_remote(account: str, identity: str, action: str, release: str) -> dict:
    host = f"{account}@ip-45-79-2-160.cloudezapp.io"
    code = f"ACTION = {action!r}\nPATCH = {patch_text()!r}\nRELEASE = {release!r}\n" + REMOTE
    options = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-i", str(Path.home() / ".ssh" / identity)]
    result = subprocess.run(
        ["ssh", "-p", "22122", *options, host, "python3 -"],
        input=code,
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(result.stdout)


def main() -> None:
    if "--rollback" in sys.argv:
        deployment = json.loads((OUTPUT / "deployment.json").read_text(encoding="utf-8"))
        restored = []
        for record in deployment:
            account, identity = next(item for item in TARGETS if item[0] == record["account"])
            restored.append(run_remote(account, identity, "rollback", Path(record["backup"]).name))
        (OUTPUT / "rollback.json").write_text(json.dumps(restored, indent=2), encoding="utf-8")
        print(json.dumps(restored, indent=2))
        return

    assert not (OUTPUT / "deployment.json").exists(), "release record already exists"
    release = "advertiser-card-hover-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    records = []
    try:
        for account, identity in TARGETS:
            record = run_remote(account, identity, "install", release)
            assert record["after_sha256"] != record["before_sha256"]
            records.append(record)
            print(json.dumps(record), flush=True)
    except Exception:
        for record in reversed(records):
            account, identity = next(item for item in TARGETS if item[0] == record["account"])
            run_remote(account, identity, "rollback", release)
        raise
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "deployment.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
