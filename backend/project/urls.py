import mimetypes
import re
from pathlib import Path

from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404, HttpResponse
from django.urls import include, path, re_path
from core.organic_search import public_category, public_events, public_home, public_business, public_map, public_sitemap, public_robots


def backoffice_index(request):
    index_path = Path(settings.BACKOFFICE_DIST_ROOT) / "index.html"
    if not index_path.is_file():
        raise Http404("Backoffice ainda nao foi publicado.")
    html = index_path.read_text(encoding="utf-8")
    html = re.sub(r'<meta name="robots"[^>]*>', '', html)
    html = html.replace('</head>', '<meta name="robots" content="noindex, nofollow" /></head>', 1)
    return HttpResponse(html, content_type="text/html; charset=utf-8", headers={"X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store"})


def backoffice_asset(request, asset_path):
    root = Path(settings.BACKOFFICE_DIST_ROOT).resolve()
    file_path = (root / "assets" / asset_path).resolve()
    if root not in file_path.parents or not file_path.is_file():
        raise Http404("Arquivo nao encontrado.")
    content_type, _ = mimetypes.guess_type(file_path.name)
    return FileResponse(file_path.open("rb"), content_type=content_type)


def service_worker(request):
    file_path = Path(settings.BACKOFFICE_DIST_ROOT) / "sw.js"
    if not file_path.is_file():
        raise Http404("Service worker ainda nao foi publicado.")
    response = FileResponse(file_path.open("rb"), content_type="text/javascript")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response

urlpatterns = [
    re_path(r"^eventos/?$", public_events),
    re_path(r"^categoria/(?P<slug>[-a-zA-Z0-9_]+)/?$", public_category),
    re_path(r"^mapa(?:/perto-de-mim)?/?$", public_map),
    path("", public_home),
    path("index.html", public_home),
    path("sitemap.xml", public_sitemap),
    path("robots.txt", public_robots),
    re_path(r"^empresa/(?P<slug>[-a-zA-Z0-9_]+)/?$", public_business),
    path("sw.js", service_worker),
    re_path(r"^assets/(?P<asset_path>.+)$", backoffice_asset),
    re_path(r"^backoffice(?:/.*)?$", backoffice_index),
    re_path(r"^anunciante(?:/.*)?$", backoffice_index),
    re_path(r"^area-do-anunciante(?:/.*)?$", backoffice_index),
    path("admin/", admin.site.urls),
    path("api/", include("core.urls")),
]
