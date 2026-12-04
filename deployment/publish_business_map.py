"""Publish the approved advertiser map UI using the existing live map API."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

import publish_organic_search_v2 as release

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'docs/records/2026-11-27-business-map'
release.OUTPUT = OUTPUT
HOST = 'gca-backend@ip-45-79-2-160.cloudezapp.io'
IDENTITY = Path.home() / '.ssh' / 'cloudez_gca_backend'


def preflight():
    local_map = ROOT / 'backend/core/business_map.py'
    code = '''import hashlib, json
from pathlib import Path
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
source=root/'core/business_map.py'
urls=root/'core/urls.py'
config=root/'.env.maps'
values=json.loads(config.read_text()) if config.is_file() else {}
print(json.dumps({'business_map_sha256':hashlib.sha256(source.read_bytes()).hexdigest() if source.is_file() else None,
 'map_routes_present':urls.is_file() and 'map/config/' in urls.read_text() and 'map/locations/' in urls.read_text(),
 'map_key_configured':bool(values.get('GOOGLE_MAPS_API_KEY'))}))
'''
    result = subprocess.run(
        ['ssh', '-p', '22122', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15', '-i', str(IDENTITY), HOST, 'python3 -'],
        input=code, text=True, encoding='utf-8', capture_output=True, check=True)
    backend = json.loads(result.stdout)
    with urllib.request.urlopen('https://guiacomararaquara.com.br/api/map/config/', timeout=15) as response:
        config = json.load(response)
    assert backend['map_routes_present'] and backend['map_key_configured'] and config.get('key'), 'Production map API is not ready'
    assert backend['business_map_sha256'] == hashlib.sha256(local_map.read_bytes()).hexdigest(), 'Production map API differs from the validated local source'
    return {'backend_business_map_sha256': backend['business_map_sha256'], 'map_routes_present': True, 'map_key_configured': True, 'api_config_http': 200}


def main():
    if '--rollback' in sys.argv:
        release.rollback()
        return
    assert not (OUTPUT / 'deployment.json').exists(), 'Keep previous restoration records'
    OUTPUT.mkdir(parents=True, exist_ok=True)
    try:
        (OUTPUT / 'backend-preflight.json').write_text(json.dumps(preflight(), indent=2), encoding='utf-8')
        release.publish_frontend(output=OUTPUT)
        verify_env = os.environ.copy()
        verify_env['GCA_MAP_RECORD_DIR'] = str(OUTPUT)
        subprocess.run(['node', str(ROOT / 'deployment/verify_business_map.cjs'), 'https://guiacomararaquara.com.br'], cwd=ROOT, env=verify_env, check=True)
    except Exception:
        if (OUTPUT / 'deployment.json').exists():
            release.rollback()
        raise


if __name__ == '__main__':
    main()
