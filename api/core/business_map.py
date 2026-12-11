"""Published business locations; visitor coordinates never reach this endpoint."""
import hashlib
import json
import os
import threading
import unicodedata
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache.backends.filebased import FileBasedCache
from django.db.models import Prefetch
from django.http import JsonResponse
from django.views.decorators.cache import cache_page
from django.views.decorators.http import require_GET

from .benefits import business_benefits
from .models import AdvertisingSubscription, Business
from .images import public_image_url
from .publication import public_businesses

_lock = threading.Lock()


def configuration():
    path = Path(settings.BASE_DIR) / '.env.maps'
    values = json.loads(path.read_text()) if path.is_file() else {}
    return {key: os.environ.get(key) or values.get(key, '') for key in ('GOOGLE_MAPS_API_KEY', 'GOOGLE_MAPS_MAP_ID')}


@require_GET
def map_config(request):
    config = configuration()
    # Maps JavaScript keys are public browser credentials, never server secrets.
    return JsonResponse({'key': config['GOOGLE_MAPS_API_KEY'], 'mapId': config['GOOGLE_MAPS_MAP_ID']}, headers={'Cache-Control': 'no-store'})


@cache_page(30)
@require_GET
def map_businesses(request):
    """Return only public listing fields needed by the map and its filters."""
    businesses = public_businesses().select_related('category').only(
        'id', 'slug', 'name', 'description', 'services_products', 'plan_type', 'public_subdomain',
        'category_id', 'category__slug', 'street', 'number', 'complement', 'neighborhood', 'city', 'state',
        'phone', 'phone_whatsapp', 'logo_image', 'image_url', 'is_featured', 'status',
    ).prefetch_related(
        'tags',
        Prefetch(
            'subscriptions',
            queryset=AdvertisingSubscription.objects.select_related('plan', 'advertiser').only(
                'id', 'business_id', 'status', 'start_date', 'end_date',
                'plan__id', 'plan__plan_type', 'plan__max_images', 'plan__max_ads', 'plan__featured',
                'plan__includes_coupons', 'plan__includes_marketing', 'plan__includes_custom_page', 'plan__is_active',
                'advertiser__id', 'advertiser__status',
            ).order_by('-start_date', '-pk'),
            to_attr='_benefit_subscriptions',
        ),
    )
    items = []
    for business in businesses:
        benefits = business_benefits(business)
        slug = business.slug
        items.append({
            'id': business.pk,
            'slug': slug,
            'name': business.name,
            'description': business.description,
            'services_products': business.services_products,
            'plan_type': benefits['plan_type'],
            'public_subdomain': business.public_subdomain if benefits['includes_custom_page'] else '',
            'benefits': benefits,
            'category': business.category.slug if business.category_id else None,
            'street': business.street,
            'number': business.number,
            'complement': business.complement,
            'neighborhood': business.neighborhood,
            'city': business.city,
            'state': business.state,
            'phone': business.phone,
            'phone_whatsapp': business.phone_whatsapp,
            'logo_image': public_image_url(business.logo_image or '', f'/api/businesses/{slug}/logo/', request),
            'image_url': public_image_url(business.image_url or '', f'/api/businesses/{slug}/cover/', request),
            'is_featured': business.is_featured and benefits['featured'],
            'status': business.status,
            'tag_names': [tag.name for tag in business.tags.all()],
        })
    return JsonResponse(items, safe=False)


def normalize(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.lower()) if not unicodedata.combining(c))


def locate(business, key, cache):
    if not business.street or not any(c.isdigit() for c in business.number):
        return None
    address = ', '.join([business.street + ', ' + business.number, business.neighborhood, business.city, business.state, 'Brasil'])
    cache_key = 'google-location-v1-' + hashlib.sha256(address.encode()).hexdigest()
    cached = cache.get(cache_key)
    if cached is not None:
        return cached or None
    # Shared filesystem lock prevents duplicate billable lookups across workers.
    lock_path = Path(cache._dir) / 'geocoding.lock'
    with _lock, lock_path.open('a') as stream:
        if os.name != 'nt':
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
        cached = cache.get(cache_key)
        if cached is not None:
            return cached or None
        url = 'https://maps.googleapis.com/maps/api/geocode/json?' + urlencode({'address': address, 'components': 'country:BR', 'language': 'pt-BR', 'key': key})
        try:
            with urlopen(Request(url), timeout=8) as response:
                data = json.load(response)
        except Exception:
            raise RuntimeError('geocoding_unavailable') from None
        if data.get('status') not in ('OK', 'ZERO_RESULTS'):
            raise RuntimeError('geocoding_unavailable')
        result = None
        for item in data.get('results', []):
            cities = [normalize(c['long_name']) for c in item['address_components'] if set(c['types']) & {'locality', 'administrative_area_level_2'}]
            if normalize(business.city) not in cities:
                continue
            geometry = item['geometry']
            if geometry.get('location_type') not in ('ROOFTOP', 'RANGE_INTERPOLATED'):
                continue
            point = geometry['location']
            result = {'lat': point['lat'], 'lng': point['lng'], 'approximate': geometry['location_type'] != 'ROOFTOP'}
            break
        # Expire Google coordinate caches within 30 days; address edits invalidate immediately.
        cache.set(cache_key, result or {}, timeout=29 * 86400 if result else 3600)
        return result


@require_GET
def map_locations(request):
    ids = request.GET.get('ids', '').split(',')
    if not 1 <= len(ids) <= 100 or any(not i.isdecimal() or len(i) > 18 for i in ids):
        return JsonResponse({'detail': 'Informe de 1 a 100 anunciantes.'}, status=400)
    key = configuration()['GOOGLE_MAPS_API_KEY']
    if not key:
        return JsonResponse({'detail': 'Mapa indisponível no momento.'}, status=503)
    cache = FileBasedCache(str(Path(settings.BASE_DIR).parent / 'business-map-cache'), {'OPTIONS': {'MAX_ENTRIES': 5000}})
    locations = {}
    try:
        for business in Business.objects.filter(pk__in=ids, status=Business.Status.ACTIVE).only('id', 'street', 'number', 'neighborhood', 'city', 'state'):
            locations[str(business.pk)] = locate(business, key, cache)
    except RuntimeError:
        return JsonResponse({'detail': 'Não foi possível consultar as localizações. Tente novamente.'}, status=503)
    return JsonResponse({'locations': locations}, headers={'Cache-Control': 'no-store'})
