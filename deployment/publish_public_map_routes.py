"""Publish direct public map routes with frontend, backend, and nginx backups."""
from pathlib import Path
import urllib.request

import publish_organic_search_v2 as release


ROOT = Path(__file__).resolve().parents[1]
release.OUTPUT = ROOT / "output/public-map-routes-2026-11-27"


def verify_routes():
    for path in ("/mapa/", "/mapa/perto-de-mim/"):
        with urllib.request.urlopen("https://guiacomararaquara.com.br" + path, timeout=15) as response:
            html = response.read()
            assert response.status == 200
            assert b"data-gca-server-content" in html
            assert ("https://guiacomararaquara.com.br" + path).encode() in html


def main():
    release.OUTPUT.mkdir(parents=True, exist_ok=True)
    assert not (release.OUTPUT / "backend-deployment.json").exists(), "Keep previous restoration records."
    backend = {
        "www/core/organic_search.py": (ROOT / "backend/core/organic_search.py").read_bytes(),
        "www/project/urls.py": (ROOT / "backend/project/urls.py").read_bytes(),
    }
    nginx = {
        "etc/nginx/conf.d/gca-portal-routes.conf": (ROOT / "deployment/nginx-portal-routes.conf").read_bytes(),
        "etc/nginx/conf.d/gca-organic-search.conf": (ROOT / "deployment/nginx-organic-search.conf").read_bytes(),
    }
    try:
        release.install("gca-backend", backend, "backend")
        release.publish_frontend(output=release.OUTPUT)
        release.install("app33", nginx, "nginx")
        verify_routes()
    except Exception:
        release.rollback()
        raise


if __name__ == "__main__":
    main()
