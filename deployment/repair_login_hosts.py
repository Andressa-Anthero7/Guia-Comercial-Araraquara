"""Repair production host configuration, preserving private settings and rollback."""
import ast
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import tempfile
import time
import urllib.request


def main():
    os.umask(0o077)
    root = Path('/srv/gca-backend.2d4f02a0.configr.cloud')
    envfile = root / '.env'
    ini = root / 'etc/uwsgi/uwsgi.ini'
    settings = root / 'www/project/settings.py'
    originals = {p: p.read_text() for p in [envfile, ini, settings]}
    backup = Path(tempfile.mkdtemp(prefix='login-hosts-', dir=Path.home() / 'deploy-backups'))
    for p, source in originals.items():
        (backup / p.name).write_text(source)
    values = {}
    for line in originals[envfile].splitlines():
        key, sep, value = line.strip().removeprefix('export ').partition('=')
        if sep and key and not key.startswith('#'):
            tokens = shlex.split(value, comments=True)
            if tokens:
                values[key.strip()] = tokens[0]
    hosts = list(dict.fromkeys(values.get('DJANGO_ALLOWED_HOSTS', '').split(',') + [
        'guiacomararaquara.com.br', '.guiacomararaquara.com.br']))
    updates = {'DJANGO_ALLOWED_HOSTS': ','.join(h for h in hosts if h), 'DJANGO_DEBUG': 'false'}
    envlines = [l for l in originals[envfile].splitlines()
                if l.strip().removeprefix('export ').partition('=')[0].strip() not in updates]
    newenv = '\n'.join(envlines + [k + '=' + v for k, v in updates.items()]) + '\n'
    # Keep overrides consistent; .env survives regeneration of the managed ini.
    inilines = []
    for line in originals[ini].splitlines():
        key, sep, value = line.partition('=')
        if sep and key.strip() == 'env' and value.strip().partition('=')[0].strip() in updates:
            continue
        inilines.append(line)
    newini = '\n'.join(inilines + ['env = ' + k + '=' + v for k, v in updates.items()]) + '\n'
    lines = originals[settings].splitlines(keepends=True)
    nodes = [n for n in ast.parse(originals[settings]).body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == 'DEBUG' for t in n.targets)]
    assert len(nodes) == 1
    n = nodes[0]
    lines[n.lineno - 1:n.end_lineno] = ['DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() in {"1", "true", "yes"}\n']
    newsettings = ''.join(lines)
    compile(newsettings, str(settings), 'exec')

    def reload():
        rows = subprocess.check_output(['ps', '-u', str(os.getuid()), '-o', 'pid=,ppid=,comm='], text=True)
        processes = [(int(p), int(parent)) for p, parent, name in
                     (line.split(None, 2) for line in rows.splitlines()) if 'uwsgi' in name]
        ids = {p for p, _ in processes}
        masters = [p for p, parent in processes if parent not in ids]
        assert len(masters) == 1
        os.kill(masters[0], signal.SIGHUP)

    try:
        envfile.write_text(newenv)
        ini.write_text(newini)
        settings.write_text(newsettings)
        check = subprocess.run([str(root / '.virtualenv/3.12/bin/python'), 'manage.py', 'check'],
                               cwd=root / 'www', env={**os.environ, **values, **updates}, capture_output=True)
        assert check.returncode == 0, 'Django check failed'
        reload()
        for attempt in range(30):
            try:
                with urllib.request.urlopen('https://guiacomararaquara.com.br/api/auth/csrf/', timeout=5) as response:
                    assert response.status == 200 and json.load(response)['csrf'] == 'set'
                break
            except Exception:
                if attempt == 29:
                    raise
                time.sleep(1)
    except Exception:
        for p, source in originals.items():
            p.write_text(source)
        reload()
        raise
    result = {'backup': str(backup), 'csrf_status': 200, 'hosts': hosts, 'debug': False}
    (backup / 'result.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result))


if __name__ == '__main__':
    main()
