"""Production PostgreSQL backup; connection secrets are supplied through the environment."""
import fcntl
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from datetime import datetime, timezone


def backup(root, destination, keep=30):
    os.umask(0o077)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (destination / ".backup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        sys.path.insert(0, str(root))
        from project.database_config import database_url
        import dj_database_url
        config = dj_database_url.parse(database_url(root))
        assert "postgresql" in config["ENGINE"]
        env = dict(os.environ, PGHOST=config["HOST"], PGPORT=str(config.get("PORT") or 5432),
                   PGDATABASE=config["NAME"], PGUSER=config["USER"], PGPASSWORD=config["PASSWORD"])
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        target = destination / ("postgres-" + stamp + ".dump")
        temporary = target.with_suffix(".partial")
        try:
            subprocess.run(["pg_dump", "--format=custom", "--no-owner", "--no-acl", "--file", str(temporary)], env=env, check=True, capture_output=True)
            result = subprocess.run(["pg_restore", "--list", str(temporary)], check=True, capture_output=True)
            assert result.stdout and temporary.stat().st_size > 0
            temporary.replace(target)
            for old in sorted(destination.glob("postgres-*.dump"), reverse=True)[keep:]:
                assert old.resolve().parent == destination.resolve()
                old.unlink()
        finally:
            temporary.unlink(missing_ok=True)
    return {"backup": str(target), "bytes": target.stat().st_size, "archive_readable": True}


if __name__ == "__main__":
    root = Path("/srv/gca-backend.2d4f02a0.configr.cloud/www")
    for line in (root.parent / ".env").read_text().splitlines():
        key, separator, value = line.strip().removeprefix("export ").partition("=")
        if separator and key and not key.startswith("#"):
            tokens = shlex.split(value, comments=True)
            if tokens:
                os.environ[key.strip()] = tokens[0]
    try:
        print(json.dumps(backup(root, Path.home() / "deploy-backups/postgresql-periodic")))
    except Exception as error:
        print(json.dumps({"backup_failed": type(error).__name__}))
        raise SystemExit(1)
