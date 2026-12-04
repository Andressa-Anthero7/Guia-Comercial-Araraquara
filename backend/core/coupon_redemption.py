import re
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from .models import Coupon, CouponVoucher
from .views import CouponViewSet, active_advertiser_for


class ClaimThrottle(AnonRateThrottle):
    rate = "12/hour"


class ClaimInput(serializers.Serializer):
    customer_name = serializers.CharField(min_length=3, max_length=120)
    whatsapp = serializers.CharField(max_length=30)
    consent = serializers.BooleanField()

    def validate_whatsapp(self, value):
        digits = re.sub(r"\D", "", value)
        if len(digits) == 11:
            digits = "55" + digits
        if not re.fullmatch(r"55[1-9][0-9]9[0-9]{8}", digits):
            raise serializers.ValidationError("Informe um WhatsApp brasileiro com DDD e nove dígitos.")
        return digits

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError("Confirme o uso dos dados para identificar este cupom.")
        return value


def available(coupon):
    view = CouponViewSet()
    view.request = type("Request", (), {"query_params": {}})()
    return view.get_queryset().filter(pk=coupon.pk).exists()


def voucher_data(voucher):
    business = voucher.coupon.business
    expired = voucher.expires_at is not None and voucher.expires_at < timezone.localdate()
    state = "redeemed" if voucher.redeemed_at else "expired" if expired else "ready" if available(voucher.coupon) else "unavailable"
    return {
        "code": voucher.code, "customer_name": voucher.customer_name, "whatsapp": voucher.whatsapp,
        "title": voucher.offer_title, "description": voucher.offer_description,
        "business_name": business.name, "business_logo": business.logo_image,
        "expires_at": voucher.expires_at, "created_at": voucher.created_at,
        "redeemed_at": voucher.redeemed_at, "status": state,
    }


def private_response(data, status=200):
    response = Response(data, status=status)
    response["Cache-Control"] = "no-store, private"
    return response


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([ClaimThrottle])
def claim_coupon(request, coupon_id):
    view = CouponViewSet()
    view.request = request
    coupon = get_object_or_404(view.get_queryset(), pk=coupon_id)
    form = ClaimInput(data=request.data)
    form.is_valid(raise_exception=True)
    values = dict(form.validated_data)
    values.pop("consent")
    try:
        with transaction.atomic():
            # First statement acquires the offer write lock; concurrent claims cannot oversell.
            reserved = Coupon.objects.filter(pk=coupon.pk).filter(
                Q(quantity__isnull=True) | Q(issued_count__lt=F("quantity"))
            ).update(issued_count=F("issued_count") + 1)
            if not reserved:
                return private_response({"detail": "Os cupons desta oferta se esgotaram."}, 409)
            coupon.refresh_from_db()
            if not available(coupon):
                transaction.set_rollback(True)
                return private_response({"detail": "Esta oferta não está mais disponível."}, 409)
            voucher = CouponVoucher.objects.create(coupon=coupon, offer_title=coupon.title,
                offer_description=coupon.description, expires_at=coupon.expires_at, **values)
    except IntegrityError:
        return private_response({"detail": "Não foi possível emitir outro cupom para este WhatsApp nesta oferta. Consulte o estabelecimento."}, 409)
    return private_response(voucher_data(voucher), 201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def advertiser_vouchers(request):
    advertiser = active_advertiser_for(request)
    if advertiser is None:
        return private_response({"detail": "Acesso exclusivo do anunciante responsável."}, 403)
    vouchers = CouponVoucher.objects.filter(coupon__business__advertisers=advertiser).select_related("coupon__business").distinct()
    if request.method == "GET":
        query = request.query_params.get("q", "").strip()[:120]
        if query:
            digits = re.sub(r"\D", "", query)
            filters = Q(code__icontains=query.replace("-", "").replace(" ", "")) | Q(customer_name__icontains=query)
            if digits:
                filters |= Q(whatsapp__contains=digits)
            vouchers = vouchers.filter(filters)
        return private_response({"results": [voucher_data(v) for v in vouchers[:100]], "limit": 100})
    code = re.sub(r"[\s-]", "", str(request.data.get("code", ""))).upper()
    voucher = get_object_or_404(vouchers, code=code)
    if request.data.get("confirm") is not True:
        return private_response({"detail": "Confirme o resgate após conferir o cliente e a oferta."}, 400)
    if voucher_data(voucher)["status"] != "ready":
        return private_response({"detail": "Este cupom já foi utilizado ou não está disponível para resgate."}, 409)
    # Conditional update is atomic on SQLite and PostgreSQL, including simultaneous cashiers.
    changed = CouponVoucher.objects.filter(pk=voucher.pk, redeemed_at__isnull=True).update(
        redeemed_at=timezone.now(), redeemed_by=request.user)
    if not changed:
        return private_response({"detail": "Este cupom já foi resgatado em outro atendimento."}, 409)
    voucher.refresh_from_db()
    return private_response(voucher_data(voucher))
