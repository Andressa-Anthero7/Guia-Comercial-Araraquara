from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from .models import Advertiser, Business, Coupon, CouponVoucher


class CouponRedemptionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.business = Business.objects.create(name="Empresa", street="Rua", number="1", phone_whatsapp="16999999999", status="active", plan_type="paid")
        self.coupon = Coupon.objects.create(business=self.business, title="Oferta", description="Condições originais", discount_code="PROMO")
        self.owner = get_user_model().objects.create_user("owner")
        self.other = get_user_model().objects.create_user("other")
        self.advertiser = Advertiser.objects.create(user=self.owner, name="Empresa")
        self.advertiser.businesses.add(self.business)
        Advertiser.objects.create(user=self.other, name="Outra")
        self.public = APIClient()
        self.cashier = APIClient()
        self.cashier.force_authenticate(self.owner)
        self.url = f"/api/coupons/{self.coupon.pk}/claim/"
        self.desk = "/api/advertiser/vouchers/"

    def claim(self, **kwargs):
        return self.public.post(self.url, {"customer_name": "Cliente Teste", "whatsapp": "(16) 99999-1234", "consent": True, **kwargs}, format="json")

    def test_issue_unique_codes_normalize_phone_and_keep_private(self):
        first = self.claim()
        second = self.claim(whatsapp="16999991235")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(first.data["whatsapp"], "5516999991234")
        self.assertNotEqual(first.data["code"], second.data["code"])
        self.assertEqual(len(first.data["code"]), 20)
        self.assertIn("no-store", first["Cache-Control"])
        self.assertEqual(self.claim(whatsapp="+55 16 99999-1234").status_code, 409)
        self.assertNotIn("customer_name", self.public.get("/api/coupons/").data[0])
        self.assertIn(self.public.get(self.desk).status_code, [401, 403])

    def test_requires_name_mobile_and_consent(self):
        for payload in [{"customer_name": " "}, {"whatsapp": "123"}, {"consent": False}]:
            self.assertEqual(self.claim(**payload).status_code, 400)
        self.assertEqual(CouponVoucher.objects.count(), 0)

    def test_confirm_is_required_and_redeem_is_single_use(self):
        code = self.claim().data["code"]
        self.assertEqual(self.cashier.post(self.desk, {"code": code}, format="json").status_code, 400)
        data = {"code": code, "confirm": True}
        first = self.cashier.post(self.desk, data, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data["status"], "redeemed")
        self.assertEqual(self.cashier.post(self.desk, data, format="json").status_code, 409)
        voucher = CouponVoucher.objects.get(code=code)
        self.assertEqual(voucher.redeemed_by, self.owner)
        self.assertIsNotNone(voucher.redeemed_at)

    def test_other_advertiser_cannot_read_or_redeem(self):
        code = self.claim().data["code"]
        self.cashier.force_authenticate(self.other)
        self.assertEqual(self.cashier.get(self.desk, {"q": code}).data["results"], [])
        self.assertEqual(self.cashier.post(self.desk, {"code": code, "confirm": True}, format="json").status_code, 404)
        self.assertIsNone(CouponVoucher.objects.get().redeemed_at)

    def test_expired_paused_unpublished_and_unpaid_are_rejected(self):
        code = self.claim().data["code"]
        for field, value, restore in [("is_active", False, True), ("expires_at", timezone.localdate() - timedelta(days=1), None), ("starts_at", timezone.localdate() + timedelta(days=1), None)]:
            setattr(self.coupon, field, value); self.coupon.save()
            self.assertEqual(self.claim(whatsapp="16999991235").status_code, 404)
            self.assertEqual(self.cashier.post(self.desk, {"code": code, "confirm": True}, format="json").status_code, 409)
            setattr(self.coupon, field, restore); self.coupon.save()
        for field, value, restore in [("status", "suspended", "active"), ("plan_type", "free", "paid")]:
            setattr(self.business, field, value); self.business.save()
            self.assertEqual(self.claim(whatsapp="16999991235").status_code, 404)
            self.assertEqual(self.cashier.post(self.desk, {"code": code, "confirm": True}, format="json").status_code, 409)
            setattr(self.business, field, restore); self.business.save()

    def test_snapshot_and_search_and_inactive_account(self):
        code = self.claim().data["code"]
        self.coupon.description = "Oferta modificada"; self.coupon.save()
        for query in [code, "Cliente", "(16) 99999-1234"]:
            results = self.cashier.get(self.desk, {"q": query}).data["results"]
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["description"], "Condições originais")
        self.advertiser.status = "inactive"; self.advertiser.save()
        self.assertEqual(self.cashier.get(self.desk).status_code, 403)

    def test_issued_offer_cannot_be_moved_or_deleted(self):
        self.claim()
        staff = get_user_model().objects.create_user("staff", is_staff=True)
        self.cashier.force_authenticate(staff)
        other = Business.objects.create(name="Outro", street="Rua", number="1", status="active", plan_type="paid")
        url = f"/api/backoffice/coupons/{self.coupon.pk}/"
        self.assertEqual(self.cashier.patch(url, {"business": other.slug}, format="json").status_code, 400)
        self.assertEqual(self.cashier.delete(url).status_code, 409)

    def test_original_expiry_is_honored_even_if_offer_extended(self):
        self.claim()
        CouponVoucher.objects.update(expires_at=timezone.localdate() - timedelta(days=1))
        voucher = CouponVoucher.objects.get()
        self.assertEqual(self.cashier.post(self.desk, {"code": voucher.code, "confirm": True}, format="json").status_code, 409)

    def test_atomic_update_does_not_overwrite_another_cashier(self):
        code = self.claim().data["code"]
        def simultaneous_redemption(voucher):
            CouponVoucher.objects.filter(pk=voucher.pk).update(redeemed_at=timezone.now(), redeemed_by=self.other)
            return {"status": "ready"}
        with patch("core.coupon_redemption.voucher_data", side_effect=simultaneous_redemption):
            self.assertEqual(self.cashier.post(self.desk, {"code": code, "confirm": True}, format="json").status_code, 409)
        self.assertEqual(CouponVoucher.objects.get().redeemed_by, self.other)

    def test_quantity_exhausts_at_issue_but_allows_redemption(self):
        self.coupon.quantity = 1
        self.coupon.save()
        first = self.claim()
        self.assertEqual(first.status_code, 201)
        self.assertEqual(self.claim(whatsapp="16999994321").status_code, 409)
        self.coupon.refresh_from_db()
        self.assertEqual((self.coupon.issued_count, self.coupon.remaining_quantity), (1, 0))
        self.assertEqual(self.cashier.post(self.desk, {"code": first.data["code"], "confirm": True}, format="json").status_code, 200)
        self.assertEqual(self.public.get("/api/coupons/").data[0]["remaining_quantity"], 0)
        self.assertEqual(self.claim(whatsapp="16999994321").status_code, 409)

    def test_duplicate_does_not_consume_stock_and_stale_save_preserves_counter(self):
        self.coupon.quantity = 3
        self.coupon.save()
        self.claim()
        self.assertEqual(self.claim().status_code, 409)
        self.coupon.title = "Novo título"
        self.coupon.save()
        self.coupon.refresh_from_db()
        self.assertEqual((self.coupon.issued_count, self.coupon.remaining_quantity), (1, 2))

    def test_quantity_edit_cannot_go_below_issued_or_modify_counter(self):
        self.claim()
        self.claim(whatsapp="16999994321")
        url = f"/api/advertiser/coupons/{self.coupon.pk}/"
        self.assertEqual(self.cashier.patch(url, {"quantity": 1}, format="json").status_code, 400)
        for value in [0, -1, 1.5]:
            self.assertEqual(self.cashier.patch(url, {"quantity": value}, format="json").status_code, 400)
        result = self.cashier.patch(url, {"quantity": 2, "issued_count": 0}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual((result.data["issued_count"], result.data["remaining_quantity"]), (2, 0))
        self.assertEqual(self.claim(whatsapp="16999994322").status_code, 409)
        self.assertEqual(self.cashier.patch(url, {"quantity": 3}, format="json").status_code, 200)
        self.assertEqual(self.claim(whatsapp="16999994322").status_code, 201)
        result = self.cashier.patch(url, {"quantity": None}, format="json")
        self.assertIsNone(result.data["remaining_quantity"])
        self.assertEqual(result.data["issued_count"], 3)

    def test_migration_counts_preexisting_vouchers_without_imposing_limit(self):
        import importlib
        from types import SimpleNamespace
        from django.apps import apps
        from django.db import connection
        CouponVoucher.objects.create(coupon=self.coupon, customer_name="Anterior", whatsapp="5516999991111", offer_title="Anterior", offer_description="Condições")
        importlib.import_module("core.migrations.0020_coupon_issued_count_coupon_quantity").count_existing(apps, SimpleNamespace(connection=connection))
        self.coupon.refresh_from_db()
        self.assertEqual(self.coupon.issued_count, 1)
        self.assertIsNone(self.coupon.quantity)
