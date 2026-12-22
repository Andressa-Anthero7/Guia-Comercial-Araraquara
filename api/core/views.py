from django.contrib.auth import authenticate, get_user_model, login, logout
from datetime import date, timedelta
import hashlib
import os
import unicodedata
from urllib.parse import parse_qs, urlsplit
from django.core.cache import cache
from django.db.models import Case, Count, DecimalField, ExpressionWrapper, F, IntegerField, Prefetch, Q, Sum, When
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from django.views.decorators.vary import vary_on_headers
from .management import ManagedWritesMixin
from .images import image_response, PublicImageField
from .publication import public_businesses
from .metrics import EVENTS, MetricThrottle, advertiser_metrics, daily_visitor_hash, record_unique_business_views
from .benefits import business_benefits, businesses_with_coupons

from .models import (
    Advertiser,
    AdvertisingPlan,
    AdvertisingSubscription,
    Advertisement,
    Business,
    BusinessDailyMetric,
    BusinessHourlyMetric,
    BusinessFeaturedExposure,
    BackofficeNotification,
    Category,
    Coupon,
    Event,
    FeaturedDirectoryRotation,
    GuideVisit,
    Invoice,
    PushSubscription,
    Review,
    UsefulNumber,
)
from .serializers import (
    BackofficeBusinessSerializer,
    BackofficeCouponSerializer,
    BackofficeEventSerializer,
    BackofficeUsefulNumberSerializer,
    BusinessDirectorySerializer,
    BusinessSerializer,
    CategorySerializer,
    CouponSerializer,
    EventSerializer,
    ReviewSerializer,
    UsefulNumberSerializer,
    AdvertiserSerializer,
    AdvertisingPlanSerializer,
    AdvertisingSubscriptionSerializer,
    AdvertisementSerializer,
    InvoiceSerializer,
    BackofficeNotificationSerializer,
    PushSubscriptionSerializer,
)


@api_view(["GET"])
def health_check(request):
    return Response({"status": "ok", "service": "Guia Comercial Araraquara API"})


@api_view(["GET", "POST"])
def cookie_consent(request):
    """Store only the visitor's cookie choices in the server-side session."""
    if request.method == "GET":
        response = Response({"consent": request.session.get("gca_cookie_consent")})
        response["Cache-Control"] = "private, no-store"
        return response

    analytics = request.data.get("analytics")
    marketing = request.data.get("marketing")
    external = request.data.get("external", False)
    if not isinstance(analytics, bool) or not isinstance(marketing, bool) or not isinstance(external, bool):
        return Response({"detail": "Informe as preferencias de analytics, marketing e integrações externas."}, status=status.HTTP_400_BAD_REQUEST)
    consent = {"version": 3, "analytics": analytics, "marketing": marketing, "external": external}
    request.session["gca_cookie_consent"] = consent
    request.session.save()
    response = Response({"consent": consent})
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET"])
@ensure_csrf_cookie
def csrf_cookie(request):
    return Response({"csrf": "set"})


@api_view(["POST"])
def backoffice_login(request):
    username = request.data.get("username", "")
    password = request.data.get("password", "")
    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_staff:
        return Response(
            {"detail": "Usuario ou senha invalidos."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    login(request, user)
    return Response({
        "is_authenticated": True,
        "is_backoffice": True,
        "is_superuser": user.is_superuser,
        "username": user.get_username(),
        "name": user.get_full_name(),
        "email": user.email,
    })


@api_view(["POST"])
def backoffice_logout(request):
    logout(request)
    return Response({"is_authenticated": False, "is_backoffice": False})


@api_view(["GET"])
def backoffice_session(request):
    user = request.user
    is_advertiser = (
        user.is_authenticated
        and Advertiser.objects.filter(user=user, status=Advertiser.Status.ACTIVE).exists()
    )
    return Response(
        {
            "is_authenticated": user.is_authenticated,
            "is_backoffice": user.is_authenticated and user.is_staff,
            "is_superuser": user.is_authenticated and user.is_superuser,
            "is_advertiser": is_advertiser,
            "username": user.get_username() if user.is_authenticated else "",
            "name": user.get_full_name() if user.is_authenticated else "",
            "email": user.email if user.is_authenticated else "",
        }
    )


def active_advertiser_for(request):
    if not request.user.is_authenticated:
        return None
    return Advertiser.objects.filter(
        user=request.user,
        status=Advertiser.Status.ACTIVE,
    ).prefetch_related("businesses").first()


@api_view(["POST"])
def advertiser_login(request):
    username = request.data.get("username", "")
    password = request.data.get("password", "")
    user = authenticate(request, username=username, password=password)
    advertiser = (
        Advertiser.objects.filter(user=user, status=Advertiser.Status.ACTIVE).first()
        if user is not None
        else None
    )
    if advertiser is None:
        return Response(
            {"detail": "Usuario ou senha invalidos para a area do anunciante."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    login(request, user)
    return Response({
        "is_authenticated": True,
        "is_backoffice": user.is_staff,
        "is_superuser": user.is_superuser,
        "is_advertiser": True,
        "username": user.get_username(),
        "name": user.get_full_name() or advertiser.contact_name or advertiser.name,
        "email": user.email,
    })


@api_view(["GET"])
def finance_summary(request):
    if not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)

    today = timezone.localdate()
    invoices = Invoice.objects.exclude(status=Invoice.Status.CANCELLED)
    open_invoices = invoices.filter(status__in=[Invoice.Status.OPEN, Invoice.Status.OVERDUE])
    overdue = open_invoices.filter(Q(status=Invoice.Status.OVERDUE) | Q(due_date__lt=today))
    due_soon = invoices.filter(status=Invoice.Status.OPEN, due_date__gte=today, due_date__lte=today + timedelta(days=7))
    paid_this_month = invoices.filter(
        status=Invoice.Status.PAID,
        paid_at__year=today.year,
        paid_at__month=today.month,
    )
    for invoice in overdue[:25]:
        BackofficeNotification.objects.get_or_create(
            unique_key=f"invoice-overdue-{invoice.pk}-{invoice.due_date}",
            defaults={
                "kind": BackofficeNotification.Kind.FINANCE,
                "title": "Cobranca vencida",
                "message": (
                    f"{invoice.subscription.advertiser.name} possui uma cobranca "
                    f"vencida em {invoice.due_date:%d/%m/%Y}."
                ),
                "url": "/backoffice/financeiro",
            },
        )

    def total(queryset):
        values = queryset.aggregate(
            amount=Sum("amount"), discount=Sum("discount"), late_fee=Sum("late_fee")
        )
        return (
            (values["amount"] or 0)
            - (values["discount"] or 0)
            + (values["late_fee"] or 0)
        )

    return Response({
        "active_advertisers": Advertiser.objects.filter(status=Advertiser.Status.ACTIVE).count(),
        "active_subscriptions": AdvertisingSubscription.objects.filter(
            status=AdvertisingSubscription.Status.ACTIVE
        ).count(),
        "open_amount": total(open_invoices),
        "overdue_amount": total(overdue),
        "overdue_count": overdue.count(),
        "due_soon_count": due_soon.count(),
        "received_this_month": total(paid_this_month),
    })


@api_view(["GET"])
def backoffice_dashboard_summary(request):
    """Return only the aggregate values needed by the staff dashboard."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)

    today = timezone.localdate()
    business_counts = Business.objects.aggregate(
        total_businesses=Count("pk"),
        paid_businesses=Count("pk", filter=Q(plan_type=Business.PlanType.PAID)),
        pending_businesses=Count("pk", filter=Q(status=Business.Status.PENDING)),
    )
    overdue_filter = Q(status=Invoice.Status.OVERDUE) | Q(
        status=Invoice.Status.OPEN, due_date__lt=today
    )
    invoice_total = ExpressionWrapper(
        F("amount") - F("discount") + F("late_fee"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )
    invoice_counts = Invoice.objects.filter(
        status__in=[Invoice.Status.OPEN, Invoice.Status.OVERDUE]
    ).aggregate(
        open_count=Count("pk"),
        open_amount=Sum(invoice_total),
        overdue_count=Count("pk", filter=overdue_filter),
        overdue_amount=Sum(invoice_total, filter=overdue_filter),
    )
    return Response({
        **business_counts,
        "published_businesses": public_businesses().count(),
        "pending_reviews": Review.objects.filter(is_approved=False).count(),
        "ads_in_review": Advertisement.objects.filter(status=Advertisement.Status.REVIEW).count(),
        "open_count": invoice_counts["open_count"],
        "open_amount": invoice_counts["open_amount"] or 0,
        "overdue_count": invoice_counts["overdue_count"],
        "overdue_amount": invoice_counts["overdue_amount"] or 0,
    })


@api_view(["GET"])
def backoffice_analytics(request):
    """Return site-wide daily business metrics to staff only."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    end_value = request.query_params.get("end")
    start_value = request.query_params.get("start")
    try:
        end = date.fromisoformat(end_value) if end_value else timezone.localdate()
        start = date.fromisoformat(start_value) if start_value else end - timedelta(days=29)
    except ValueError:
        return Response({"detail": "Informe as datas no formato AAAA-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
    if start > end or (end - start).days > 365:
        return Response({"detail": "O período deve ter até 366 dias e a data inicial não pode passar da final."}, status=status.HTTP_400_BAD_REQUEST)

    metrics = BusinessDailyMetric.objects.filter(day__range=(start, end))
    totals = list(metrics.values("business_id", "business__name", "event").annotate(count=Sum("count")).order_by("business__name", "event"))
    daily = list(metrics.values("day", "business_id", "business__name", "event").annotate(count=Sum("count")).order_by("day", "business__name", "event"))
    guide_daily = list(GuideVisit.objects.filter(day__range=(start, end)).values("day").annotate(
        visits=Count("pk"),
        unique_visitors=Count("visitor_hash", filter=~Q(visitor_hash=""), distinct=True),
    ).order_by("day"))
    businesses = list(Business.objects.order_by("name").values("id", "name", "slug"))
    return Response({
        "start": start.isoformat(),
        "end": end.isoformat(),
        "totals": totals,
        "daily": daily,
        "guide_daily": guide_daily,
        "businesses": businesses,
    })


@api_view(["GET"])
def backoffice_analytics_hourly(request):
    """Return hourly business metrics for today (staff only)."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    today = timezone.localdate()
    business_id = request.query_params.get("business_id")

    metrics = BusinessHourlyMetric.objects.filter(day=today)
    if business_id:
        try:
            metrics = metrics.filter(business_id=int(business_id))
        except ValueError:
            return Response({"detail": "business_id inválido."}, status=status.HTTP_400_BAD_REQUEST)

    hourly = list(metrics.values("hour", "event").annotate(count=Sum("count")).order_by("hour", "event"))
    guide_hourly = list(GuideVisit.objects.filter(day=today, hour__isnull=False).values("hour").annotate(
        visits=Count("pk"),
        unique_visitors=Count("visitor_hash", filter=~Q(visitor_hash=""), distinct=True),
    ).order_by("hour"))
    response = Response({
        "date": today.isoformat(),
        "hourly": hourly,
        "guide_hourly": guide_hourly,
    })
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET"])
def advertiser_portal(request):
    """Self-service data for the authenticated advertiser linked to the account."""
    if not request.user.is_authenticated:
        return Response({"detail": "Autenticacao necessaria."}, status=status.HTTP_401_UNAUTHORIZED)
    advertiser = active_advertiser_for(request)
    if not advertiser:
        return Response({"detail": "Nenhum perfil de anunciante vinculado a este usuario."}, status=status.HTTP_404_NOT_FOUND)
    businesses = advertiser.businesses.prefetch_related("advertisements", "coupons")
    return Response({
        "advertiser": AdvertiserSerializer(advertiser).data,
        "businesses": BackofficeBusinessSerializer(businesses, many=True, context={"advertiser_portal": True}).data,
        "advertisements": AdvertisementSerializer(Advertisement.objects.filter(business__in=businesses), many=True).data,
        "coupons": BackofficeCouponSerializer(Coupon.objects.filter(business__in=businesses), many=True).data,
        "subscriptions": AdvertisingSubscriptionSerializer(AdvertisingSubscription.objects.filter(advertiser=advertiser), many=True).data,
        "invoices": InvoiceSerializer(Invoice.objects.filter(subscription__advertiser=advertiser), many=True).data,
        "metrics": advertiser_metrics(businesses),
    })


@api_view(["GET"])
def advertiser_analytics(request):
    """Return daily analytics limited to the authenticated advertiser's businesses."""
    if not request.user.is_authenticated:
        return Response({"detail": "Autenticacao necessaria."}, status=status.HTTP_401_UNAUTHORIZED)
    advertiser = active_advertiser_for(request)
    if not advertiser:
        return Response({"detail": "Nenhum perfil de anunciante vinculado a este usuario."}, status=status.HTTP_404_NOT_FOUND)

    start_value = request.query_params.get("start")
    end_value = request.query_params.get("end")
    if bool(start_value) != bool(end_value):
        return Response({"detail": "Informe as datas inicial e final."}, status=status.HTTP_400_BAD_REQUEST)
    if start_value and end_value:
        try:
            start = date.fromisoformat(start_value)
            end = date.fromisoformat(end_value)
        except ValueError:
            return Response({"detail": "Informe datas válidas no formato AAAA-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        if start.isoformat() != start_value or end.isoformat() != end_value:
            return Response({"detail": "Informe datas válidas no formato AAAA-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        today = timezone.localdate()
        if start > end:
            return Response({"detail": "A data inicial deve ser anterior à data final."}, status=status.HTTP_400_BAD_REQUEST)
        if end > today:
            return Response({"detail": "A data final não pode ser futura."}, status=status.HTTP_400_BAD_REQUEST)
        if (end - start).days > 365:
            return Response({"detail": "O período máximo é de 366 dias."}, status=status.HTTP_400_BAD_REQUEST)
    else:
        end = timezone.localdate()
        start = end - timedelta(days=29)

    return Response(advertiser_metrics(advertiser.businesses.all(), start=start, end=end))


@api_view(["PATCH"])
def advertiser_profile(request):
    advertiser = active_advertiser_for(request)
    if advertiser is None:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    allowed_fields = {"name", "document", "contact_name", "email", "phone", "billing_email"}
    serializer = AdvertiserSerializer(
        advertiser,
        data={key: value for key, value in request.data.items() if key in allowed_fields},
        partial=True,
    )
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(["PATCH"])
@transaction.atomic
def advertiser_business(request, slug):
    advertiser = active_advertiser_for(request)
    if advertiser is None:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    business = advertiser.businesses.filter(slug=slug).first()
    if business is None:
        return Response({"detail": "Estabelecimento nao encontrado."}, status=status.HTTP_404_NOT_FOUND)
    # Public self-service uploads use the same raster/size checks as registration.
    image_field = PublicImageField(allow_blank=True)
    for key in ("logo_image", "image_url"):
        if key in request.data:
            image_field.run_validation(request.data[key])
    if "images" in request.data and isinstance(request.data["images"], list):
        for value in request.data["images"]:
            image_field.run_validation(value)
    allowed_fields = {
        "name", "description", "services_products", "category", "street", "number",
        "complement", "neighborhood", "city", "state", "postal_code", "phone", "phone_whatsapp",
        "email", "website", "instagram", "logo_image", "image_url", "images",
        "opening_hours", "tags",
    }
    serializer = BackofficeBusinessSerializer(
        business, context={"advertiser_portal": True},
        data={key: value for key, value in request.data.items() if key in allowed_fields},
        partial=True,
    )
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(["POST", "PATCH"])
def advertiser_coupon(request, coupon_id=None):
    advertiser = active_advertiser_for(request)
    if advertiser is None:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    if coupon_id is None:
        serializer = BackofficeCouponSerializer(data=request.data)
    else:
        coupon = Coupon.objects.filter(pk=coupon_id, business__advertisers=advertiser).first()
        if coupon is None:
            return Response({"detail": "Cupom nao encontrado."}, status=status.HTTP_404_NOT_FOUND)
        serializer = BackofficeCouponSerializer(coupon, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    business = serializer.validated_data.get("business")
    if business is not None and not advertiser.businesses.filter(pk=business.pk).exists():
        return Response({"business": "Este estabelecimento nao pertence ao anunciante."}, status=status.HTTP_403_FORBIDDEN)
    coupon = serializer.save()
    return Response(BackofficeCouponSerializer(coupon).data, status=status.HTTP_201_CREATED if coupon_id is None else status.HTTP_200_OK)


@api_view(["PATCH"])
def advertiser_advertisement(request, advertisement_id):
    advertiser = active_advertiser_for(request)
    if advertiser is None:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    advertisement = Advertisement.objects.filter(
        pk=advertisement_id,
        business__advertisers=advertiser,
    ).first()
    if advertisement is None:
        return Response({"detail": "Anuncio nao encontrado."}, status=status.HTTP_404_NOT_FOUND)
    allowed_fields = {
        "title", "short_description", "description", "call_to_action", "destination_url",
        "logo_image", "cover_image", "video_url", "tags", "media", "starts_at", "ends_at",
    }
    data = {key: value for key, value in request.data.items() if key in allowed_fields}
    data["status"] = Advertisement.Status.REVIEW
    serializer = AdvertisementSerializer(advertisement, data=data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@method_decorator(cache_page(30), name="list")
class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer
    lookup_field = "slug"


@method_decorator(cache_page(30), name="directory")
@method_decorator(vary_on_headers("Referer"), name="directory")
@method_decorator(cache_page(30), name="list")
@method_decorator(vary_on_headers("Referer"), name="list")
class BusinessViewSet(
    mixins.CreateModelMixin,
    viewsets.ReadOnlyModelViewSet,
):
    serializer_class = BusinessSerializer
    lookup_field = "slug"
    permission_classes = [AllowAny]

    def _tenant_subdomain(self):
        host = self.request.get_host().partition(":")[0].lower()
        for suffix in (".guiacomararaquara.com.br", ".localhost"):
            if host.endswith(suffix):
                tenant = host[:-len(suffix)]
                if tenant and "." not in tenant and tenant != "www":
                    return tenant
        return ""

    def _is_subdomain_preview(self):
        referer = self.request.META.get("HTTP_REFERER", "")
        return bool(parse_qs(urlsplit(referer).query).get("subdomain"))

    def _uses_compact_directory(self):
        host = self.request.get_host().partition(":")[0].lower()
        public_root_hosts = {"guiacomararaquara.com.br", "www.guiacomararaquara.com.br"}
        return (
            self.action in {"list", "directory", "featured_rotation"}
            and host in public_root_hosts
            and not self._tenant_subdomain()
            and not self._is_subdomain_preview()
        )

    def get_serializer_class(self):
        if self._uses_compact_directory():
            return BusinessDirectorySerializer
        return BusinessSerializer

    def get_queryset(self):
        queryset = public_businesses().select_related("category")
        if self._uses_compact_directory():
            queryset = queryset.only(
                "id",
                "category_id",
                "category__id",
                "category__slug",
                "category__name",
                "name",
                "slug",
                "description",
                "services_products",
                "plan_type",
                "public_subdomain",
                "street",
                "number",
                "complement",
                "neighborhood",
                "city",
                "state",
                "phone",
                "phone_whatsapp",
                "logo_image",
                "image_url",
                "is_featured",
                "status",
                "created_at",
                "published_at",
            )
        queryset = queryset.prefetch_related(
            "tags",
            "images",
            Prefetch(
                "reviews",
                queryset=Review.objects.filter(is_approved=True),
                to_attr="_approved_reviews",
            ),
            Prefetch(
                "subscriptions",
                queryset=AdvertisingSubscription.objects.select_related("plan", "advertiser").order_by("-start_date", "-pk"),
                to_attr="_benefit_subscriptions",
            ),
        )

        tenant_subdomain = self._tenant_subdomain()
        if tenant_subdomain:
            queryset = queryset.filter(public_subdomain=tenant_subdomain)

        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category__slug=category)

        city = self.request.query_params.get("city")
        if city:
            queryset = queryset.filter(city__iexact=city)

        neighborhood = self.request.query_params.get("neighborhood")
        if neighborhood:
            queryset = queryset.filter(neighborhood__iexact=neighborhood)

        featured = self.request.query_params.get("featured")
        if featured in {"true", "1"}:
            queryset = queryset.filter(is_featured=True)

        query = self.request.query_params.get("q")
        if query and self.action not in {"directory", "featured_rotation"}:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(street__icontains=query)
                | Q(neighborhood__icontains=query)
                | Q(tags__name__icontains=query)
            ).distinct()

        return queryset

    def _filter_directory_query(self, queryset, query):
        if not query:
            return queryset
        normalized_query = self._normalize_directory_query(query)
        candidate_queryset = queryset.prefetch_related(None).only(
            "id", "category_id", "category__id", "category__slug", "category__name",
            "name", "description", "services_products", "neighborhood",
        ).prefetch_related("tags")
        matching_ids = []
        for business in candidate_queryset.iterator(chunk_size=100):
            searchable = (
                business.name,
                business.description,
                business.services_products,
                business.neighborhood,
                business.category.name if business.category_id else "",
                business.category.slug if business.category_id else "",
                *(tag.name for tag in business.tags.all()),
            )
            if any(normalized_query in self._normalize_directory_query(value) for value in searchable if value):
                matching_ids.append(business.pk)
        return queryset.filter(pk__in=matching_ids)

    @action(detail=False, methods=["get"], url_path="featured-rotation")
    def featured_rotation(self, request):
        try:
            order_seed = int(request.query_params.get("order_seed", "0"))
            excluded_values = request.query_params.get("exclude", "").split(",")[:48]
            excluded_ids = [int(value) for value in excluded_values if value]
        except (TypeError, ValueError):
            return Response({"detail": "order_seed e exclude devem conter números inteiros."}, status=400)

        query = request.query_params.get("q", "").strip()[:120]
        queryset = self._filter_directory_query(self.get_queryset(), query).filter(is_featured=True)
        if excluded_ids:
            queryset = queryset.exclude(pk__in=excluded_ids)
        rotation_key = self._featured_rotation_key(request, query)
        featured_ids = self._balanced_featured_ids(queryset, rotation_key, order_seed)
        if featured_ids:
            queryset = queryset.filter(pk__in=featured_ids).order_by(self._directory_order(featured_ids))
        else:
            queryset = queryset.none()
        serializer = self.get_serializer_class()
        return Response(serializer(queryset, many=True, context={"request": request}).data)

    @action(detail=False, methods=["get"], url_path="directory")
    def directory(self, request):
        """Return the featured carousel and one compact page of regular listings."""
        try:
            page = max(1, int(request.query_params.get("page", "1")))
            page_size = int(request.query_params.get("page_size", "12"))
            order_seed = int(request.query_params.get("order_seed", "0"))
        except (TypeError, ValueError):
            return Response({"detail": "page, page_size e order_seed devem ser números inteiros."}, status=400)
        if page_size not in {6, 12}:
            return Response({"detail": "page_size deve ser 6 ou 12."}, status=400)

        queryset = self.get_queryset()
        query = request.query_params.get("q", "").strip()[:120]
        queryset = self._filter_directory_query(queryset, query)

        rotation_key = self._featured_rotation_key(request, query)
        featured_ids = self._balanced_featured_ids(queryset.filter(is_featured=True), rotation_key, order_seed)
        regular_ids = self._randomized_directory_ids(queryset.filter(is_featured=False), order_seed)
        count = len(regular_ids)
        total_pages = max(1, (count + page_size - 1) // page_size)
        page = min(page, total_pages)
        start = (page - 1) * page_size
        page_ids = regular_ids[start:start + page_size]

        serializer = self.get_serializer_class()
        featured = queryset.filter(pk__in=featured_ids)
        results = queryset.filter(pk__in=page_ids)
        if featured_ids:
            featured = featured.order_by(self._directory_order(featured_ids))
        if page_ids:
            results = results.order_by(self._directory_order(page_ids))
        return Response({
            "featured": serializer(featured, many=True, context={"request": request}).data,
            "results": serializer(results, many=True, context={"request": request}).data,
            "count": count,
            "featured_count": len(featured_ids),
            "page": page,
            "page_size": page_size,
            "pages": total_pages,
            "order_seed": order_seed,
        })

    @staticmethod
    def _normalize_directory_query(value):
        decomposed = unicodedata.normalize("NFD", str(value))
        return "".join(character for character in decomposed if unicodedata.category(character) != "Mn").casefold().strip()

    @staticmethod
    def _randomized_directory_ids(queryset, order_seed):
        ids = list(queryset.order_by().values_list("pk", flat=True))
        ids.sort(key=lambda pk: hashlib.blake2b(f"{order_seed}:{pk}".encode(), digest_size=8).digest())
        return ids

    @staticmethod
    def _featured_rotation_key(request, query):
        filters = "|".join((
            str(request.query_params.get("order_seed", "0")),
            query,
            str(request.query_params.get("category", "")),
            str(request.query_params.get("neighborhood", "")),
        ))
        return hashlib.sha256(filters.encode()).hexdigest()

    @staticmethod
    def _balanced_featured_ids(queryset, rotation_key, order_seed):
        available_ids = list(queryset.order_by().values_list("pk", flat=True))
        if not available_ids:
            return []

        today = timezone.localdate()
        cutoff = today - timedelta(days=29)
        with transaction.atomic():
            rotation, _ = FeaturedDirectoryRotation.objects.get_or_create(selection_key=rotation_key)
            rotation = FeaturedDirectoryRotation.objects.select_for_update().get(pk=rotation.pk)
            available = set(available_ids)
            selected_ids = [business_id for business_id in rotation.business_ids if business_id in available][:3]
            target_size = min(3, len(available_ids))
            missing = target_size - len(selected_ids)

            if missing > 0:
                exposure_counts = dict(
                    BusinessFeaturedExposure.objects.filter(
                        business_id__in=available_ids,
                        day__gte=cutoff,
                    ).values("business_id").annotate(total=Sum("count")).values_list("business_id", "total")
                )
                remaining_ids = [business_id for business_id in available_ids if business_id not in selected_ids]
                remaining_ids.sort(key=lambda business_id: (
                    exposure_counts.get(business_id, 0),
                    hashlib.blake2b(f"{order_seed}:{business_id}".encode(), digest_size=8).digest(),
                ))
                new_ids = remaining_ids[:missing]
                selected_ids.extend(new_ids)
                rotation.business_ids = selected_ids
                rotation.save(update_fields=["business_ids"])

                for business_id in new_ids:
                    exposure, _ = BusinessFeaturedExposure.objects.get_or_create(
                        business_id=business_id,
                        day=today,
                    )
                    BusinessFeaturedExposure.objects.filter(pk=exposure.pk).update(count=F("count") + 1)

        if cache.add("gca-featured-rotation-cleanup", True, timeout=86400):
            FeaturedDirectoryRotation.objects.filter(created_at__lt=timezone.now() - timedelta(days=2)).delete()
        return selected_ids

    @staticmethod
    def _directory_order(ids):
        return Case(*[When(pk=pk, then=position) for position, pk in enumerate(ids)], output_field=IntegerField())

    @action(detail=True, methods=["get"], url_path="cover")
    def cover(self, request, slug=None):
        """Entrega capas Base64 como imagem separada e cacheavel."""
        business = self.get_object()
        return image_response(business.image_url, card=request.query_params.get("size") == "card")

    @action(detail=True, methods=["get"], url_path="logo")
    def logo(self, request, slug=None):
        """Entrega a logomarca em rota cacheavel, sem embuti-la no JSON do mapa."""
        business = self.get_object()
        return image_response(business.logo_image)

    @action(detail=True, methods=["post"], url_path="events", authentication_classes=[], throttle_classes=[MetricThrottle])
    def record_event(self, request, slug=None):
        consent = request.session.get("gca_cookie_consent", {})
        if consent.get("version") != 3 or not consent.get("analytics"):
            return Response(status=status.HTTP_204_NO_CONTENT)
        business = self.get_object()
        event = request.data.get("event")
        if not isinstance(event, str) or event not in EVENTS:
            return Response({"event": "Evento inválido."}, status=status.HTTP_400_BAD_REQUEST)
        now = timezone.localtime()
        today = now.date()
        hour = now.hour
        if event == "view":
            record_unique_business_views([business.pk], daily_visitor_hash(request), day=today)
        else:
            metric, _ = BusinessDailyMetric.objects.get_or_create(business=business, day=today, event=event)
            BusinessDailyMetric.objects.filter(pk=metric.pk).update(count=F("count") + 1)
        # Hourly metric (all events including view)
        hourly, _ = BusinessHourlyMetric.objects.get_or_create(business=business, day=today, hour=hour, event=event)
        BusinessHourlyMetric.objects.filter(pk=hourly.pk).update(count=F("count") + 1)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["post"], url_path="impressions", authentication_classes=[], throttle_classes=[MetricThrottle])
    def record_impressions(self, request):
        consent = request.session.get("gca_cookie_consent", {})
        if consent.get("version") != 3 or not consent.get("analytics"):
            return Response(status=status.HTTP_204_NO_CONTENT)
        slugs = request.data.get("slugs")
        if not isinstance(slugs, list) or len(slugs) > 30 or any(not isinstance(slug, str) for slug in slugs):
            return Response({"slugs": "Envie uma lista de ate 30 anunciantes."}, status=status.HTTP_400_BAD_REQUEST)
        business_ids = list(public_businesses().filter(slug__in=set(slugs)).values_list("pk", flat=True))
        # Hourly views for impressions
        now = timezone.localtime()
        today = now.date()
        hour = now.hour
        record_unique_business_views(business_ids, daily_visitor_hash(request), day=today)
        if business_ids:
            hourly_metrics = [
                BusinessHourlyMetric(business_id=bid, day=today, hour=hour, event="view", count=1)
                for bid in business_ids
            ]
            BusinessHourlyMetric.objects.bulk_create(
                hourly_metrics,
                update_conflicts=True,
                update_fields=["count"],
                unique_fields=["business", "day", "hour", "event"],
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"], url_path=r"images/(?P<image_id>[0-9]+)")
    def gallery_image(self, request, slug=None, image_id=None):
        business = self.get_object()
        allowed = list(business.images.values_list("pk", flat=True)[:business_benefits(business)["max_images"]])
        item = get_object_or_404(business.images.filter(pk__in=allowed), pk=image_id)
        return image_response(item.image)


class BackofficeBusinessViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = BackofficeBusinessSerializer
    permission_classes = [IsAdminUser]
    lookup_field = "slug"

    def get_queryset(self):
        return (
            Business.objects.all()
            .select_related("category")
            .prefetch_related("tags", "images",
                Prefetch("reviews", queryset=Review.objects.filter(is_approved=True), to_attr="_approved_reviews"),
                Prefetch("subscriptions", queryset=AdvertisingSubscription.objects.select_related("plan", "advertiser").order_by("-start_date", "-pk"), to_attr="_benefit_subscriptions"))
            .order_by("-updated_at")
        )

    @action(detail=True, methods=["get"])
    def cover(self, request, slug=None):
        response = image_response(self.get_object().image_url)
        response["Cache-Control"] = "private, max-age=3600"
        return response

    @action(detail=True, methods=["get"])
    def logo(self, request, slug=None):
        response = image_response(self.get_object().logo_image)
        response["Cache-Control"] = "private, max-age=3600"
        return response

    @action(detail=True, methods=["get"], url_path=r"images/(?P<image_id>[0-9]+)")
    def image(self, request, slug=None, image_id=None):
        item = get_object_or_404(self.get_object().images, pk=image_id)
        response = image_response(item.image)
        response["Cache-Control"] = "private, max-age=3600"
        return response


@method_decorator(cache_page(30), name="list")
class ReviewViewSet(
    mixins.CreateModelMixin,
    viewsets.ReadOnlyModelViewSet,
):
    serializer_class = ReviewSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = Review.objects.filter(is_approved=True, business__in=public_businesses()).select_related("business")
        business = self.request.query_params.get("business")
        if business:
            queryset = queryset.filter(business__slug=business)
        return queryset


@method_decorator(cache_page(30), name="list")
class CouponViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CouponSerializer

    def get_queryset(self):
        today = timezone.localdate()
        queryset = Coupon.objects.filter(
            is_active=True,
            business__in=public_businesses().filter(pk__in=businesses_with_coupons()),
        ).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=today),
            Q(expires_at__isnull=True) | Q(expires_at__gte=today),
        ).select_related("business")

        business = self.request.query_params.get("business")
        if business:
            queryset = queryset.filter(business__slug=business)

        return queryset


class BackofficeCouponViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = BackofficeCouponSerializer
    permission_classes = [IsAdminUser]

    def destroy(self, request, *args, **kwargs):
        if self.get_object().vouchers.exists():
            return Response({"detail": "Esta oferta possui cupons emitidos. Desative a oferta para preservar o histórico."}, status=409)
        return super().destroy(request, *args, **kwargs)

    def get_queryset(self):
        queryset = Coupon.objects.all().select_related("business").order_by("-created_at")

        business = self.request.query_params.get("business")
        if business:
            queryset = queryset.filter(business__slug=business)

        active = self.request.query_params.get("active")
        if active in {"true", "1"}:
            queryset = queryset.filter(is_active=True)
        elif active in {"false", "0"}:
            queryset = queryset.filter(is_active=False)

        query = self.request.query_params.get("q")
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(discount_code__icontains=query)
                | Q(description__icontains=query)
                | Q(business__name__icontains=query)
            )

        return queryset


@method_decorator(cache_page(30), name="list")
class EventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EventSerializer

    def get_queryset(self):
        queryset = Event.objects.filter(is_published=True)

        query = self.request.query_params.get("q")
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(location__icontains=query)
                | Q(address__icontains=query)
                | Q(description__icontains=query)
            )

        return queryset

    @action(detail=True, methods=["get"], url_path="cover")
    def cover(self, request, pk=None):
        return image_response(self.get_object().image_url)

    @action(detail=True, methods=["get"], url_path=r"images/(?P<image_index>[0-2]+)")
    def gallery_image(self, request, pk=None, image_index=None):
        event = self.get_object()
        images = event.gallery_images or []
        index = int(image_index)
        if index >= len(images):
            from django.http import Http404
            raise Http404("Imagem não encontrada.")
        return image_response(images[index])


class BackofficeEventViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = BackofficeEventSerializer
    permission_classes = [IsAdminUser]

    @action(detail=True, methods=["get"])
    def cover(self, request, pk=None):
        response = image_response(self.get_object().image_url)
        response["Cache-Control"] = "private, max-age=3600"
        return response

    @action(detail=True, methods=["get"], url_path=r"images/(?P<image_index>[0-2])")
    def gallery_image(self, request, pk=None, image_index=None):
        images = self.get_object().gallery_images or []
        index = int(image_index)
        if index >= len(images):
            from django.http import Http404
            raise Http404("Imagem não encontrada.")
        response = image_response(images[index])
        response["Cache-Control"] = "private, max-age=3600"
        return response

    def get_queryset(self):
        queryset = Event.objects.all().order_by("-created_at")

        published = self.request.query_params.get("published")
        if published in {"true", "1"}:
            queryset = queryset.filter(is_published=True)
        elif published in {"false", "0"}:
            queryset = queryset.filter(is_published=False)

        query = self.request.query_params.get("q")
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query)
                | Q(location__icontains=query)
                | Q(address__icontains=query)
                | Q(description__icontains=query)
            )

        return queryset


@method_decorator(cache_page(30), name="list")
class UsefulNumberViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UsefulNumberSerializer

    def get_queryset(self):
        queryset = UsefulNumber.objects.filter(is_active=True)

        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category)

        query = self.request.query_params.get("q")
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(phone__icontains=query)
                | Q(description__icontains=query)
            )

        return queryset


class BackofficeUsefulNumberViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = BackofficeUsefulNumberSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        queryset = UsefulNumber.objects.all()

        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category)

        active = self.request.query_params.get("active")
        if active in {"true", "1"}:
            queryset = queryset.filter(is_active=True)
        elif active in {"false", "0"}:
            queryset = queryset.filter(is_active=False)

        query = self.request.query_params.get("q")
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(phone__icontains=query)
                | Q(description__icontains=query)
            )

        return queryset


class AdvertiserViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = AdvertiserSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        return Advertiser.objects.prefetch_related("businesses").order_by("name")


class AdvertisingPlanViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = AdvertisingPlanSerializer
    permission_classes = [IsAdminUser]
    queryset = AdvertisingPlan.objects.all()


class AdvertisingSubscriptionViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = AdvertisingSubscriptionSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        return AdvertisingSubscription.objects.select_related(
            "advertiser", "business", "plan"
        )


class InvoiceViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        return Invoice.objects.select_related(
            "subscription__advertiser", "subscription__business", "subscription__plan"
        )


class AdvertisementViewSet(ManagedWritesMixin, viewsets.ModelViewSet):
    serializer_class = AdvertisementSerializer
    permission_classes = [IsAdminUser]

    @action(detail=False, methods=["post"], url_path="iniciar")
    def start_draft(self, request):
        draft = Advertisement.objects.create(
            title="", is_primary=False, starts_at=timezone.localdate(), call_to_action="Ver mais",
        )
        return Response(self.get_serializer(draft).data, status=201)

    def get_queryset(self):
        queryset = Advertisement.objects.select_related("business").prefetch_related(
            "tags", "media"
        )
        business = self.request.query_params.get("business")
        if business:
            queryset = queryset.filter(business_id=business)
        return queryset


class BackofficeNotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BackofficeNotificationSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        return BackofficeNotification.objects.filter(
            Q(recipient__isnull=True) | Q(recipient=self.request.user)
        ).prefetch_related(Prefetch(
            "read_by",
            queryset=get_user_model().objects.filter(pk=self.request.user.pk),
            to_attr="_read_by_current_user",
        ))

    @action(detail=True, methods=["post"], url_path="read")
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.read_by.add(request.user)
        return Response({"status": "read"})

    @action(detail=False, methods=["post"], url_path="read-all")
    def mark_all_read(self, request):
        for notification in self.get_queryset():
            notification.read_by.add(request.user)
        return Response({"status": "all-read"})


@api_view(["GET"])
def push_config(request):
    if not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    return Response({"public_key": os.environ.get("WEBPUSH_VAPID_PUBLIC_KEY", "")})


@api_view(["POST", "DELETE"])
def push_subscription(request):
    if not request.user.is_staff:
        return Response({"detail": "Acesso nao autorizado."}, status=status.HTTP_403_FORBIDDEN)
    if request.method == "DELETE":
        endpoint = request.data.get("endpoint", "")
        PushSubscription.objects.filter(user=request.user, endpoint=endpoint).update(
            is_active=False
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
    serializer = PushSubscriptionSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)
