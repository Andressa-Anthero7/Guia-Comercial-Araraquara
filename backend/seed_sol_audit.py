"""Optional SOL fixtures, used only by the disposable integration runner."""
import json
from datetime import timedelta
from pathlib import Path


def seed_sol_audit(source):
    from django.contrib.auth import get_user_model
    from django.utils import timezone
    from core.models import Advertiser, Advertisement, AdvertisingPlan, AdvertisingSubscription, Business, Invoice

    data = json.loads(Path(source).read_text(encoding="utf-8"))
    user = get_user_model().objects.create_user("sol.automotivo", password="local-sol-audit-only")
    profile = Advertiser.objects.create(name=data["advertiser"]["name"], user=user, status="active")
    fields = {f.name for f in Business._meta.fields if not f.is_relation} - {"id", "created_at", "updated_at"}
    for row in data["businesses"]:
        business = Business.objects.create(**{k: v for k, v in row.items() if k in fields})
        profile.businesses.add(business)
        for ad in data["advertisements"]:
            if ad["business"] == row["id"]:
                ad_fields = {f.name for f in Advertisement._meta.fields if not f.is_relation} - {"id", "created_at", "updated_at"}
                Advertisement.objects.create(business=business, **{k: v for k, v in ad.items() if k in ad_fields})
    paid = Business.objects.create(name="Empresa paga da auditoria", street="Rua Teste", number="1", phone_whatsapp="16999990000", plan_type="paid", status="active")
    profile.businesses.add(paid)
    plan = AdvertisingPlan.objects.create(name="Plano da auditoria", price="100", plan_type="paid", includes_coupons=True)
    today = timezone.localdate()
    subscription = AdvertisingSubscription.objects.create(advertiser=profile, business=paid, plan=plan, agreed_price="100", start_date=today, next_due_date=today)
    for status, days, amount in [("open", -1, "100"), ("open", 10, "50"), ("paid", -1, "80"), ("cancelled", -1, "300")]:
        Invoice.objects.create(subscription=subscription, description=f"Auditoria {status} {days}", amount=amount, due_date=today+timedelta(days=days), reference_month=today.replace(day=1), status=status)
