import base64
from io import BytesIO
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from .models import Advertiser, Business, BusinessImage, Tag


PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl6pAAAAABJRU5ErkJggg=="


class PublicPortalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(username="public-test-staff", is_staff=True)
        cls.business = Business.objects.create(
            name="Fotos publicadas", street="Rua Teste", number="1", phone="1633330000",
            phone_whatsapp="5516999990000", plan_type="paid", status="active", image_url=PNG, logo_image=PNG,
            public_subdomain="fotos-publicadas", email="contato@example.com",
        )
        cls.photo = BusinessImage.objects.create(business=cls.business, image=PNG, alt_text="Fachada")

    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin = APIClient()
        self.admin.force_authenticate(self.staff)
        push = patch("core.signals.send_notification_push")
        push.start()
        self.addCleanup(push.stop)

    def registration(self, **overrides):
        return {
            "name": "Cadastro público", "street": "Rua Nova", "number": "100",
            "phone": "(16) 3333-1234", "phone_whatsapp": "5516999991234", "image_url": PNG,
            **overrides,
        }

    def test_public_form_persists_contacts_and_cover_but_requires_approval(self):
        response = self.client.post(
            "/api/businesses/", urlencode(self.registration(status="active", plan_type="paid", is_featured="true")),
            content_type="application/x-www-form-urlencoded",
        )
        self.assertEqual(response.status_code, 201, response.data)
        business = Business.objects.get(pk=response.data["id"])
        self.assertEqual(business.phone, "(16) 3333-1234")
        self.assertEqual(business.phone_whatsapp, "5516999991234")
        self.assertEqual(business.image_url, PNG)
        self.assertEqual((business.status, business.plan_type, business.is_featured), ("pending", "free", False))
        self.assertNotIn("base64", response.data["image_url"])
        self.assertEqual(self.client.get(urlsplit(response.data["image_url"]).path).status_code, 404)
        approved = self.admin.patch(f"/api/backoffice/businesses/{business.slug}/", {"status": "active"}, format="json")
        self.assertEqual(approved.status_code, 200)
        cover = self.client.get(urlsplit(response.data["image_url"]).path)
        self.assertEqual(cover.status_code, 200)
        self.assertEqual(cover.content, base64.b64decode(PNG.split(",")[1]))

    def test_public_registration_accepts_external_cover(self):
        response = self.client.post("/api/businesses/", self.registration(image_url="https://example.com/cover.jpg"), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Business.objects.get(pk=response.data["id"]).image_url, "https://example.com/cover.jpg")

    def test_public_registration_rejects_invalid_or_active_content_images(self):
        for value in ("data:image/png;base64,broken!", "data:text/html;base64,PGgxPk9pPC9oMT4=", "javascript:alert(1)", "data:image/png;base64,aGVsbG8="):
            with self.subTest(value=value):
                before = Business.objects.count()
                response = self.client.post("/api/businesses/", self.registration(image_url=value), format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn("image_url", response.data)
                self.assertEqual(Business.objects.count(), before)

    @override_settings(FILE_UPLOAD_MAX_MEMORY_SIZE=16)
    def test_public_registration_rejects_image_above_configured_limit(self):
        response = self.client.post("/api/businesses/", self.registration(), format="json")
        self.assertEqual(response.status_code, 400)

    def test_registration_rolls_back_when_tag_write_fails(self):
        before = Business.objects.count()
        with patch("core.serializers.Tag.objects.get_or_create", side_effect=RuntimeError("test failure")):
            with self.assertRaises(RuntimeError):
                self.client.post("/api/businesses/", self.registration(tags=["Teste"]), format="json")
        self.assertEqual(Business.objects.count(), before)

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_catalog_and_detail_expose_gallery_urls_and_metadata_without_base64(self):
        other = BusinessImage.objects.create(business=self.business, image="https://example.com/inside.jpg", alt_text="Interior", order=1)
        listing = self.client.get("/api/businesses/", HTTP_HOST="guiacomararaquara.com.br")
        full_listing = self.client.get(
            "/api/businesses/",
            HTTP_HOST="guiacomararaquara.com.br",
            HTTP_REFERER="https://guiacomararaquara.com.br/?subdomain=fotos-publicadas",
        )
        detail = self.client.get(f"/api/businesses/{self.business.slug}/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(detail.status_code, 200)
        listed = next(item for item in listing.data if item["id"] == self.business.pk)
        self.assertEqual(len(listed["images"]), 1)
        self.assertEqual(listed["images"][0]["image"], listed["image_url"])
        self.assertEqual(detail.data["images"][1], {"id": other.pk, "image": other.image, "alt_text": "Interior", "order": 1})
        self.assertNotIn("base64", str(listing.data))
        self.assertNotIn("base64", str(detail.data))
        self.assertNotIn("email", listed)
        self.assertNotIn("full_address", listed)
        self.assertEqual(set(listed["benefits"]), {"plan_type", "featured", "includes_custom_page"})
        self.assertLess(len(listing.content), len(full_listing.content))
        full_listed = next(item for item in full_listing.data if item["id"] == self.business.pk)
        self.assertEqual(len(full_listed["images"]), 2)
        self.assertIn("email", full_listed)
        self.assertIn("full_address", full_listed)
        self.assertIn("email", detail.data)

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_public_list_delivers_logo_as_cacheable_image_url(self):
        response = self.client.get("/api/businesses/", HTTP_HOST="guiacomararaquara.com.br")
        listed = next(item for item in response.data if item["id"] == self.business.pk)
        logo = self.client.get(urlsplit(listed["logo_image"]).path + "?" + urlsplit(listed["logo_image"]).query)
        self.assertEqual(logo.status_code, 200)
        self.assertEqual(logo.content, base64.b64decode(PNG.split(",")[1]))
        self.assertEqual(logo["Cache-Control"], "public, max-age=3600")

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_public_directory_query_reads_only_card_and_filter_columns(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get("/api/businesses/", HTTP_HOST="guiacomararaquara.com.br")
        self.assertEqual(response.status_code, 200)
        main_query = next(query["sql"] for query in queries.captured_queries if 'FROM "core_business"' in query["sql"] and "JOIN \"core_category\"" in query["sql"])
        self.assertIn('"core_business"."description"', main_query)
        self.assertNotIn('"core_business"."email"', main_query)
        self.assertNotIn('"core_business"."google_analytics_id"', main_query)

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_public_directory_returns_featured_and_paged_regular_businesses(self):
        regular = [Business.objects.create(
            name=f"Paginacao comercio {index:02}", street="Rua Teste", number=str(index),
            phone_whatsapp="5516999990000", status=Business.Status.ACTIVE,
        ) for index in range(13)]
        featured = Business.objects.create(
            name="Paginacao destaque", street="Rua Teste", number="20",
            phone_whatsapp="5516999990000", status=Business.Status.ACTIVE,
            plan_type=Business.PlanType.PAID, is_featured=True,
        )

        first = self.client.get("/api/businesses/directory/?q=paginacao&page=1&page_size=6&order_seed=123", HTTP_HOST="guiacomararaquara.com.br")
        second = self.client.get("/api/businesses/directory/?q=paginacao&page=2&page_size=6&order_seed=123", HTTP_HOST="guiacomararaquara.com.br")
        third = self.client.get("/api/businesses/directory/?q=paginacao&page=3&page_size=6&order_seed=123", HTTP_HOST="guiacomararaquara.com.br")

        self.assertEqual((first.status_code, second.status_code, third.status_code), (200, 200, 200))
        self.assertEqual((first.data["count"], first.data["pages"], first.data["featured_count"]), (13, 3, 1))
        self.assertEqual(first.data["featured"][0]["id"], featured.pk)
        self.assertEqual([len(first.data["results"]), len(second.data["results"]), len(third.data["results"])], [6, 6, 1])
        ids = [item["id"] for response in (first, second, third) for item in response.data["results"]]
        self.assertEqual(set(ids), {business.pk for business in regular})
        self.assertEqual(len(ids), len(set(ids)))
        repeated = self.client.get("/api/businesses/directory/?q=paginacao&page=1&page_size=6&order_seed=123", HTTP_HOST="guiacomararaquara.com.br")
        self.assertEqual([item["id"] for item in repeated.data["results"]], [item["id"] for item in first.data["results"]])

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_featured_batches_are_balanced_and_stable_across_pagination(self):
        featured = [Business.objects.create(
            name=f"Rotacao destaque {index:02}", street="Rua Teste", number=str(index),
            phone_whatsapp="5516999990000", status=Business.Status.ACTIVE,
            plan_type=Business.PlanType.PAID, is_featured=True,
        ) for index in range(6)]

        first = self.client.get("/api/businesses/directory/?page=1&page_size=6&order_seed=12345", HTTP_HOST="guiacomararaquara.com.br")
        second_page = self.client.get("/api/businesses/directory/?page=2&page_size=6&order_seed=12345", HTTP_HOST="guiacomararaquara.com.br")
        repeated = self.client.get("/api/businesses/directory/?page=1&page_size=6&order_seed=12345", HTTP_HOST="guiacomararaquara.com.br")
        first_ids = [item["id"] for item in first.data["featured"]]

        self.assertEqual(first.status_code, 200)
        self.assertEqual(len(first_ids), 3)
        self.assertEqual([item["id"] for item in second_page.data["featured"]], first_ids)
        self.assertEqual([item["id"] for item in repeated.data["featured"]], first_ids)

        next_visit = self.client.get("/api/businesses/directory/?page=1&page_size=6&order_seed=67890", HTTP_HOST="guiacomararaquara.com.br")
        next_ids = {item["id"] for item in next_visit.data["featured"]}
        self.assertEqual(len(next_ids), 3)
        self.assertTrue(next_ids.isdisjoint(first_ids))
        self.assertEqual(len(next_ids | set(first_ids)), len(featured))

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_public_directory_search_ignores_accents_and_includes_tags(self):
        business = Business.objects.create(
            name="Açaí da Praça", street="Rua Teste", number="1",
            phone_whatsapp="5516999990000", status=Business.Status.ACTIVE,
        )
        business.tags.add(Tag.objects.create(name="Alimentação"))

        response = self.client.get(
            "/api/businesses/directory/?q=alimentacao&page_size=6&order_seed=7",
            HTTP_HOST="guiacomararaquara.com.br",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], business.pk)

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_directory_card_covers_use_cached_webp_without_changing_original(self):
        source = Image.effect_noise((600, 400), 90).convert("RGB")
        encoded_image = BytesIO()
        source.save(encoded_image, format="PNG", compress_level=1)
        original = encoded_image.getvalue()
        value = "data:image/png;base64," + base64.b64encode(original).decode("ascii")
        business = Business.objects.create(
            name="Capa otimizada", street="Rua Teste", number="1",
            phone_whatsapp="5516999990000", status=Business.Status.ACTIVE, image_url=value,
        )

        listing = self.client.get("/api/businesses/directory/?q=capa%20otimizada", HTTP_HOST="guiacomararaquara.com.br")
        image_url = listing.data["results"][0]["image_url"]
        self.assertIn("size=card", image_url)
        card = self.client.get(urlsplit(image_url).path + "?" + urlsplit(image_url).query, HTTP_HOST="guiacomararaquara.com.br")
        full = self.client.get(f"/api/businesses/{business.slug}/cover/", HTTP_HOST="guiacomararaquara.com.br")

        self.assertEqual(card.status_code, 200)
        self.assertEqual(card["Content-Type"], "image/webp")
        self.assertLess(len(card.content), len(original) * 0.95)
        self.assertEqual(full["Content-Type"], "image/png")
        self.assertEqual(full.content, original)
        self.assertEqual(card["Cache-Control"], "public, max-age=3600")

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_tenant_host_keeps_full_profile_and_only_loads_its_business(self):
        response = self.client.get(
            "/api/businesses/", HTTP_HOST="fotos-publicadas.guiacomararaquara.com.br"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["slug"], self.business.slug)
        self.assertEqual(response.data[0]["email"], "contato@example.com")
        self.assertEqual(len(response.data[0]["images"]), 1)

    @override_settings(ALLOWED_HOSTS=["*"])
    def test_subdomain_preview_referer_keeps_full_catalog(self):
        response = self.client.get(
            "/api/businesses/",
            HTTP_HOST="guiacomararaquara.com.br",
            HTTP_REFERER="http://localhost:3000/?subdomain=fotos-publicadas",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data)
        previewed = next(item for item in response.data if item["id"] == self.business.pk)
        self.assertEqual(previewed["email"], "contato@example.com")

    def test_gallery_binary_is_cacheable_and_scoped_to_published_owner(self):
        path = f"/api/businesses/{self.business.slug}/images/{self.photo.pk}/"
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response["Cache-Control"], "public, max-age=3600")
        self.assertEqual(response.content, base64.b64decode(PNG.split(",")[1]))
        other = Business.objects.create(name="Outro", street="Rua", number="2", phone_whatsapp="5516999990001", status="active")
        self.assertEqual(self.client.get(f"/api/businesses/{other.slug}/images/{self.photo.pk}/").status_code, 404)
        Business.objects.filter(pk=self.business.pk).update(status="pending")
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get(f"/api/businesses/{self.business.slug}/cover/").status_code, 404)

    def test_replaced_cover_gets_a_new_cache_url(self):
        path = f"/api/businesses/{self.business.slug}/"
        before = self.client.get(path).data["image_url"]
        replacement = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
        Business.objects.filter(pk=self.business.pk).update(image_url=replacement)
        after = self.client.get(path).data["image_url"]
        self.assertNotEqual(before, after)
        response = self.client.get(after)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, base64.b64decode(replacement.split(",")[1]))

    def test_advertiser_phone_edit_preserves_whatsapp_and_gallery(self):
        user = get_user_model().objects.create_user(username="public-test-advertiser")
        advertiser = Advertiser.objects.create(name="Responsável", user=user)
        advertiser.businesses.add(self.business)
        self.client.force_authenticate(user)
        response = self.client.patch(f"/api/advertiser/businesses/{self.business.slug}/", {"phone": "1633331111"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.business.refresh_from_db()
        self.assertEqual(self.business.phone, "1633331111")
        self.assertEqual(self.business.phone_whatsapp, "5516999990000")
        self.assertTrue(self.business.images.filter(pk=self.photo.pk).exists())
