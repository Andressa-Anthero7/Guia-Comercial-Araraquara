"""Replace the public-domain API hop with the existing local uWSGI socket."""
from pathlib import Path
import json
import subprocess
import tempfile
import urllib.request
import time


def install_proxy(content):
    target = Path('/srv/app33.2d4f02a0.configr.cloud/etc/nginx/conf.d/api-proxy.conf')
    original = target.read_text()
    assert 'proxy_pass https://webapp415078.ip-45-79-2-160.cloudezapp.io;' in original
    backup = Path(tempfile.mkdtemp(prefix='internal-api-', dir=Path.home()))
    (backup / target.name).write_text(original)
    try:
        target.write_text(content)
        subprocess.run(['sudo', '-n', '/usr/local/bin/cez', '--reload-service', 'nginx'], check=True, capture_output=True)
        for _ in range(20):
            try:
                with urllib.request.urlopen('https://guiacomararaquara.com.br/api/health/', timeout=10) as response:
                    assert json.load(response)['status'] == 'ok'
                    break
            except Exception:
                time.sleep(1)
        else:
            raise RuntimeError('Direct API route did not become healthy')
    except Exception:
        target.write_text(original)
        subprocess.run(['sudo', '-n', '/usr/local/bin/cez', '--reload-service', 'nginx'], check=True, capture_output=True)
        raise
    print(json.dumps({'internal_socket': True, 'backup': str(backup), 'health': True}))
