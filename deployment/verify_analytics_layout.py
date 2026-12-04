"""Verify the production Analytics layout at notebook and desktop widths."""
import json
import os
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
SSH = [
    "ssh", "-P", "22122", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
    "-i", str(Path.home() / ".ssh/cloudez_gca_backend"),
    "gca-backend@ip-45-79-2-160.cloudezapp.io",
    "/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python -",
]
SETUP = r'''
import os,shlex,sys
from pathlib import Path
root=Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
for line in (root.parent/'.env').read_text().splitlines():
    key,sep,value=line.strip().removeprefix('export ').partition('=')
    if sep and key and not key.startswith('#'):
        parts=shlex.split(value,comments=True)
        if parts: os.environ[key.strip()]=parts[0]
os.chdir(root); sys.path.insert(0,str(root)); os.environ.setdefault('DJANGO_SETTINGS_MODULE','project.settings')
import django; django.setup()
'''
CREATE = r'''
import json
from django.contrib.auth import get_user_model,SESSION_KEY,BACKEND_SESSION_KEY,HASH_SESSION_KEY
from django.contrib.sessions.backends.db import SessionStore
user=get_user_model().objects.filter(is_active=True,is_staff=True).order_by('pk').first()
assert user is not None
session=SessionStore()
session[SESSION_KEY]=str(user.pk)
session[BACKEND_SESSION_KEY]='django.contrib.auth.backends.ModelBackend'
session[HASH_SESSION_KEY]=user.get_session_auth_hash()
session.set_expiry(600); session.save()
print(json.dumps({'session':session.session_key}))
'''


def remote(code):
    result = subprocess.run(SSH, input=SETUP + code, text=True, encoding="utf-8", capture_output=True, check=True)
    return json.loads(result.stdout)


if __name__ == "__main__":
    state = remote(CREATE)
    try:
        environment = dict(os.environ, GCA_VERIFY_SESSION=state["session"])
        subprocess.run(["node", "deployment/verify_analytics_layout.cjs"], cwd=ROOT, env=environment, check=True)
    finally:
        cleanup = "\nimport json\nfrom django.contrib.sessions.backends.db import SessionStore\nSessionStore(" + repr(state["session"]) + ").delete()\nprint(json.dumps({'temporary_session_removed':True}))\n"
        print(json.dumps(remote(cleanup)))
