"""Publish larger batched map-location requests with coordinated backups."""
from pathlib import Path

import publish_organic_search_v2 as release


ROOT = Path(__file__).resolve().parents[1]
release.OUTPUT = ROOT / "output/business-map-load-optimization-2026-11-27"


def main():
    release.OUTPUT.mkdir(parents=True, exist_ok=True)
    assert not (release.OUTPUT / "backend-deployment.json").exists(), "Keep previous restoration records."
    payload = {"www/core/business_map.py": (ROOT / "backend/core/business_map.py").read_bytes()}
    try:
        release.install("gca-backend", payload, "backend")
        release.publish_frontend(output=release.OUTPUT)
    except Exception:
        release.rollback()
        raise


if __name__ == "__main__":
    main()
