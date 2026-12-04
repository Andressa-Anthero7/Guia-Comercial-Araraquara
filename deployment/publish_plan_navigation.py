"""Publish plan-specific navigation using the existing reversible publishers."""
import subprocess
import sys
from pathlib import Path

import publish_organic_search_v2 as release

ROOT = Path(__file__).resolve().parents[1]
release.OUTPUT = ROOT / 'docs/records/2026-10-15-plan-navigation'


def main():
    release.OUTPUT.mkdir(parents=True, exist_ok=True)
    if '--rollback' in sys.argv:
        release.rollback()
        return
    assert not (release.OUTPUT / 'backend-deployment.json').exists(), 'Preserve previous release backups'
    try:
        files = ['core/organic_search.py', 'core/templates/core/seo/home.html']
        release.install('gca-backend', {'www/' + name: (ROOT / 'backend' / name).read_bytes() for name in files}, 'backend')
        release.publish_frontend(output=release.OUTPUT)
        subprocess.run(['node', str(ROOT / 'deployment/verify_plan_navigation.cjs'), 'https://guiacomararaquara.com.br'], cwd=ROOT, check=True)
    except Exception:
        release.rollback()
        raise


if __name__ == '__main__':
    main()
