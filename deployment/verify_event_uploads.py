import json
import os
import subprocess
from verify_backoffice_performance import ROOT, PREPARE, remote

if __name__ == '__main__':
    state=remote(PREPARE)
    try:
        print(json.dumps({'business_listing':state['metrics']}),flush=True)
        subprocess.run(['node','deployment/verify_event_uploads.cjs'],cwd=ROOT,
                       env=dict(os.environ,GCA_VERIFY_SESSION=state['session']),check=True)
    finally:
        print(json.dumps(remote("\nfrom django.contrib.sessions.backends.db import SessionStore\nSessionStore("+repr(state['session'])+").delete()\nprint(json.dumps({'temporary_session_removed':True}))\n")))
