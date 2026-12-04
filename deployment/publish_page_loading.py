"""Publish the index loader while preserving the active application bundles."""
import base64
import json
from pathlib import Path
import subprocess
from publish_organic_search import REMOTE

ROOT = Path(__file__).resolve().parents[1]


if __name__ == '__main__':
    prepare = (ROOT/'deployment/prepare_page_loading.py').read_text(encoding='utf-8').split("if __name__ == '__main__':")[0]
    assets = {name:base64.b64encode((ROOT/'frontend/public'/name).read_bytes()).decode() for name in ('assets/page-loading.js','assets/page-loading.css')}
    code = REMOTE.replace('import hashlib, json, os, tempfile', 'import hashlib, json, os, tempfile, re, base64')
    code = code.replace("assert re.findall(r'<script[^>]*src=\"[^\"]+\"[^>]*>', index) == re.findall(r'<script[^>]*src=\"[^\"]+\"[^>]*>', updated)", "assert re.findall(r'<script[^>]*src=\"[^\"]+\"[^>]*>', index) == [tag for tag in re.findall(r'<script[^>]*src=\"[^\"]+\"[^>]*>', updated) if 'page-loading.js' not in tag]")
    code = code.replace("assert re.findall(r'<link[^>]*href=\"[^\"]+\"[^>]*>', index) == re.findall(r'<link[^>]*href=\"[^\"]+\"[^>]*>', updated)", "assert re.findall(r'<link[^>]*href=\"[^\"]+\"[^>]*>', index) == [tag for tag in re.findall(r'<link[^>]*href=\"[^\"]+\"[^>]*>', updated) if 'page-loading.css' not in tag]")
    code = code.replace("files = {'robots.txt': ROBOTS.encode(), 'sitemap.xml': SITEMAP.encode(), 'index.html': updated.encode()}", "files = {name:base64.b64decode(value) for name,value in ASSETS.items()}\nfiles['index.html'] = updated.encode()")
    code = code.replace("if exists: (backup/name).write_bytes((root/name).read_bytes())", "if exists:\n        (backup/name).parent.mkdir(parents=True,exist_ok=True)\n        (backup/name).write_bytes((root/name).read_bytes())")
    code = code.replace("    fd, name = tempfile.mkstemp", "    path.parent.mkdir(parents=True,exist_ok=True)\n    fd, name = tempfile.mkstemp")
    result = subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=15','-i',str(Path.home()/'.ssh/codex_cloudez_app33'),'app33@ip-45-79-2-160.cloudezapp.io','python3 -'],input='ASSETS = '+repr(assets)+'\n'+prepare+'\n'+code,text=True,encoding='utf-8',capture_output=True,check=True)
    record = json.loads(result.stdout)
    output = ROOT/'docs/records/2026-10-13-page-loading'
    output.mkdir(parents=True,exist_ok=True)
    (output/'deployment.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record))
