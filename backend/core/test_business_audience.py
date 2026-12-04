from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from .models import Advertiser, Business, BusinessAudienceSurvey


class BusinessAudienceSurveyTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("audience-advertiser", password="test-password")
        self.advertiser = Advertiser.objects.create(user=self.user, name="Anunciante", status="active")
        self.business = Business.objects.create(name="Loja vinculada", slug="loja-vinculada", status="active")
        self.advertiser.businesses.add(self.business)
        self.other_user = get_user_model().objects.create_user("other-audience-advertiser", password="test-password")
        self.other_advertiser = Advertiser.objects.create(user=self.other_user, name="Outro anunciante", status="active")
        self.other_business = Business.objects.create(name="Outra loja", slug="outra-loja", status="active")
        self.other_advertiser.businesses.add(self.other_business)

    def _submit(self, business, *, analytics=True, region="city", age="25-34", gender="woman"):
        client = APIClient()
        session = client.session
        session["gca_cookie_consent"] = {"version": 1, "analytics": analytics, "marketing": False}
        session.save()
        return client.post(f"/api/business-audience/{business.slug}/", {
            "region": region, "age": age, "gender": gender, "profile": "buy", "share": True,
        }, format="json", HTTP_USER_AGENT="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile")

    def test_survey_collection_is_suspended(self):
        self.assertEqual(self._submit(self.business, analytics=False).status_code, 410)
        self.assertEqual(self._submit(self.business).status_code, 410)
        self.assertEqual(BusinessAudienceSurvey.objects.filter(business=self.business).count(), 0)

    def test_old_survey_endpoint_rejects_collection(self):
        payload = {"region": "near", "age": "35-44", "gender": "man", "profile": "events", "share": True}
        path = f"/api/business-audience/{self.business.slug}/"
        self.assertEqual(APIClient().post(path, payload, format="json").status_code, 410)
        self.assertEqual(BusinessAudienceSurvey.objects.filter(business=self.business).count(), 0)

    def test_report_hides_survey_data_and_remains_scoped(self):
        client = APIClient()
        client.force_authenticate(self.user)
        day = timezone.localdate().isoformat()
        report = client.get(f"/api/advertiser/audience/?start={day}&end={day}")
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report["Cache-Control"], "private, no-store")
        self.assertFalse(report.data["has_data"])
        self.assertTrue(all(not group for group in report.data["groups"].values()))

        not_owned = client.get(f"/api/advertiser/audience/?start={day}&end={day}&business_id={self.other_business.pk}")
        self.assertEqual(not_owned.status_code, 404)

        low_sample = client.get(f"/api/advertiser/audience/?start={day}&end={day}&business_id={self.business.pk}")
        self.assertEqual(low_sample.status_code, 200)
        self.assertFalse(low_sample.data["has_data"])
