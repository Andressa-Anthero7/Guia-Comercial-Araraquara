"""Audit the existing SOL account without replacing its password or data."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'output/backoffice-v2/sol-audit'


def remote(action):
    result = subprocess.run([sys.executable, str(ROOT/'deployment/remote.py'),
        str(ROOT/'deployment/audit_sol_session.py'), '--action', action],
        capture_output=True, text=True, check=True, timeout=90)
    return json.loads(result.stdout)


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True, exist_ok=True)
    private = OUTPUT/'session.private.json'
    prepared = False
    try:
        session = remote('prepare')
        prepared = True
        private.write_text(json.dumps(session), encoding='utf-8')
        subprocess.run(['node', str(ROOT/'deployment/verify_sol_portal.cjs')], cwd=ROOT, check=True, timeout=300)
    finally:
        if prepared:
            cleanup = remote('cleanup')
            (OUTPUT/'cleanup.json').write_text(json.dumps(cleanup, indent=2), encoding='utf-8')
            private.unlink(missing_ok=True)
            print(json.dumps(cleanup))
