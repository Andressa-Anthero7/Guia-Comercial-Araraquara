from datetime import date, timedelta

from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from .metrics import MetricThrottle
from .models import Advertiser, BusinessAudienceSurvey


RETENTION_DAYS = 35
AUDIENCE_FIELDS = ("region", "profile", "age", "gender", "device", "source")

def _cleanup(today):
    if cache.add("business-audience-cleanup-" + today.isoformat(), True, timeout=86400):
        BusinessAudienceSurvey.objects.filter(day__lte=today - timedelta(days=RETENTION_DAYS)).delete()


@api_view(["POST"])
@throttle_classes([MetricThrottle])
def submit(request, business_ref):
    """The public audience questionnaire is suspended during privacy review."""
    _cleanup(timezone.localdate())
    return Response(
        {"detail": "Pesquisa de publico desativada durante revisao de privacidade."},
        status=status.HTTP_410_GONE,
    )


def _period(request):
    start_value, end_value = request.query_params.get("start"), request.query_params.get("end")
    if bool(start_value) != bool(end_value):
        return None, None, Response({"detail": "Informe as datas inicial e final."}, status=status.HTTP_400_BAD_REQUEST)
    if not start_value:
        end = timezone.localdate()
        return end - timedelta(days=29), end, None
    try:
        start, end = date.fromisoformat(start_value), date.fromisoformat(end_value)
    except ValueError:
        return None, None, Response({"detail": "Informe datas válidas no formato AAAA-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
    today = timezone.localdate()
    if start.isoformat() != start_value or end.isoformat() != end_value or start > end or end > today or (end - start).days > 365:
        return None, None, Response({"detail": "Período inválido. Use datas válidas, até hoje, em um intervalo de no máximo 366 dias."}, status=status.HTTP_400_BAD_REQUEST)
    return start, end, None


@api_view(["GET"])
def advertiser_report(request):
    """Hide survey data while the public audience questionnaire is suspended."""
    if not request.user.is_authenticated:
        return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
    advertiser = Advertiser.objects.filter(user=request.user, status=Advertiser.Status.ACTIVE).first()
    if advertiser is None:
        return Response({"detail": "No active advertiser profile is linked to this user."}, status=status.HTTP_404_NOT_FOUND)
    start, end, error = _period(request)
    if error:
        return error

    business_id = request.query_params.get("business_id")
    if business_id:
        if not business_id.isdecimal():
            return Response({"detail": "Invalid business."}, status=status.HTTP_400_BAD_REQUEST)
        if not advertiser.businesses.filter(pk=int(business_id)).exists():
            return Response({"detail": "Business does not belong to this advertiser."}, status=status.HTTP_404_NOT_FOUND)

    _cleanup(timezone.localdate())
    response = Response({
        "start": start.isoformat(), "end": end.isoformat(),
        "groups": {field: [] for field in AUDIENCE_FIELDS}, "has_data": False,
    })
    response["Cache-Control"] = "private, no-store"
    return response
