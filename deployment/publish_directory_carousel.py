"""Release directory pagination and featured carousel with reversible static deployment."""
from pathlib import Path
import subprocess
import sys
import publish_organic_search_v2 as release
ROOT = Path(__file__).resolve().parents[1]
release.OUTPUT = ROOT / 'docs/records/2026-10-15-directory-carousel-v2'
if '--rollback' in sys.argv:
    release.rollback()
else:
    release.OUTPUT.mkdir(parents=True, exist_ok=True)
    assert not (release.OUTPUT / 'deployment.json').exists()
    try:
        release.publish_frontend(output=release.OUTPUT)
        subprocess.run(['node', str(ROOT / 'deployment/verify_directory_carousel.cjs')], cwd=ROOT, check=True)
    except Exception:
        release.rollback()
        raise
