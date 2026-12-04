"""Run on API host after uploading email_scheduler.py to ~/operations/."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile

os.umask(0o077)
home = Path.home()
assert home.name == 'gca-backend'
root = Path('/srv/gca-backend.2d4f02a0.configr.cloud/www')
python = '/srv/gca-backend.2d4f02a0.configr.cloud/.virtualenv/3.12/bin/python'
ops = home / 'operations'
runner = ops / 'email_scheduler.py'
assert runner.is_file()
compile(runner.read_bytes(), str(runner), 'exec')
settings = root / 'project/settings.py'
config = home / '.config/gca/email-automation.json'
source = settings.read_text()
marker = '# GCA email automation control'
assert marker not in source, 'Already installed: inspect existing configuration'
block = '''
# GCA email automation control
with open('/home/gca-backend/.config/gca/email-automation.json', encoding='utf-8') as _gca_email_file:
    import json as _gca_email_json
    _gca_email_control = _gca_email_json.load(_gca_email_file)
GCA_EMAIL_EVENTS_ENABLED = _gca_email_control.get('events_enabled') is True
GCA_EMAIL_DELIVERY_ENABLED = _gca_email_control.get('delivery_enabled') is True
del _gca_email_file, _gca_email_json, _gca_email_control
'''
compile(source + block, str(settings), 'exec')
family = {}
for line in subprocess.check_output(['ps','-u',str(os.getuid()),'-o','pid=,ppid=,comm='],text=True).splitlines():
    pid, parent, name = line.split()
    if name == 'uwsgi': family[int(pid)] = int(parent)
masters = [pid for pid, parent in family.items() if parent not in family]
assert len(masters) == 1
prior = subprocess.run(['crontab','-l'],capture_output=True,text=True)
assert prior.returncode == 0 or 'no crontab' in prior.stderr.lower()
backup = Path(tempfile.mkdtemp(prefix='email-activation-', dir=home/'deploy-backups'))
shutil.copy2(settings, backup/'settings.py')
(backup/'crontab.txt').write_text(prior.stdout)
assert not config.exists()
entry = f'* * * * * {python} {runner} # gca-email-automation'
assert '# gca-email-automation' not in prior.stdout
try:
    config.write_text(json.dumps({'events_enabled':True,'delivery_enabled':True}))
    config.chmod(0o600)
    staged = settings.with_suffix('.py.email-activation')
    staged.write_text(source + block)
    shutil.copymode(settings, staged)
    staged.replace(settings)
    subprocess.run([python,str(runner)],check=True)
    subprocess.run(['crontab','-'],input=prior.stdout.rstrip()+'\n'+entry+'\n',text=True,check=True)
    assert entry in subprocess.check_output(['crontab','-l'],text=True)
    os.kill(masters[0], signal.SIGHUP)
except Exception:
    shutil.copy2(backup/'settings.py',settings)
    subprocess.run(['crontab','-'],input=prior.stdout,text=True,check=True)
    config.unlink(missing_ok=True)
    os.kill(masters[0],signal.SIGHUP)
    raise
print(json.dumps({'enabled':True,'backup':str(backup),'cron':entry,
                  'first_run':json.loads((ops/'email-last-run.json').read_text())}))
