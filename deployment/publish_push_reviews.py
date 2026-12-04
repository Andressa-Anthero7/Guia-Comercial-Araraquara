"""Publish 2.3.3 through the existing atomic installer, preserving host settings.

API source preflight compares the known previous release. All replaced files
receive a private backup, and every package member is hash-verified afterwards.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile
from publish_frontend import REMOTE, ROOT

OUTPUT = ROOT / 'output/backoffice-v2/push-reviews-2.3.3'
FILES = ['core/push.py', 'core/push_views.py', 'core/signals.py', 'core/serializers.py', 'core/urls.py']


def publish(account, identity, archive, baseline=None):
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    remote_name = f'push-reviews-{archive.stem}-{digest[:12]}.zip'
    destination = account+'@ip-45-79-2-160.cloudezapp.io'
    options = ['-o','BatchMode=yes','-o','ConnectTimeout=15','-i',str(Path.home()/'.ssh'/identity)]
    code = REMOTE
    if baseline is not None:
        code = code.replace("if home.name == 'gca-backend':\n    root = root / 'backoffice_frontend'", "assert home.name == 'gca-backend'")
        preflight = r'''
for name, expected in BASELINE.items():
    target = root/name
    if expected is None:
        assert not target.exists(), 'Unexpected existing file: '+name
    else:
        assert hashlib.sha256(target.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==expected, 'Remote source diverged: '+name
import importlib.metadata, signal, subprocess
dependency = importlib.metadata.version('pywebpush')
protected = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in [root/'project/settings.py', root.parent/'.env', root.parent/'etc/uwsgi/uwsgi.ini']}
family = {}
for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
    pid, parent, name = line.split()
    if name=='uwsgi': family[int(pid)]=int(parent)
masters=[pid for pid,parent in family.items() if parent not in family]
assert len(masters)==1
'''
        code = code.replace('archive = home / ARCHIVE', preflight+'\narchive = home / ARCHIVE')
        code = code.replace('content = package.read(name)', "content = package.read(name)\n        if name.endswith('.py'): compile(content, name, 'exec')")
        code += "\nassert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==d for p,d in protected.items())\nos.kill(masters[0],signal.SIGHUP)\n"
    subprocess.run(['scp', *options, str(archive), destination+':'+remote_name],check=True)
    header='ARCHIVE = '+repr(remote_name)+'\nDIGEST = '+repr(digest)+'\nBASELINE = '+repr(baseline)+'\n'
    python='/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python' if baseline is not None else 'python3'
    result=subprocess.run(['ssh',*options,destination,python+' -'],input=header+code,text=True,encoding='utf-8',capture_output=True)
    if result.returncode: raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    baseline={}
    api=OUTPUT/'api.zip'
    with zipfile.ZipFile(api,'w',zipfile.ZIP_DEFLATED) as package:
        for name in FILES:
            original=subprocess.run(['git','show','HEAD:backend/'+name],cwd=ROOT,capture_output=True)
            baseline[name]=hashlib.sha256(original.stdout.replace(b'\r\n',b'\n')).hexdigest() if original.returncode==0 else None
            package.write(ROOT/'backend'/name,name)
    frontend=OUTPUT/'frontend.zip'
    with zipfile.ZipFile(frontend,'w',zipfile.ZIP_DEFLATED) as package:
        for source in sorted((ROOT/'frontend/dist').rglob('*')):
            if source.is_file(): package.write(source,source.relative_to(ROOT/'frontend/dist').as_posix())
    results=[]
    for args in [('gca-backend','cloudez_gca_backend',api,baseline),
                 ('gca-backend','cloudez_gca_backend',frontend,None),
                 ('app33','codex_cloudez_app33',frontend,None)]:
        result=publish(*args)
        results.append(result)
        (OUTPUT/'deployment.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
        print(json.dumps(result),flush=True)


if __name__=='__main__': main()
