"""Publish the dedicated events page with existing backups and rollback."""
import sys
from pathlib import Path
import publish_organic_search_v2 as release

ROOT = Path(__file__).resolve().parents[1]
release.OUTPUT = ROOT / 'docs/records/2026-10-15-events-page-v2'


def main():
    release.OUTPUT.mkdir(parents=True, exist_ok=True)
    if '--rollback' in sys.argv:
        release.rollback()
        return
    assert not (release.OUTPUT / 'backend-deployment.json').exists()
    try:
        files = ['core/organic_search.py', 'project/urls.py', 'core/templates/core/seo/events.html', 'core/templates/core/seo/home.html']
        release.install('gca-backend', {'www/' + name: (ROOT / 'backend' / name).read_bytes() for name in files}, 'backend')
        release.publish_frontend(output=release.OUTPUT)
        release.install('app33', {
            'etc/nginx/conf.d/gca-portal-routes.conf': (ROOT / 'deployment/nginx-portal-routes.conf').read_bytes(),
            'etc/nginx/conf.d/gca-organic-search.conf': (ROOT / 'deployment/nginx-organic-search.conf').read_bytes(),
        }, 'nginx')
        import subprocess
        subprocess.run(['node', str(ROOT / 'deployment/verify_events_page.cjs')], cwd=ROOT, check=True)
    except Exception:
        release.rollback()
        raise


if __name__ == '__main__':
    main()
