import base64
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from .models import GuideSocialMediaSettings


def small_jpeg_data_url():
    image = Image.new("RGB", (16, 9), "#d6a943")
    output = BytesIO()
    image.save(output, format="JPEG")
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return "data:image/jpeg;base64," + encoded


class GuideSocialMediaSettingsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = "/api/social-media/settings/"
        self.settings = GuideSocialMediaSettings.objects.get(pk=1)

    def test_public_read_returns_global_channel_settings(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["facebook_enabled"])
        self.assertTrue(response.data["instagram_enabled"])
        self.assertEqual(response.data["cover_image_url"], "")
        self.assertIn("no-store", response["Cache-Control"])

    def test_updates_require_staff_and_persist_shared_cover(self):
        payload = {
            "facebook_enabled": False,
            "instagram_enabled": True,
            "instagram_url": "https://www.instagram.com/guiacomararaquara/",
            "cover_image": small_jpeg_data_url(),
        }
        self.assertEqual(self.client.put(self.url, payload, format="json").status_code, 403)
        staff = get_user_model().objects.create_user(username="social-editor", password="test-password", is_staff=True)
        self.client.force_login(staff)

        response = self.client.put(self.url, payload, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["facebook_enabled"])
        self.assertTrue(response.data["cover_image_url"].startswith("http://testserver/api/social-media/cover/?v="))
        self.settings.refresh_from_db()
        self.assertTrue(self.settings.cover_image.startswith("data:image/jpeg;base64,"))

    def test_cover_endpoint_serves_uploaded_image(self):
        self.settings.cover_image = small_jpeg_data_url()
        self.settings.save(update_fields=["cover_image"])

        response = self.client.get("/api/social-media/cover/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertIn(b"\xff\xd8\xff", response.content[:3])

    def test_homepage_includes_uploaded_cover_in_open_graph(self):
        self.settings.cover_image = small_jpeg_data_url()
        self.settings.save(update_fields=["cover_image"])
        with TemporaryDirectory() as directory:
            Path(directory, "index.html").write_text("<!doctype html><html><head></head><body><div id=\"root\"></div></body></html>", encoding="utf-8")
            with override_settings(BACKOFFICE_DIST_ROOT=directory):
                response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'property="og:image"')
        self.assertContains(response, "/api/social-media/cover/?v=")
