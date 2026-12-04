"""Deploy the compact public map feed with file backups and live size checks."""
import base64
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.request

import publish_organic_search_v2 as release


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output/map-compact-endpoint-2026-11-27"
release.OUTPUT = OUTPUT


def patched_backend_sources():
    remote_code = (
        "ACCOUNT = 'gca-backend'\n" + release.REMOTE_COMMON + r'''
import base64, json
names = ['core/urls.py', 'core/views.py']
print(json.dumps({name: base64.b64encode((root/'www'/name).read_bytes()).decode() for name in names}))
'''
    )
    encoded = release.remote("gca-backend", remote_code)
    urls = base64.b64decode(encoded["core/urls.py"]).decode("utf-8")
    views = base64.b64decode(encoded["core/views.py"]).decode("utf-8")
    urls_nl = "\r\n" if "\r\n" in urls else "\n"
    views_nl = "\r\n" if "\r\n" in views else "\n"

    old_import = "from .business_map import map_config, map_locations" + urls_nl
    new_import = "from .business_map import map_businesses, map_config, map_locations" + urls_nl
    assert urls.count(old_import) == 1 and "map/businesses/" not in urls
    urls = urls.replace(old_import, new_import, 1)
    old_route = '    path("map/config/", map_config),' + urls_nl
    assert urls.count(old_route) == 1
    urls = urls.replace(old_route, old_route + '    path("map/businesses/", map_businesses),' + urls_nl, 1)

    old_cover = '''    @action(detail=True, methods=["get"], url_path="cover")
    def cover(self, request, slug=None):
        """Entrega capas Base64 como imagem separada e cacheavel."""
        business = self.get_object()
        return image_response(business.image_url)

'''.replace("\n", views_nl)
    new_logo = '''    @action(detail=True, methods=["get"], url_path="logo")
    def logo(self, request, slug=None):
        """Serve a logomarca separadamente para os marcadores do mapa."""
        business = self.get_object()
        return image_response(business.logo_image)

'''.replace("\n", views_nl)
    business_viewset = views[views.index("class BusinessViewSet("):views.index("class BackofficeBusinessViewSet(")]
    assert business_viewset.count(old_cover) == 1 and "def logo(" not in business_viewset
    views = views.replace(old_cover, old_cover + new_logo, 1)
    return {
        "www/core/business_map.py": (ROOT / "backend/core/business_map.py").read_bytes(),
        "www/core/urls.py": urls.encode("utf-8"),
        "www/core/views.py": views.encode("utf-8"),
    }


def read_json(url):
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read()
        status = response.status
    return {"status": status, "elapsed_ms": round((time.perf_counter() - started) * 1000),
            "bytes": len(payload), "data": json.loads(payload)}


def verify_live():
    base = "https://guiacomararaquara.com.br"
    full = read_json(base + "/api/businesses/")
    compact = read_json(base + "/api/map/businesses/")
    assert isinstance(full["data"], list) and isinstance(compact["data"], list)
    assert len(full["data"]) == len(compact["data"]) > 0
    assert {item["id"] for item in full["data"]} == {item["id"] for item in compact["data"]}
    assert compact["bytes"] < full["bytes"], "Compact map response did not reduce payload size"
    required = {"id", "slug", "name", "description", "services_products", "plan_type", "category",
                "street", "number", "neighborhood", "city", "state", "logo_image", "image_url", "tag_names"}
    assert all(required <= item.keys() for item in compact["data"])

    with urllib.request.urlopen(base + "/mapa/", timeout=20) as response:
        assert response.status == 200
        response.read()
    html = (ROOT / "frontend/dist/index.html").read_text(encoding="utf-8")
    entries = re.findall(r'<script[^>]+src="([^"]+\.js)"', html)
    assert entries, "Production build entrypoint not found"
    with (ROOT / "frontend/dist" / entries[0].lstrip("/")).open("rb") as stream:
        expected = hashlib.sha256(stream.read()).hexdigest()
    with urllib.request.urlopen(base + entries[0], timeout=20) as response:
        actual = hashlib.sha256(response.read()).hexdigest()
    assert expected == actual, "Production JavaScript entrypoint differs from the built map release"
    return {
        "full_businesses": {key: full[key] for key in ("status", "elapsed_ms", "bytes")},
        "compact_map_businesses": {key: compact[key] for key in ("status", "elapsed_ms", "bytes")},
        "payload_reduction_percent": round((1 - compact["bytes"] / full["bytes"]) * 100, 1),
        "business_count": len(compact["data"]),
        "same_public_business_ids": True,
        "map_page_http": 200,
        "frontend_entrypoint_matches_build": True,
    }


def main():
    assert not (OUTPUT / "backend-deployment.json").exists(), "Keep previous restoration records"
    OUTPUT.mkdir(parents=True, exist_ok=True)
    try:
        records = patched_backend_sources()
        release.install("gca-backend", records, "backend")
        release.publish_frontend(output=OUTPUT)
        checks = verify_live()
        (OUTPUT / "performance-verification.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
        print(json.dumps(checks), flush=True)
    except Exception:
        release.rollback()
        raise


if __name__ == "__main__":
    main()
