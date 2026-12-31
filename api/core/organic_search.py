"""Public HTML and discovery documents generated from published businesses."""
import json
import re
from pathlib import Path
from urllib.parse import urlencode
from xml.etree.ElementTree import Element, SubElement, tostring

from django.conf import settings
from django.db.models import Count, Exists, OuterRef, Q, Subquery
from django.utils import timezone
from django.http import Http404, HttpResponse, HttpResponsePermanentRedirect, HttpResponseRedirect
from django.template.loader import render_to_string

from .advertiser_access import local_portal_enabled
from .benefits import business_benefits
from .images import public_image_url
from .models import AdvertisingSubscription, Business, BusinessImage, Category, GuideSocialMediaSettings

ORIGIN = "https://guiacomararaquara.com.br"
PUBLIC_HOST = "guiacomararaquara.com.br"
TITLE = "Guia Comercial Araraquara | Comércios e serviços locais"
DESCRIPTION = "Encontre comércios, empresas e serviços em Araraquara. Consulte contatos, endereços, ofertas e avaliações no Guia Comercial Araraquara."
MIN_INDEXABLE_CATEGORY_BUSINESSES = 1
PUBLIC_FIELDS = ("id", "slug", "name", "description", "services_products", "street", "number",
                 "complement", "neighborhood", "city", "state", "postal_code", "phone",
                 "phone_whatsapp", "email", "website", "instagram", "opening_hours",
                 "category__name", "category__slug", "public_subdomain")


def businesses():
    # Do not fetch stored Base64 images or evaluate per-business rating queries.
    today = timezone.localdate()
    subscriptions = AdvertisingSubscription.objects.filter(business_id=OuterRef("pk"))
    current = subscriptions.filter(status="active", advertiser__status="active", plan__is_active=True,
        start_date__lte=today).filter(Q(end_date__isnull=True) | Q(end_date__gte=today)).order_by("-start_date", "-pk")
    return Business.objects.filter(status=Business.Status.ACTIVE).annotate(
        has_contract=Exists(subscriptions),
        current_plan=Subquery(current.values("plan__plan_type")[:1]),
        custom_page=Subquery(current.values("plan__includes_custom_page")[:1]),
    ).annotate(page_allowed=Q(has_contract=False, plan_type="paid") | Q(current_plan="paid", custom_page=True)
    ).values(*PUBLIC_FIELDS, "page_allowed")


def business_path(slug):
    return f"/empresa/{slug}/"


def host_subdomain(request):
    """Return the advertiser subdomain for a known public host, if present."""
    host = request.get_host().split(":")[0].lower().rstrip(".")
    suffix = "." + PUBLIC_HOST
    if host.endswith(suffix):
        subdomain = host[: -len(suffix)]
        if subdomain and subdomain != "www":
            return subdomain
    return ""


def uses_custom_subdomain(business):
    return bool(business.get("public_subdomain") and business.get("page_allowed"))


def business_canonical(business):
    if uses_custom_subdomain(business):
        return f"https://{business['public_subdomain']}.{PUBLIC_HOST}/"
    return ORIGIN + business_path(business["slug"])


def business_for_subdomain(request):
    subdomain = host_subdomain(request)
    if not subdomain:
        return None
    return businesses().filter(public_subdomain=subdomain).first()


def add_business_tags(records):
    """Attach tag names to SEO records with one query for any number of businesses."""
    records = list(records)
    if not records:
        return records
    tag_map = {record["id"]: [] for record in records}
    for business_id, tag_name in Business.objects.filter(
        pk__in=tag_map
    ).order_by("pk", "tags__name").values_list("pk", "tags__name"):
        if tag_name:
            tag_map[business_id].append(tag_name)
    for record in records:
        record["tags"] = tag_map[record["id"]]
    return records


SEO_BUSINESS_TYPES = {
    "advocacia": "Attorney",
    "advocacia-contabildade": "AccountingService",
    "contabildade": "AccountingService",
    "gastronomia": "Restaurant",
    "automotivo": "AutoDealer",
    "beleza": "BeautySalon",
    "odontologia": "Dentist",
    "veterinario": "VeterinaryCare",
    "imobiliaria": "RealEstateAgent",
    "pet-shop-banho-e-tosa": "PetStore",
}


def seo_text(*values):
    return " ".join(" ".join(str(value or "").split()) for value in values if value).strip()


def truncated_seo_text(text, limit=160):
    text = seo_text(text)
    if len(text) <= limit:
        return text
    return text[: limit - 3].rsplit(" ", 1)[0] + "…"


def business_seo_description(business):
    details = seo_text(business.get("description"), business.get("services_products"))
    if details:
        return truncated_seo_text(details)
    return truncated_seo_text(
        f'Conheça {business["name"]} em {business.get("city") or "Araraquara"}. '
        'Consulte endereço, contatos e serviços no Guia Comercial Araraquara.'
    )


def instagram_url(value):
    value = str(value or "").strip()
    if not value:
        return ""
    if value.startswith(("http://", "https://")):
        return value
    return "https://www.instagram.com/" + value.lstrip("@").strip("/") + "/"


def business_structured_data(business, canonical, image):
    """Build JSON-LD from the same public fields shown to visitors."""
    address = {
        "@type": "PostalAddress",
        "addressCountry": "BR",
    }
    if business["city"]:
        address["addressLocality"] = business["city"]
    if business["state"]:
        address["addressRegion"] = business["state"]
    street_address = " ".join(filter(None, [
        business["street"], business["number"], business["complement"],
    ]))
    if street_address:
        address["streetAddress"] = street_address
    if business["postal_code"]:
        address["postalCode"] = business["postal_code"]
    business_data = {
        "@type": SEO_BUSINESS_TYPES.get(business.get("category__slug"), "LocalBusiness"),
        "name": business["name"],
        "url": canonical,
        "address": address,
    }
    description = business_seo_description(business)
    if description:
        business_data["description"] = description
    if business["phone"] or business["phone_whatsapp"]:
        business_data["telephone"] = business["phone"] or business["phone_whatsapp"]
    if image:
        business_data["image"] = image
    topics = list(business["tags"])
    if business["services_products"]:
        topics.append(business["services_products"])
    if topics:
        business_data["knowsAbout"] = topics
    if business["email"]:
        business_data["email"] = business["email"]
    same_as = [value for value in (business.get("website"), instagram_url(business.get("instagram"))) if value]
    if same_as:
        business_data["sameAs"] = same_as
    if business.get("city"):
        business_data["areaServed"] = {"@type": "City", "name": business["city"]}
    data = {
        "@context": "https://schema.org",
        "@graph": [
            business_data,
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Início", "item": ORIGIN + "/"},
                    {"@type": "ListItem", "position": 2, "name": business["name"], "item": canonical},
                ],
            },
        ],
    }
    encoded = json.dumps(data, ensure_ascii=False)
    return encoded.replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")


SEO_CATEGORY_LABELS = {
    # Keep the existing catalog slug while correcting the public SEO wording.
    "advocacia-contabildade": "Advocacia e Contabilidade",
    "contabildade": "Contabilidade",
}


def category_label(category):
    return SEO_CATEGORY_LABELS.get(category.slug, category.name)


def category_path(slug):
    return f"/categoria/{slug}/"


def category_structured_data(category, canonical, records):
    item_list = []
    for position, business in enumerate(records, 1):
        item_list.append({
            "@type": "ListItem",
            "position": position,
            "name": business["name"],
            "url": ORIGIN + business_path(business["slug"]),
        })
    data = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "name": f"{category_label(category)} em Araraquara",
                "url": canonical,
                "isPartOf": {"@type": "WebSite", "name": "Guia Comercial Araraquara", "url": ORIGIN + "/"},
            },
            {"@type": "ItemList", "itemListElement": item_list},
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Início", "item": ORIGIN + "/"},
                    {"@type": "ListItem", "position": 2, "name": category_label(category), "item": canonical},
                ],
            },
        ],
    }
    encoded = json.dumps(data, ensure_ascii=False)
    return encoded.replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")


def event_structured_data(event):
    data = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": event.title,
        "url": ORIGIN + "/eventos/",
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": {
            "@type": "Place",
            "name": event.location or "Araraquara",
            "address": {"@type": "PostalAddress", "addressLocality": "Araraquara", "addressCountry": "BR"},
        },
    }
    if event.description:
        data["description"] = " ".join(event.description.split())
    if event.starts_at:
        data["startDate"] = event.starts_at.isoformat()
    if event.ends_at:
        data["endDate"] = event.ends_at.isoformat()
    encoded = json.dumps(data, ensure_ascii=False)
    return encoded.replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")


def _index():
    try:
        return (Path(settings.BACKOFFICE_DIST_ROOT) / "index.html").read_text(encoding="utf-8")
    except FileNotFoundError:
        raise Http404("Página ainda não publicada.")


def public_html(title, description, canonical, body, status=200, image="", hydrate=True, noindex=False):
    html = _index()
    html = re.sub(r"<!-- gca-organic-search:start -->.*?<!-- gca-organic-search:end -->", "", html, flags=re.S)
    html = re.sub(r"<title>.*?</title>", "", html, flags=re.S)
    html = re.sub(r'<meta\s+name=["\'](?:description|robots)["\'][^>]*>', "", html, flags=re.I)
    html = re.sub(r'<link\s+rel=["\']canonical["\'][^>]*>', "", html, flags=re.I)
    head = render_to_string("core/seo/head.html", dict(title=title, description=description, canonical=canonical, noindex=status != 200 or noindex, image=image, image_secure=image if image.startswith("https://") else ""))
    html = html.replace("</head>", head + "\n</head>", 1)
    html, count = re.subn(r'<div id="root"></div>', lambda _: '<div id="root">' + body + '</div>', html, count=1)
    if count != 1:
        raise RuntimeError("Public frontend must have exactly one empty root.")
    # The server-rendered body is the no-JavaScript fallback. Keep the React
    # entry point in the document for every public route so normal browsers
    # always replace that fallback with the interactive page.
    html = re.sub(r'<noscript data-gca-fallback>.*?</noscript>', "", html, flags=re.S)
    response = HttpResponse(html, status=status, content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache"
    if status != 200 or noindex:
        response["X-Robots-Tag"] = "noindex, follow"
    return response


def not_found():
    body = '<main data-gca-server-content><h1>Empresa não encontrada</h1><p>Esta empresa não está publicada neste endereço.</p><a href="/">Voltar ao guia</a></main>'
    return public_html("Empresa não encontrada | Guia Comercial Araraquara", "Empresa não encontrada no guia.", None, body, status=404)


def public_events(request):
    from .models import Event
    events = Event.objects.filter(is_published=True)
    body = render_to_string("core/seo/events.html", {
        "events": events,
        "structured_events": [event_structured_data(event) for event in events],
    })
    return public_html("Eventos em Araraquara | Guia Comercial Araraquara", "Confira eventos, feiras, shows e a programação cultural de Araraquara.", ORIGIN + "/eventos/", body)


def public_category(request, slug):
    category = Category.objects.filter(slug=slug, is_active=True).first()
    records = list(add_business_tags(businesses().filter(category__slug=slug).order_by("name"))) if category else []
    label = category_label(category) if category else slug.replace("-", " ").title()
    title = f"{label} em Araraquara | Guia Comercial Araraquara"
    description = (category.description.strip() if category else "") or (
        f"Encontre empresas de {label.lower()} em Araraquara. Consulte contatos, endereços, serviços e informações dos estabelecimentos locais."
    )
    if len(description) > 160:
        description = description[:157].rsplit(" ", 1)[0] + "…"
    canonical = ORIGIN + category_path(slug)
    body = render_to_string("core/seo/home.html", {
        "businesses": records,
        "categories": Category.objects.filter(is_active=True).order_by("order", "name"),
        "directory_title": f"{label} em Araraquara",
        "directory_description": description,
        "structured_data": category_structured_data(category, canonical, records) if category else "",
    })
    return public_html(title, description, canonical, body, noindex=not category or len(records) < MIN_INDEXABLE_CATEGORY_BUSINESSES)


def public_map(request):
    host = request.get_host().split(":")[0].lower()
    if host in ("guiacomararaquara.com.br", "www.guiacomararaquara.com.br"):
        return HttpResponse("Not found.", status=404, content_type="text/plain; charset=utf-8",
                            headers={"X-Robots-Tag": "noindex, follow", "Cache-Control": "no-store"})
    if host not in ("localhost", "127.0.0.1", "[::1]", "testserver"):
        return HttpResponse(_index(), content_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})
    nearby = request.path.rstrip("/").endswith("/perto-de-mim")
    path = "/mapa/perto-de-mim/" if nearby else "/mapa/"
    if request.path != path:
        suffix = "?" + request.GET.urlencode() if request.GET else ""
        return HttpResponsePermanentRedirect(ORIGIN + path + suffix)
    title = "Perto de mim | Mapa de anunciantes de Araraquara" if nearby else "Mapa de anunciantes | Guia Comercial Araraquara"
    description = "Encontre anunciantes próximos à sua localização em Araraquara." if nearby else "Explore no mapa os comércios e serviços de Araraquara."
    body = (
        '<main data-gca-server-content style="max-width:1100px;margin:2rem auto;padding:1rem;font-family:system-ui,sans-serif">'
        f'<h1>{title}</h1><p>{description}</p>'
        '<p>Ative a localização no navegador para encontrar anunciantes próximos ou explore o mapa de Araraquara.</p>'
        '<p><a href="/mapa/">Ver mapa de anunciantes</a> · <a href="/mapa/perto-de-mim/">Perto de mim</a></p>'
        '</main>'
    )
    return public_html(title, description, ORIGIN + path, body)


def business_share_image(request, slug):
    business = Business.objects.filter(slug=slug, status=Business.Status.ACTIVE).only("id", "slug", "image_url").first()
    if not business:
        return ""
    image = None
    if business_benefits(business)["max_images"]:
        image = BusinessImage.objects.filter(business_id=business.pk).order_by("order", "pk").values("pk", "image").first()
    if image:
        value = image["image"]
        path = f"/api/businesses/{slug}/images/{image['pk']}/"
    else:
        value = business.image_url
        path = f"/api/businesses/{slug}/cover/"
    if not value:
        return ""
    url = public_image_url(value, path, request)
    if not url.startswith(("http://", "https://")):
        url = request.build_absolute_uri(url)
    return url


def business_public_page(request, business, canonical):
    business = add_business_tags([business])[0]
    category = SEO_CATEGORY_LABELS.get(business.get("category__slug"), business["category__name"])
    business["category_seo_name"] = category
    title = f'{business["name"]} | {category} em {business["city"]} | Guia Comercial Araraquara' if category else f'{business["name"]} em {business["city"]} | Guia Comercial Araraquara'
    description = business_seo_description(business)
    digits = re.sub(r"\D", "", business["phone_whatsapp"])
    if len(digits) in (10, 11):
        digits = "55" + digits
    business["whatsapp_url"] = "https://wa.me/" + digits if digits else ""
    business["map_url"] = "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": ", ".join(filter(None, [business["name"], business["street"], business["number"], business["city"], business["state"]]))})
    image = business_share_image(request, business["slug"])
    business["structured_data"] = business_structured_data(business, canonical, image)
    body = render_to_string("core/seo/business.html", {"business": business})
    # Keep the SEO body in the initial HTML for crawlers and no-JavaScript
    # clients, but always leave the React entry point in place.  Removing it
    # for businesses without the paid custom-page entitlement made the public
    # directory URL render as unstyled raw text in regular browsers.
    return public_html(title, description, canonical, body, image=image)


def public_home(request):
    subdomain_business = business_for_subdomain(request)
    if subdomain_business:
        canonical = business_canonical(subdomain_business)
        if not uses_custom_subdomain(subdomain_business):
            return HttpResponsePermanentRedirect(canonical)
        if request.path != "/":
            return HttpResponsePermanentRedirect(canonical)
        return business_public_page(request, subdomain_business, canonical)
    # Unknown customer subdomains keep their dedicated React pages and existing behavior.
    if request.get_host().split(":")[0].lower() not in (PUBLIC_HOST, "www." + PUBLIC_HOST, "localhost", "127.0.0.1", "testserver"):
        return HttpResponse(_index(), content_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})
    if "empresa" in request.GET:
        reference = request.GET.get("empresa", "")
        business = businesses().filter(slug=reference).first()
        if not business and reference.isdecimal() and len(reference) <= 19 and int(reference) < 2**63:
            business = businesses().filter(pk=reference).first()
        if not business:
            return not_found()
        query = request.GET.copy()
        query.pop("empresa", None)
        suffix = "?" + query.urlencode() if query else ""
        return HttpResponsePermanentRedirect(ORIGIN + business_path(business["slug"]) + suffix)
    if "visualizar" in request.GET:
        reference = request.GET.get("visualizar", "")
        business = businesses().filter(slug=reference).first()
        if not business and reference.isdecimal() and len(reference) <= 19 and int(reference) < 2**63:
            business = businesses().filter(pk=reference).first()
        if not business:
            return not_found()
        query = request.GET.copy()
        query.pop("visualizar", None)
        suffix = "?" + query.urlencode() if query else ""
        return HttpResponsePermanentRedirect(ORIGIN + business_path(business["slug"]) + suffix)
    if request.path == "/index.html":
        suffix = "?" + request.GET.urlencode() if request.GET else ""
        return HttpResponsePermanentRedirect(ORIGIN + "/" + suffix)
    if request.GET.get("subdomain"):
        # Preserve the existing preview without suggesting it as a public page.
        html = _index().replace("</head>", '<meta name="robots" content="noindex, follow" /></head>', 1)
        return HttpResponse(html, headers={"X-Robots-Tag": "noindex, follow", "Cache-Control": "no-store"})
    public_businesses = add_business_tags(businesses())
    category_counts = {}
    for business in public_businesses:
        if business.get("category__name"):
            category_counts[business["category__name"]] = category_counts.get(business["category__name"], 0) + 1
    public_categories = [category for category in Category.objects.filter(is_active=True).order_by("order", "name")
                        if category_counts.get(category.name, 0) >= 2]
    body = render_to_string("core/seo/home.html", {"businesses": public_businesses, "categories": public_categories})
    guide_settings = GuideSocialMediaSettings.objects.get(pk=1)
    image = public_image_url(guide_settings.cover_image, "/api/social-media/cover/", request) if guide_settings.cover_image else ""
    return public_html(TITLE, guide_settings.share_text or DESCRIPTION, ORIGIN + "/", body, image=image)


def public_business(request, slug):
    business = businesses().filter(slug=slug).first()
    if not business:
        return not_found()
    canonical = business_canonical(business)
    if uses_custom_subdomain(business):
        suffix = "?" + request.GET.urlencode() if request.GET else ""
        return HttpResponsePermanentRedirect(canonical + suffix)
    if not request.path.endswith("/"):
        suffix = "?" + request.GET.urlencode() if request.GET else ""
        target = canonical if uses_custom_subdomain(business) else ORIGIN + business_path(slug)
        return HttpResponsePermanentRedirect(target + suffix)
    return business_public_page(request, business, canonical)


def public_sitemap(request):
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    root = Element("urlset", xmlns=namespace)
    subdomain_business = business_for_subdomain(request)
    if subdomain_business:
        SubElement(SubElement(root, "url"), "loc").text = business_canonical(subdomain_business)
        return HttpResponse(tostring(root, encoding="utf-8", xml_declaration=True), content_type="application/xml; charset=utf-8", headers={"Cache-Control": "no-cache"})
    SubElement(SubElement(root, "url"), "loc").text = ORIGIN + "/"
    SubElement(SubElement(root, "url"), "loc").text = ORIGIN + "/eventos/"
    category_business_count = Count("businesses", filter=Q(businesses__status=Business.Status.ACTIVE))
    for category in Category.objects.filter(is_active=True).annotate(public_business_count=category_business_count).filter(public_business_count__gte=MIN_INDEXABLE_CATEGORY_BUSINESSES).order_by("slug"):
        SubElement(SubElement(root, "url"), "loc").text = ORIGIN + category_path(category.slug)
    for business in businesses().order_by("slug"):
        if not uses_custom_subdomain(business):
            SubElement(SubElement(root, "url"), "loc").text = ORIGIN + business_path(business["slug"])
    # No fabricated lastmod: related contacts/images may change independently.
    return HttpResponse(tostring(root, encoding="utf-8", xml_declaration=True), content_type="application/xml; charset=utf-8", headers={"Cache-Control": "no-cache"})


def public_robots(request):
    # Management HTML is crawlable so engines can read its noindex directives.
    host = request.get_host().split(":")[0].lower()
    sitemap_origin = f"https://{host}" if host.endswith("." + PUBLIC_HOST) else ORIGIN
    text = f"User-agent: *\nAllow: /\nDisallow: /api/backoffice/\nDisallow: /api/advertiser/\nDisallow: /api/auth/\n\nSitemap: {sitemap_origin}/sitemap.xml\n"
    return HttpResponse(text, content_type="text/plain; charset=utf-8", headers={"Cache-Control": "no-cache"})


class AdministrativeNoIndexMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if re.match(r"^/(?:anunciante|area-do-anunciante|api/(?:advertiser|auth/(?:advertiser|password-reset)))(?:/|$)", request.path_info):
            if not local_portal_enabled() or request.get_host().split(":")[0] not in {"localhost", "127.0.0.1", "testserver"}:
                return HttpResponse("Not found.", status=404, content_type="text/plain",
                                    headers={"X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store"})
        response = self.get_response(request)
        if re.match(r"^/(?:backoffice|anunciante|area-do-anunciante|admin)(?:/|$)", request.path):
            response["X-Robots-Tag"] = "noindex, nofollow"
            response["Cache-Control"] = "no-store"
        return response
