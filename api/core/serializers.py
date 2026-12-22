import re
from urllib.parse import urlsplit

from django.db import transaction
from django.db.models import F
from rest_framework import serializers
from .management_rules import ManagementValidationMixin
from .images import PublicImageField, public_image_url
from .benefits import business_benefits

from .models import (
    Advertiser,
    AdvertisingPlan,
    AdvertisingSubscription,
    Advertisement,
    AdvertisementMedia,
    Business,
    BusinessImage,
    BackofficeNotification,
    Category,
    Coupon,
    Event,
    Invoice,
    PushSubscription,
    Review,
    Tag,
    UsefulNumber,
)

def normalize_tag_names(values):
    normalized = []
    for value in values:
        for name in re.split(r"[\s,;#]+", value):
            clean_name = name.strip()
            if clean_name and clean_name not in normalized:
                normalized.append(clean_name[:80])
    return normalized


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug", "icon", "color", "description", "order")


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ("id", "name", "slug")


class BusinessImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessImage
        fields = ("id", "image", "alt_text", "order")


class BusinessSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Category.objects.all(),
        allow_null=True,
        required=False,
    )
    category_name = serializers.CharField(source="category.name", read_only=True)
    tags = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        write_only=True,
    )
    tag_names = serializers.SerializerMethodField(read_only=True)
    full_address = serializers.CharField(read_only=True)
    rating = serializers.FloatField(source="average_rating", read_only=True)
    reviews_count = serializers.IntegerField(read_only=True)
    # A listagem publica nao deve carregar imagens Base64 junto ao JSON.
    # A capa e servida pela rota dedicada e cacheavel.
    image_url = PublicImageField(required=False, allow_blank=True)
    images = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Business
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "services_products",
            "plan_type",
            "public_subdomain",
            "meta_pixel_id",
            "google_analytics_id",
            "google_ads_id",
            "category",
            "category_name",
            "street",
            "number",
            "complement",
            "neighborhood",
            "city",
            "state",
            "postal_code",
            "full_address",
            "phone",
            "phone_whatsapp",
            "email",
            "website",
            "instagram",
            "logo_image",
            "image_url",
            "images",
            "opening_hours",
            "is_featured",
            "status",
            "tags",
            "tag_names",
            "rating",
            "reviews_count",
            "created_at",
            "published_at",
            "updated_at",
        )
        read_only_fields = ("slug", "status", "is_featured", "plan_type", "public_subdomain", "meta_pixel_id", "google_analytics_id", "google_ads_id", "created_at", "updated_at")

    @transaction.atomic
    def create(self, validated_data):
        tag_names = validated_data.pop("tags", [])
        validated_data["status"] = Business.Status.PENDING
        business = super().create(validated_data)
        tags = []
        for tag_name in tag_names:
            clean_name = tag_name.strip()
            if clean_name:
                tags.append(Tag.objects.get_or_create(name=clean_name)[0])
        business.tags.set(tags)
        return business

    def validate_tags(self, value):
        return normalize_tag_names(value)

    def get_tag_names(self, obj):
        return [tag.name for tag in obj.tags.all()]

    def get_image_url(self, obj):
        return public_image_url(
            obj.image_url or "", f"/api/businesses/{obj.slug}/cover/", self.context.get("request")
        )

    def get_logo_image(self, obj):
        return public_image_url(
            obj.logo_image or "", f"/api/businesses/{obj.slug}/logo/", self.context.get("request")
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["image_url"] = self.get_image_url(instance)
        data["logo_image"] = self.get_logo_image(instance)
        benefits = business_benefits(instance)
        data["benefits"] = benefits
        data["plan_type"] = benefits["plan_type"]
        data["is_featured"] = data["is_featured"] and benefits["featured"]
        data["images"] = data["images"][:benefits["max_images"]]
        if not benefits["includes_custom_page"]:
            data["public_subdomain"] = ""
        if not benefits["includes_marketing"]:
            for key in ("meta_pixel_id", "google_analytics_id", "google_ads_id"):
                data[key] = ""
        return data

    def get_images(self, obj):
        return [
            {
                "id": item.pk,
                "image": self.get_image_url(obj) if item.image == obj.image_url else public_image_url(
                    item.image, f"/api/businesses/{obj.slug}/images/{item.pk}/", self.context.get("request")
                ),
                "alt_text": item.alt_text,
                "order": item.order,
            }
            for item in obj.images.all()
        ]


class BusinessDirectorySerializer(BusinessSerializer):
    """Small public-list representation; profile details stay on retrieve."""
    benefits = serializers.SerializerMethodField()
    logo_image = serializers.SerializerMethodField()

    class Meta(BusinessSerializer.Meta):
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "services_products",
            "plan_type",
            "public_subdomain",
            "category",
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
            "images",
            "is_featured",
            "status",
            "tag_names",
            "rating",
            "reviews_count",
            "created_at",
            "published_at",
            "benefits",
        )

    def get_benefits(self, obj):
        benefits = business_benefits(obj)
        return {
            "plan_type": benefits["plan_type"],
            "featured": benefits["featured"],
            "includes_custom_page": benefits["includes_custom_page"],
        }

    def get_image_url(self, obj):
        url = super().get_image_url(obj)
        parsed = urlsplit(url)
        if "/api/businesses/" not in parsed.path or not parsed.path.endswith("/cover/"):
            return url
        return f"{url}{'&' if parsed.query else '?'}size=card"

    def get_images(self, obj):
        image = next(iter(obj.images.all()), None)
        if image is None:
            return []
        url = self.get_image_url(obj) if image.image == obj.image_url else public_image_url(
            image.image, f"/api/businesses/{obj.slug}/images/{image.pk}/", self.context.get("request")
        )
        return [{"id": image.pk, "image": url, "alt_text": image.alt_text, "order": image.order}]

    def to_representation(self, instance):
        # Bypass the full-profile serializer's gallery and benefits expansion.
        data = super(BusinessSerializer, self).to_representation(instance)
        benefits = data["benefits"]
        data["plan_type"] = benefits["plan_type"]
        data["is_featured"] = data["is_featured"] and benefits["featured"]
        if not benefits["includes_custom_page"]:
            data["public_subdomain"] = ""
        data["image_url"] = self.get_image_url(instance)
        data["logo_image"] = self.get_logo_image(instance)
        return data


class BackofficeBusinessSerializer(ManagementValidationMixin, serializers.ModelSerializer):
    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["benefits"] = business_benefits(instance)
        if self.context.get("advertiser_portal"):
            return data
        request = self.context.get("request")
        base = f"/api/backoffice/businesses/{instance.slug}"
        for field, route in (("image_url", "cover"), ("logo_image", "logo")):
            data[field] = public_image_url(getattr(instance, field), f"{base}/{route}/", request)
        for item in data["gallery_images"]:
            item["image"] = public_image_url(item["image"], f"{base}/images/{item['id']}/", request)
        return data

    def to_internal_value(self, data):
        # An unchanged preview URL must never replace the stored image with
        # a URL pointing back to its own endpoint. Resolve only this record's
        # exact, versioned URLs; uploads, external URLs and removals pass through.
        if self.instance:
            data = data.copy()
            request = self.context.get("request")
            base = f"/api/backoffice/businesses/{self.instance.slug}"
            originals = {}
            for field, route in (("image_url", "cover"), ("logo_image", "logo")):
                original = getattr(self.instance, field)
                preview = public_image_url(original, f"{base}/{route}/", request)
                originals[preview] = original
                if data.get(field) == preview:
                    data[field] = original
            for item in self.instance.images.all():
                originals[public_image_url(item.image, f"{base}/images/{item.pk}/", request)] = item.image
            if isinstance(data.get("images"), list):
                data["images"] = [originals.get(value, value) if isinstance(value, str) else value for value in data["images"]]
        return super().to_internal_value(data)

    def get_rating(self, obj):
        reviews = getattr(obj, "_approved_reviews", None)
        if reviews is None:
            return obj.average_rating
        return round(sum(review.rating for review in reviews) / len(reviews), 1) if reviews else 0

    def get_reviews_count(self, obj):
        reviews = getattr(obj, "_approved_reviews", None)
        return obj.reviews_count if reviews is None else len(reviews)

    category = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Category.objects.all(),
        allow_null=True,
        required=False,
    )
    category_name = serializers.CharField(source="category.name", read_only=True)
    tags = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        write_only=True,
    )
    tag_names = serializers.SerializerMethodField(read_only=True)
    full_address = serializers.CharField(read_only=True)
    rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()
    images = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        write_only=True,
        max_length=10,
    )
    gallery_images = BusinessImageSerializer(source="images", many=True, read_only=True)

    class Meta:
        model = Business
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "services_products",
            "plan_type",
            "public_subdomain",
            "meta_pixel_id",
            "google_analytics_id",
            "google_ads_id",
            "category",
            "category_name",
            "street",
            "number",
            "complement",
            "neighborhood",
            "city",
            "state",
            "postal_code",
            "full_address",
            "phone",
            "phone_whatsapp",
            "email",
            "website",
            "instagram",
            "logo_image",
            "image_url",
            "images",
            "gallery_images",
            "opening_hours",
            "is_featured",
            "status",
            "tags",
            "tag_names",
            "rating",
            "reviews_count",
            "created_at",
            "updated_at",
            "published_at",
        )
        read_only_fields = ("slug", "created_at", "updated_at", "published_at")

    def get_tag_names(self, obj):
        return [tag.name for tag in obj.tags.all()]

    def validate_tags(self, value):
        return normalize_tag_names(value)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        plan_type = attrs.get("plan_type", getattr(self.instance, "plan_type", Business.PlanType.FREE))
        paid_only = ("public_subdomain", "meta_pixel_id", "google_analytics_id", "google_ads_id")
        paid_values = {
            field: attrs.get(field, getattr(self.instance, field, ""))
            for field in paid_only
        }
        if plan_type != Business.PlanType.PAID and any(paid_values.values()):
            raise serializers.ValidationError({"plan_type": "Subdominio e integracoes de marketing sao exclusivos do plano pago."})
        images = attrs.get("images")
        if images is not None:
            limit = business_benefits(self.instance)["max_images"] if self.instance and self.instance.subscriptions.exists() else (5 if plan_type == Business.PlanType.PAID else 1)
            if len(images) > limit:
                raise serializers.ValidationError({"images": f"O plano permite no maximo {limit} imagem(ns)."})
        return attrs

    def validate_public_subdomain(self, value):
        subdomain = value.strip().lower()
        if not subdomain:
            return ""
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", subdomain):
            raise serializers.ValidationError("Use até 63 letras minúsculas, números ou hífens, sem hífen no início ou fim.")
        if subdomain in {"www", "api", "admin", "backoffice", "mail"}:
            raise serializers.ValidationError("Este subdominio e reservado.")
        queryset = Business.objects.filter(public_subdomain__iexact=subdomain)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("Este endereco ja esta em uso por outra empresa.")
        return subdomain

    def validate_meta_pixel_id(self, value):
        value = value.strip()
        if value and not re.fullmatch(r"[0-9]{5,30}", value):
            raise serializers.ValidationError("Informe somente o identificador numérico do Meta Pixel.")
        return value

    def validate_google_analytics_id(self, value):
        value = value.strip().upper()
        if value and not re.fullmatch(r"G-[A-Z0-9]{3,20}", value):
            raise serializers.ValidationError("Informe um ID de medição GA4 no formato G-XXXXXXXXXX.")
        return value

    def validate_google_ads_id(self, value):
        value = value.strip().upper()
        if value and not re.fullmatch(r"AW-[0-9]{5,20}", value):
            raise serializers.ValidationError("Informe o identificador Google Ads no formato AW-123456789.")
        return value

    def create(self, validated_data):
        tag_names = validated_data.pop("tags", [])
        images = validated_data.pop("images", [])
        business = super().create(validated_data)
        self._set_tags(business, tag_names)
        self._set_images(business, images)
        return business

    def update(self, instance, validated_data):
        tag_names = validated_data.pop("tags", None)
        images = validated_data.pop("images", None)
        business = super().update(instance, validated_data)
        if tag_names is not None:
            self._set_tags(business, tag_names)
        if images is not None:
            self._set_images(business, images)
        return business

    def _set_tags(self, business, tag_names):
        tags = []
        for tag_name in tag_names:
            clean_name = tag_name.strip()
            if not clean_name:
                continue
            tag, _ = Tag.objects.get_or_create(name=clean_name)
            tags.append(tag)
        business.tags.set(tags)

    def validate_images(self, value):
        if len(value) > 10:
            raise serializers.ValidationError("Cada estabelecimento pode ter no maximo 10 imagens.")
        return value

    def _set_images(self, business, images):
        business.images.all().delete()
        for index, image in enumerate(images[:10]):
            if image:
                BusinessImage.objects.create(business=business, image=image, order=index)


class ReviewSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(source="business.name", read_only=True)

    class Meta:
        model = Review
        fields = (
            "id",
            "business",
            "business_name",
            "author_name",
            "rating",
            "comment",
            "created_at",
        )
        read_only_fields = ("created_at",)

    def create(self, validated_data):
        validated_data["is_approved"] = False
        return super().create(validated_data)


class CouponSerializer(serializers.ModelSerializer):
    remaining_quantity = serializers.IntegerField(read_only=True, allow_null=True)
    business_name = serializers.CharField(source="business.name", read_only=True)
    business_slug = serializers.CharField(source="business.slug", read_only=True)
    is_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = Coupon
        fields = (
            "id",
            "business",
            "business_name",
            "business_slug",
            "remaining_quantity",
            "title",
            "discount_code",
            "description",
            "starts_at",
            "expires_at",
            "is_valid",
        )


class BackofficeCouponSerializer(ManagementValidationMixin, serializers.ModelSerializer):
    remaining_quantity = serializers.IntegerField(read_only=True, allow_null=True)
    redeemed_count = serializers.SerializerMethodField()

    def get_redeemed_count(self, coupon):
        return coupon.vouchers.filter(redeemed_at__isnull=False).count()

    def validate_quantity(self, value):
        if self.instance and value is not None and value < self.instance.issued_count:
            raise serializers.ValidationError("A quantidade não pode ser menor que o total já emitido.")
        return value

    def update(self, instance, validated_data):
        with transaction.atomic():
            rows = Coupon.objects.filter(pk=instance.pk)
            quantity = validated_data.get("quantity")
            if quantity is not None:
                rows = rows.filter(issued_count__lte=quantity)
            if not rows.update(issued_count=F("issued_count")):
                raise serializers.ValidationError({"quantity": "Novos cupons foram emitidos. Atualize a quantidade e tente novamente."})
            instance.refresh_from_db()
            if validated_data.get("business", instance.business) != instance.business and instance.vouchers.exists():
                raise serializers.ValidationError({"business": "Uma oferta com cupons emitidos não pode mudar de estabelecimento."})
            return super().update(instance, validated_data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        business = attrs.get("business", getattr(self.instance, "business", None))
        if self.instance and business != self.instance.business and self.instance.vouchers.exists():
            raise serializers.ValidationError({"business": "Uma oferta com cupons emitidos não pode mudar de estabelecimento."})
        if business and attrs.get("is_active", getattr(self.instance, "is_active", True)) and not business_benefits(business)["includes_coupons"]:
            raise serializers.ValidationError({"business": "O plano vigente deste estabelecimento não inclui cupons."})
        return attrs

    business = serializers.SlugRelatedField(
        slug_field="slug",
        queryset=Business.objects.all(),
    )
    business_name = serializers.CharField(source="business.name", read_only=True)
    is_valid = serializers.BooleanField(read_only=True)

    class Meta:
        model = Coupon
        fields = (
            "id",
            "quantity", "issued_count", "remaining_quantity", "redeemed_count",
            "business",
            "business_name",
            "title",
            "discount_code",
            "description",
            "starts_at",
            "expires_at",
            "is_active",
            "is_valid",
            "created_at",
        )
        read_only_fields = ("created_at", "issued_count",)

    def validate_business(self, business):
        if business.plan_type != Business.PlanType.PAID:
            raise serializers.ValidationError("Cupons sao um beneficio exclusivo do plano pago.")
        return business


class EventSerializer(serializers.ModelSerializer):
    image_url = PublicImageField(required=False, allow_blank=True)
    gallery_images = serializers.ListField(child=PublicImageField(), required=False, max_length=3)
    address = serializers.SerializerMethodField()

    def get_address(self, event):
        return format_event_address(event)

    class Meta:
        model = Event
        fields = (
            "id",
            "title",
            "schedule_text",
            "starts_at",
            "ends_at",
            "location",
            "address",
            "postal_code", "street", "number", "complement", "neighborhood", "city", "state",
            "action_url", "action_label",
            "description",
            "image_url",
            "gallery_images",
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        data["image_url"] = public_image_url(instance.image_url or "", f"/api/events/{instance.pk}/cover/", request)
        data["gallery_images"] = [
            public_image_url(image, f"/api/events/{instance.pk}/images/{index}/", request)
            for index, image in enumerate(instance.gallery_images or [])
        ]
        return data


class BackofficeEventSerializer(ManagementValidationMixin, serializers.ModelSerializer):
    image_url = PublicImageField(required=False, allow_blank=True)
    gallery_images = serializers.ListField(child=PublicImageField(), required=False, max_length=3)
    address = serializers.SerializerMethodField()

    def get_address(self, event):
        return format_event_address(event)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        base = f"/api/backoffice/events/{instance.pk}"
        data["image_url"] = public_image_url(instance.image_url or "", f"{base}/cover/", request)
        data["gallery_images"] = [public_image_url(image, f"{base}/images/{index}/", request)
                                  for index, image in enumerate(instance.gallery_images or [])]
        return data

    def to_internal_value(self, data):
        if self.instance:
            data = data.copy()
            request = self.context.get("request")
            base = f"/api/backoffice/events/{self.instance.pk}"
            cover = self.instance.image_url or ""
            if data.get("image_url") == public_image_url(cover, f"{base}/cover/", request):
                data["image_url"] = cover
            originals = {public_image_url(image, f"{base}/images/{index}/", request): image
                         for index, image in enumerate(self.instance.gallery_images or [])}
            if isinstance(data.get("gallery_images"), list):
                data["gallery_images"] = [originals.get(image, image) if isinstance(image, str) else image
                                          for image in data["gallery_images"]]
        return super().to_internal_value(data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        gallery = attrs.get("gallery_images", getattr(self.instance, "gallery_images", [])) or []
        if len(gallery) > 3:
            raise serializers.ValidationError({"gallery_images": "Envie no máximo três imagens adicionais."})
        return attrs

    class Meta:
        model = Event
        fields = (
            "id",
            "title",
            "schedule_text",
            "starts_at",
            "ends_at",
            "location",
            "address",
            "postal_code", "street", "number", "complement", "neighborhood", "city", "state",
            "action_url", "action_label",
            "description",
            "image_url",
            "gallery_images",
            "is_published",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")


def format_event_address(event):
    parts = [event.street, event.number, event.complement, event.neighborhood]
    locality = " - ".join(part for part in (event.city, event.state) if part)
    if locality:
        parts.append(locality)
    if event.postal_code:
        parts.append(f"CEP {event.postal_code}")
    address = ", ".join(part.strip() for part in parts if part and part.strip())
    return address or event.address


class UsefulNumberSerializer(serializers.ModelSerializer):
    class Meta:
        model = UsefulNumber
        fields = ("id", "name", "phone", "description", "category", "order")


class BackofficeUsefulNumberSerializer(serializers.ModelSerializer):
    class Meta:
        model = UsefulNumber
        fields = ("id", "name", "phone", "description", "category", "order", "is_active")


class AdvertiserSerializer(ManagementValidationMixin, serializers.ModelSerializer):
    business_names = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Advertiser
        fields = (
            "id", "user", "businesses", "business_names", "name", "document",
            "contact_name", "email", "phone", "billing_email", "status", "notes",
            "created_at", "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")

    def get_business_names(self, obj):
        return [business.name for business in obj.businesses.all()]


class AdvertisingPlanSerializer(ManagementValidationMixin, serializers.ModelSerializer):
    class Meta:
        model = AdvertisingPlan
        fields = (
            "id", "name", "description", "price", "billing_cycle", "max_ads", "plan_type", "max_images",
            "featured", "includes_coupons", "includes_marketing", "includes_custom_page", "is_active", "created_at", "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")


class AdvertisingSubscriptionSerializer(ManagementValidationMixin, serializers.ModelSerializer):
    advertiser_name = serializers.CharField(source="advertiser.name", read_only=True)
    business_name = serializers.CharField(source="business.name", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)

    class Meta:
        model = AdvertisingSubscription
        fields = (
            "id", "advertiser", "advertiser_name", "business", "business_name", "advertisement",
            "plan", "plan_name", "start_date", "end_date", "next_due_date",
            "agreed_price", "status", "auto_renew", "notes", "created_at", "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")


class AdvertisementMediaSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdvertisementMedia
        fields = ("id", "media_type", "file_data", "alt_text", "caption", "order")
        read_only_fields = ("id",)


class AdvertisementSerializer(ManagementValidationMixin, serializers.ModelSerializer):
    business_route_uuid = serializers.UUIDField(source="business.route_uuid", read_only=True, allow_null=True)
    business = serializers.PrimaryKeyRelatedField(queryset=Business.objects.all())
    business_name = serializers.CharField(source="business.name", read_only=True)
    tags = serializers.ListField(
        child=serializers.CharField(max_length=80), required=False, write_only=True
    )
    tag_names = serializers.SerializerMethodField(read_only=True)
    media = AdvertisementMediaSerializer(many=True, required=False)

    class Meta:
        model = Advertisement
        fields = (
            "id", "route_uuid", "business", "business_route_uuid", "business_name", "title", "short_description",
            "description", "call_to_action", "destination_url", "logo_image",
            "cover_image", "video_url", "tags", "tag_names", "media", "starts_at",
            "ends_at", "status", "is_featured", "is_primary", "created_at", "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        starts_at = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends_at = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts_at and ends_at and ends_at < starts_at:
            raise serializers.ValidationError(
                {"ends_at": "O fim da publicacao deve ser posterior ao inicio."}
            )
        business = attrs.get("business", getattr(self.instance, "business", None))
        if not business:
            raise serializers.ValidationError({"business": "Selecione um estabelecimento."})
        if not attrs.get("title", getattr(self.instance, "title", "")) and attrs.get("status", getattr(self.instance, "status", "draft")) != "draft":
            raise serializers.ValidationError({"title": "Informe o título do anúncio."})
        media = attrs.get("media")
        if business and attrs.get("status", getattr(self.instance, "status", "draft")) != "ended":
            benefits = business_benefits(business)
            others = business.advertisements.exclude(status="ended")
            if self.instance:
                others = others.exclude(pk=self.instance.pk)
            if others.count() >= benefits["max_ads"]:
                raise serializers.ValidationError({"business": f"O plano permite até {benefits['max_ads']} anúncio(s) não encerrado(s)."})
        if business and media is not None:
            images = [item for item in media if item.get("media_type", "image") == AdvertisementMedia.MediaType.IMAGE]
            limit = business_benefits(business)["max_images"]
            if len(images) > limit:
                raise serializers.ValidationError({"media": f"O plano {business.get_plan_type_display().lower()} permite no maximo {limit} imagem(ns)."})
        if business and attrs.get("is_featured", False) and business.plan_type != Business.PlanType.PAID:
            raise serializers.ValidationError({"is_featured": "Destaque e exclusivo para anunciantes pagos."})
        return attrs

    def get_tag_names(self, obj):
        return [tag.name for tag in obj.tags.all()]

    def create(self, validated_data):
        tags = validated_data.pop("tags", [])
        media = validated_data.pop("media", [])
        if validated_data.get("status") == Advertisement.Status.PUBLISHED:
            validated_data.update(has_published_version=True,
                published_starts_at=validated_data.get("starts_at"), published_ends_at=validated_data.get("ends_at"))
        advertisement = super().create(validated_data)
        self._set_relations(advertisement, tags, media)
        return advertisement

    def update(self, instance, validated_data):
        tags = validated_data.pop("tags", None)
        media = validated_data.pop("media", None)
        next_status = validated_data.get("status", instance.status)
        if next_status == Advertisement.Status.PUBLISHED:
            validated_data.update(has_published_version=True,
                published_starts_at=validated_data.get("starts_at", instance.starts_at),
                published_ends_at=validated_data.get("ends_at", instance.ends_at))
        elif next_status == Advertisement.Status.REVIEW and instance.status == Advertisement.Status.PUBLISHED:
            validated_data.update(has_published_version=True,
                published_starts_at=instance.starts_at, published_ends_at=instance.ends_at)
        elif next_status == Advertisement.Status.REVIEW and instance.status in (
            Advertisement.Status.PAUSED, Advertisement.Status.ENDED, Advertisement.Status.DRAFT):
            validated_data["has_published_version"] = False
        advertisement = super().update(instance, validated_data)
        self._set_relations(advertisement, tags, media)
        return advertisement

    def _set_relations(self, advertisement, tag_names, media):
        if tag_names is not None:
            tags = []
            for name in tag_names:
                clean_name = name.strip()
                if clean_name:
                    tags.append(Tag.objects.get_or_create(name=clean_name)[0])
            advertisement.tags.set(tags)
        if media is not None:
            advertisement.media.all().delete()
            for index, item in enumerate(media[:10]):
                item.pop("order", None)
                AdvertisementMedia.objects.create(
                    advertisement=advertisement, order=index, **item
                )
        self._sync_guide_profile(advertisement)

    def _sync_guide_profile(self, advertisement):
        if not advertisement.is_primary or advertisement.status != Advertisement.Status.PUBLISHED:
            return
        business = advertisement.business
        business.description = advertisement.description or advertisement.short_description
        business.is_featured = advertisement.is_featured
        if advertisement.status == Advertisement.Status.PUBLISHED:
            business.status = Business.Status.ACTIVE
        business.save()
        business.tags.set(advertisement.tags.all())
        image_values = [
            item.file_data
            for item in advertisement.media.all()
            if item.media_type == AdvertisementMedia.MediaType.IMAGE
        ]
        if image_values:
            business.images.all().delete()
            for index, value in enumerate(image_values):
                BusinessImage.objects.create(business=business, image=value, order=index)


class InvoiceSerializer(ManagementValidationMixin, serializers.ModelSerializer):
    advertiser_name = serializers.CharField(
        source="subscription.advertiser.name", read_only=True
    )
    business_name = serializers.CharField(
        source="subscription.business.name", read_only=True
    )
    total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = (
            "id", "subscription", "advertiser_name", "business_name", "description",
            "reference_month", "due_date", "amount", "discount", "late_fee", "total",
            "status", "paid_at", "payment_method", "external_reference", "notes",
            "created_at", "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")


class BackofficeNotificationSerializer(serializers.ModelSerializer):
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = BackofficeNotification
        fields = (
            "id", "kind", "title", "message", "url", "is_read", "created_at"
        )

    def get_is_read(self, obj):
        prefetched = getattr(obj, "_read_by_current_user", None)
        if prefetched is not None:
            return bool(prefetched)
        user = self.context["request"].user
        return obj.read_by.filter(pk=user.pk).exists()


class PushSubscriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PushSubscription
        fields = ("endpoint", "p256dh", "auth", "user_agent")
        # Registration is an upsert, including reactivation on this browser.
        extra_kwargs = {"endpoint": {"validators": []}}

    def validate_endpoint(self, value):
        from urllib.parse import urlsplit
        parts = urlsplit(value)
        if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
            raise serializers.ValidationError('Informe um endpoint push HTTPS válido.')
        return value

    def create(self, validated_data):
        user = self.context["request"].user
        subscription, _ = PushSubscription.objects.update_or_create(
            endpoint=validated_data["endpoint"],
            defaults={**validated_data, "user": user, "is_active": True},
        )
        return subscription
