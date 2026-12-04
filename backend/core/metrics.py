from datetime import timedelta
import hashlib
import hmac

from django.conf import settings
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.throttling import SimpleRateThrottle

from .models import BusinessDailyMetric, BusinessDailyMetricVisitor

EVENTS = {"view", "whatsapp", "phone", "email", "website", "instagram", "map", "about", "reviews"}


class MetricThrottle(SimpleRateThrottle):
    scope = "business_metrics"
    rate = "60/min"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


def daily_visitor_hash(request, day=None):
    """Return a daily rotating HMAC for an opted-in anonymous session."""
    consent = request.session.get("gca_cookie_consent", {})
    if consent.get("version") != 3 or not consent.get("analytics"):
        return None
    session_key = request.session.session_key
    if not session_key:
        return None
    day = day or timezone.localdate()
    daily_key = hmac.new(settings.SECRET_KEY.encode(), day.isoformat().encode(), hashlib.sha256).digest()
    return hmac.new(daily_key, session_key.encode(), hashlib.sha256).hexdigest()


def record_unique_business_views(business_ids, visitor_hash, day=None):
    """Deduplicate a group of impressions and atomically increment daily views."""
    day = day or timezone.localdate()
    business_ids = sorted(set(business_ids))
    if not business_ids or not visitor_hash:
        return 0

    if cache.add("gca-metric-visitor-cleanup", True, timeout=86400):
        BusinessDailyMetricVisitor.objects.filter(day__lt=day - timedelta(days=35)).delete()

    with transaction.atomic():
        new_ids = []
        for business_id in business_ids:
            _, created = BusinessDailyMetricVisitor.objects.get_or_create(
                business_id=business_id,
                day=day,
                visitor_hash=visitor_hash,
            )
            if created:
                new_ids.append(business_id)

        if new_ids:
            table = connection.ops.quote_name(BusinessDailyMetric._meta.db_table)
            values = ", ".join(["(%s, %s, %s, 1)"] * len(new_ids))
            params = [value for business_id in new_ids for value in (business_id, day, "view")]
            with connection.cursor() as cursor:
                cursor.execute(
                    f"INSERT INTO {table} AS current_metric (business_id, day, event, count) VALUES {values} "
                    f"ON CONFLICT (business_id, day, event) DO UPDATE "
                    "SET count = current_metric.count + EXCLUDED.count",
                    params,
                )
    return len(new_ids)


def advertiser_metrics(businesses, start=None, end=None):
    end = end or timezone.localdate()
    start = start or end - timedelta(days=29)
    metrics = BusinessDailyMetric.objects.filter(business__in=businesses, day__range=(start, end))
    totals = list(metrics.values("business_id", "business__name", "event").annotate(count=Sum("count"))
                  .order_by("business_id", "event"))
    daily = list(metrics.values("day", "business_id", "business__name", "event").annotate(count=Sum("count"))
                 .order_by("day", "business_id", "event"))
    return {"start": start.isoformat(), "end": end.isoformat(), "totals": totals, "daily": daily}
