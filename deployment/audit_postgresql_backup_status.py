"""Read-only check of production PostgreSQL backup freshness and readability."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


directory = Path.home() / 'deploy-backups/postgresql-periodic'
backups = sorted(directory.glob('postgres-*.dump'), key=lambda item: item.stat().st_mtime, reverse=True)
result = {'backup_count': len(backups), 'directory_present': directory.is_dir()}
if backups:
    latest = backups[0]
    age_hours = (datetime.now(timezone.utc).timestamp() - latest.stat().st_mtime) / 3600
    listing = subprocess.run(['pg_restore', '--list', str(latest)], capture_output=True, text=True)
    result.update({
        'latest_backup_age_hours': round(age_hours, 2),
        'latest_backup_bytes': latest.stat().st_size,
        'archive_listing_readable': listing.returncode == 0 and bool(listing.stdout.strip()),
        'latest_within_24h': age_hours <= 24,
    })
print(json.dumps(result, indent=2))
