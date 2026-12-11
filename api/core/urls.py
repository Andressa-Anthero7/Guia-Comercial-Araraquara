from django.http import JsonResponse
from django.urls import include, path, re_path
from rest_framework.routers import SimpleRouter
from .management import ManagedCategoryViewSet, ManagedTagViewSet, ManagedReviewViewSet, ManagedUserViewSet
from .account_recovery import request_password_reset, confirm_password_reset
from .push_views import push_test
from .business_map import map_businesses, map_config, map_locations
from .coupon_redemption import claim_coupon, advertiser_vouchers
from . import social_media

from .views import (
    BackofficeBusinessViewSet,
    BackofficeCouponViewSet,
    BackofficeEventViewSet,
    BackofficeUsefulNumberViewSet,
    BusinessViewSet,
    CategoryViewSet,
    CouponViewSet,
    EventViewSet,
    ReviewViewSet,
    UsefulNumberViewSet,
    backoffice_login,
    backoffice_logout,
    backoffice_session,
    csrf_cookie,
    cookie_consent,
    health_check,
    finance_summary,
    backoffice_dashboard_summary,
    backoffice_analytics,
    backoffice_analytics_hourly,
    advertiser_portal,
    advertiser_analytics,
    advertiser_login,
    advertiser_profile,
    advertiser_business,
    advertiser_coupon,
    advertiser_advertisement,
    AdvertiserViewSet,
    AdvertisingPlanViewSet,
    AdvertisingSubscriptionViewSet,
    InvoiceViewSet,
    AdvertisementViewSet,
    BackofficeNotificationViewSet,
    push_config,
    push_subscription,
)

router = SimpleRouter()


def api_not_found(request):
    return JsonResponse({"detail": "Not found."}, status=404)
router.register("backoffice/categories", ManagedCategoryViewSet, basename="backoffice-category")
router.register("backoffice/tags", ManagedTagViewSet, basename="backoffice-tag")
router.register("backoffice/reviews", ManagedReviewViewSet, basename="backoffice-review")
router.register("backoffice/users", ManagedUserViewSet, basename="backoffice-user")
router.register("categories", CategoryViewSet, basename="category")
router.register("businesses", BusinessViewSet, basename="business")
router.register("reviews", ReviewViewSet, basename="review")
router.register("coupons", CouponViewSet, basename="coupon")
router.register("events", EventViewSet, basename="event")
router.register("useful-numbers", UsefulNumberViewSet, basename="useful-number")
router.register("backoffice/businesses", BackofficeBusinessViewSet, basename="backoffice-business")
router.register("backoffice/coupons", BackofficeCouponViewSet, basename="backoffice-coupon")
router.register("backoffice/events", BackofficeEventViewSet, basename="backoffice-event")
router.register("backoffice/useful-numbers", BackofficeUsefulNumberViewSet, basename="backoffice-useful-number")
router.register("backoffice/advertisers", AdvertiserViewSet, basename="backoffice-advertiser")
router.register("backoffice/plans", AdvertisingPlanViewSet, basename="backoffice-plan")
router.register("backoffice/subscriptions", AdvertisingSubscriptionViewSet, basename="backoffice-subscription")
router.register("backoffice/invoices", InvoiceViewSet, basename="backoffice-invoice")
router.register("backoffice/advertisements", AdvertisementViewSet, basename="backoffice-advertisement")
router.register("backoffice/notifications", BackofficeNotificationViewSet, basename="backoffice-notification")

from . import guide_analytics, business_video, business_audience

urlpatterns = [
    path("advertiser/video/<slug:slug>/", business_video.manage),
    path("public/video/<slug:slug>/", business_video.public),
    path("public/video/<slug:slug>/mp4/", business_video.public, {"stream": True}),
    path("guide/visit/", guide_analytics.collect),
    path("backoffice/guide-report/", guide_analytics.report),
    path("business-audience/<str:business_ref>/", business_audience.submit, name="business-audience-submit"),
    path("advertiser/audience/", business_audience.advertiser_report, name="advertiser-audience-report"),
    path("map/config/", map_config),
    path("map/businesses/", map_businesses),
    path("map/locations/", map_locations),
    path("coupons/<int:coupon_id>/claim/", claim_coupon, name="coupon-claim"),
    path("advertiser/vouchers/", advertiser_vouchers, name="advertiser-vouchers"),
    path("auth/password-reset/", request_password_reset, name="password-reset"),
    path("auth/password-reset/confirm/", confirm_password_reset, name="password-reset-confirm"),
    path("health/", health_check, name="health-check"),
    path("auth/csrf/", csrf_cookie, name="csrf-cookie"),
    path("privacy/cookie-consent/", cookie_consent, name="cookie-consent"),
    path("social-media/settings/", social_media.settings_view, name="social-media-settings"),
    path("social-media/cover/", social_media.cover_image, name="social-media-cover"),
    path("social-media/posts/", social_media.posts, name="social-media-posts"),
    path("social-media/posts/<int:post_id>/", social_media.post_detail, name="social-media-post-detail"),
    path("social-media/posts/<int:post_id>/image/", social_media.post_image, name="social-media-post-image"),
    path("auth/login/", backoffice_login, name="backoffice-login"),
    path("auth/advertiser/login/", advertiser_login, name="advertiser-login"),
    path("auth/logout/", backoffice_logout, name="backoffice-logout"),
    path("auth/session/", backoffice_session, name="backoffice-session"),
    path("backoffice/finance-summary/", finance_summary, name="finance-summary"),
    path("backoffice/dashboard-summary/", backoffice_dashboard_summary, name="backoffice-dashboard-summary"),
    path("backoffice/analytics/", backoffice_analytics, name="backoffice-analytics"),
    path("backoffice/analytics/hourly/", backoffice_analytics_hourly, name="backoffice-analytics-hourly"),
    path("advertiser/portal/", advertiser_portal, name="advertiser-portal"),
    path("advertiser/analytics/", advertiser_analytics, name="advertiser-analytics"),
    path("advertiser/profile/", advertiser_profile, name="advertiser-profile"),
    path("advertiser/businesses/<slug:slug>/", advertiser_business, name="advertiser-business"),
    path("advertiser/coupons/", advertiser_coupon, name="advertiser-coupon-create"),
    path("advertiser/coupons/<int:coupon_id>/", advertiser_coupon, name="advertiser-coupon"),
    path("advertiser/advertisements/<int:advertisement_id>/", advertiser_advertisement, name="advertiser-advertisement"),
    path("backoffice/push/config/", push_config, name="push-config"),
    path("backoffice/push/test/", push_test, name="push-test"),
    path("backoffice/push/subscription/", push_subscription, name="push-subscription"),
    path("", include(router.urls)),
    re_path(r"^.*$", api_not_found),
]
