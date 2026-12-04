"""Release event uploads using the project's migration and backup procedure."""
import hashlib
import json
from pathlib import Path
from publish_coupon_redemption import main as publish_api
from publish_frontend import main as publish_frontend

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT/'docs/records/2026-10-13-event-uploads'
FILES = ['core/models.py','core/serializers.py','core/views.py',
         'core/migrations/0021_event_image_gallery.py','core/migrations/0022_event_address.py',
         'core/migrations/0023_event_address_and_action.py']


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True,exist_ok=True)
    baseline = {}
    for name in ('models.py','serializers.py','views.py'):
        content = (ROOT/'output/events-upload/before'/name).read_bytes().replace(b'\r\n',b'\n')
        baseline['core/'+name] = hashlib.sha256(content).hexdigest()
    (OUTPUT/'baseline.json').write_text(json.dumps(baseline,indent=2),encoding='utf-8')
    publish_api(output=OUTPUT,files=FILES,migration_target='0023')
    publish_frontend(output=OUTPUT)
