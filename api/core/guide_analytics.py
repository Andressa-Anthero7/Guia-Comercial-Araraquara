from datetime import timedelta
import uuid

from django.core.cache import cache
from django.db.models import Avg, Count, F, Q, Value
from django.db.models.functions import Greatest
from django.shortcuts import render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from .metrics import MetricThrottle
from .models import GuideVisit


GROUPS = {
    "device": ("Dispositivo", {"mobile": "Celular", "tablet": "Tablet", "desktop": "Computador"}),
    "source": ("Origem da entrada", {"direct": "Direta ou sem referência", "search": "Buscadores", "social": "Redes sociais", "internal": "Próprio Guia", "other": "Outros sites"}),
}


def expire_visits():
    today = timezone.localdate()
    if cache.add("guide-visit-cleanup-" + today.isoformat(), True, timeout=86400):
        GuideVisit.objects.filter(day__lte=today - timedelta(days=35)).delete()


@api_view(["POST"])
@throttle_classes([MetricThrottle])
def collect(request):
    session = request.session
    consent = session.get("gca_cookie_consent", {})
    if consent.get("version") != 3 or not consent.get("analytics") or not session.session_key:
        return Response(status=204)
    data = request.data
    if not isinstance(data, dict):
        return Response(status=400)
    if any(field in data for field in ("region", "profile", "age")):
        return Response({"detail": "Pesquisa de perfil desativada."}, status=410)
    try:
        visit_id = uuid.UUID(str(data.get("visit")))
    except ValueError:
        return Response(status=400)
    seconds, acted = data.get("seconds"), data.get("acted")
    if type(seconds) is not int or not 0 <= seconds <= 86400 or type(acted) is not bool:
        return Response(status=400)
    for field, (_, labels) in GROUPS.items():
        raw = data.get(field, "")
        if not isinstance(raw, str) or (raw not in labels and (raw or field in ("device", "source"))):
            return Response(status=400)
    expire_visits()
    key = salted_hmac("guide-visit", f"{session.session_key}:{visit_id}", algorithm="sha256").hexdigest()
    visitor_hash = salted_hmac("guide-visitor", session.session_key, algorithm="sha256").hexdigest()
    visit, _ = GuideVisit.objects.get_or_create(key=key, defaults={
        "day": timezone.localdate(), "hour": timezone.localtime().hour, "visitor_hash": visitor_hash,
        "source": data["source"], "device": data["device"],
    })
    if not visit.visitor_hash:
        GuideVisit.objects.filter(pk=visit.pk, visitor_hash="").update(visitor_hash=visitor_hash)
    updates = {"seconds": Greatest(F("seconds"), Value(seconds))}
    if acted:
        updates["acted"] = True
    GuideVisit.objects.filter(pk=visit.pk).update(**updates)
    return Response(status=204)


@api_view(["GET"])
def report(request):
    if not request.user.is_staff:
        return Response(status=403)
    expire_visits()
    days = {"7": 7, "14": 14, "30": 30}.get(request.GET.get("days"), 7)
    today = timezone.localdate()
    visits = GuideVisit.objects.filter(day__range=(today - timedelta(days=days-1), today))
    totals = visits.aggregate(total=Count("pk"), passive=Count("pk", filter=Q(acted=False)),
                              active=Count("pk", filter=Q(acted=True)), seconds=Avg("seconds"))
    total = totals["total"]
    unique_visitors = visits.exclude(visitor_hash="").values("visitor_hash").distinct().count()
    groups = []
    for field, (title, labels) in GROUPS.items():
        counts = {row[field]: row["n"] for row in visits.values(field).annotate(n=Count("pk"))}
        groups.append((title, [(label, counts.get(key, 0)) for key, label in labels.items()]))
    daily = {row["day"]: row for row in visits.values("day").annotate(
        n=Count("pk"),
        visitors=Count("visitor_hash", filter=~Q(visitor_hash=""), distinct=True),
        active=Count("pk", filter=Q(acted=True)),
    )}
    series = []
    for offset in range(days):
        day = today - timedelta(days=offset)
        row = daily.get(day, {"n": 0, "visitors": 0, "active": 0})
        series.append((day, row["n"], row["visitors"], row["n"] - row["active"], row["active"]))
    response = render(request, "core/guide_report.html", {**totals, "unique_visitors": unique_visitors, "days": days, "groups": groups, "series": series,
        "mean": round(totals["seconds"] or 0), "percent": round(100 * totals["passive"] / total) if total else None})
    response["Cache-Control"] = "private, no-store"
    return response
