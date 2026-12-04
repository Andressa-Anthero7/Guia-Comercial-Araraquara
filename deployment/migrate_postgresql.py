"""Load local credentials without logging them and invoke the reviewed cutover."""
import json
from pathlib import Path
import subprocess


def main():
    root = Path(__file__).resolve().parent.parent
    credentials = {}
    for line in (root / 'backend/.env').read_text(encoding='utf-8-sig').splitlines():
        key, sep, value = line.strip().partition('=')
        if sep and key in {'POSTGRES_HOST', 'POSTGRES_PORT', 'POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD'}:
            credentials[key] = value.strip().strip('\"\'')
    assert len(credentials) == 5 and all(credentials.values()), 'Complete all five PostgreSQL values first'
    payload = {'credentials': credentials, 'database_helper': (root / 'backend/project/database_config.py').read_text(), 'backup_script': (root / 'deployment/backup_postgresql.py').read_text()}
    script = (root / 'deployment/migrate_postgresql_worker.py').read_text() + '\nmain(json.loads(' + repr(json.dumps(payload)) + '))\n'
    command = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(Path.home() / '.ssh/cloudez_gca_backend'), 'gca-backend@ip-45-79-2-160.cloudezapp.io', '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -']
    result = subprocess.run(command, input=script.encode(), capture_output=True)
    # Remote script emits only nonsensitive state, never the credential payload.
    print(result.stdout.decode(), end='')
    if result.returncode and result.stderr:
        print('Remote operation failed; inspect private server logs before retrying.')
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
