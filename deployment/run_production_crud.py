"""Run browser CRUD checks with temporary production credentials and cleanup."""
import json
import os
from pathlib import Path
import subprocess
import sys
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('--spec', choices=['management-crud.spec.ts', 'reviews-dashboard.spec.ts'], default='management-crud.spec.ts')
parser.add_argument('--device', action='store_true')
args = parser.parse_args()

root = Path(__file__).resolve().parents[1]
output = root / ('output/backoffice-v2/reviews-dashboard-20260929' if args.spec == 'reviews-dashboard.spec.ts' else 'output/backoffice-v2/crud-20260929')
if args.device:
    output = root / 'output/backoffice-v2/push-reviews-2.3.3/browser-push'
output.mkdir(parents=True, exist_ok=True)
command = [sys.executable, str(root/'deployment/remote.py'), str(root/'deployment/crud_audit_accounts.py')]
prepared = subprocess.run(command + ['--action', 'prepare'], capture_output=True, text=True, check=True)
account = json.loads(prepared.stdout)
env = {**os.environ, 'GCA_AUDIT_ORIGIN': 'https://guiacomararaquara.com.br',
       'GCA_AUDIT_USER': account['username'], 'GCA_AUDIT_PASSWORD': account['password'],
       'GCA_AUDIT_PREFIX': account['prefix']}
env['GCA_AUDIT_SPEC'] = args.spec
try:
    with (output/'browser.log').open('w', encoding='utf-8') as log:
        browser_command = ['node', str(root/'deployment/verify_push_browser.cjs')] if args.device else ['node', 'node_modules/@playwright/test/cli.js', 'test', '--config=playwright.production-crud.config.ts']
        result = subprocess.run(browser_command, cwd=root if args.device else root/'frontend', env=env,
            stdout=log, stderr=subprocess.STDOUT)
    print((output/'browser.log').read_text(encoding='utf-8'))
finally:
    cleaned = subprocess.run(command + ['--action', 'cleanup'], capture_output=True, text=True)
    (output/'cleanup.json').write_text(cleaned.stdout, encoding='utf-8')
    print(cleaned.stdout)
    if cleaned.returncode:
        print(cleaned.stderr)
        raise SystemExit('Production cleanup requires attention')
raise SystemExit(result.returncode)
