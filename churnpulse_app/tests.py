"""Comprehensive tests for ChurnPulse AI Django views, roles, profile pictures, and ML APIs."""

import io
import json
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from churnpulse_app.models import RetentionCampaignLog, UserProfile


def _make_test_png() -> SimpleUploadedFile:
    buf = io.BytesIO()
    img = Image.new("RGB", (16, 16), color=(56, 189, 248))
    img.save(buf, format="PNG")
    buf.seek(0)
    return SimpleUploadedFile("avatar.png", buf.read(), content_type="image/png")


class ChurnPulsePortalTests(TestCase):
    def setUp(self) -> None:
        self.admin = User.objects.create_user(username="adm", email="adm@test.com", password="Password123")
        self.admin.profile.role = UserProfile.ROLE_ADMIN
        self.admin.profile.save()

        self.manager = User.objects.create_user(username="mgr", email="mgr@test.com", password="Password123")
        self.manager.profile.role = UserProfile.ROLE_MANAGER
        self.manager.profile.save()

        self.analyst = User.objects.create_user(username="ana", email="ana@test.com", password="Password123")
        self.analyst.profile.role = UserProfile.ROLE_ANALYST
        self.analyst.profile.save()

    def test_landing_and_auth_pages_render(self) -> None:
        for name in ("landing", "login", "register"):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200)

    def test_register_with_role_and_avatar_preset(self) -> None:
        resp = self.client.post(
            reverse("register"),
            data={
                "username": "new_mgr",
                "first_name": "Nina",
                "last_name": "Roy",
                "email": "nina@churnpulse.ai",
                "role": UserProfile.ROLE_MANAGER,
                "department": "Retention Ops",
                "avatar_preset": "emerald-shield",
                "password1": "StrongPass99!",
                "password2": "StrongPass99!",
            },
        )
        self.assertRedirects(resp, reverse("home"))
        created = User.objects.get(username="new_mgr")
        self.assertEqual(created.profile.role, UserProfile.ROLE_MANAGER)
        self.assertEqual(created.profile.avatar_preset, "emerald-shield")

    def test_login_home_profile_and_logout(self) -> None:
        self.client.login(username="mgr", password="Password123")
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)

        logout_resp = self.client.get(reverse("logout"))
        self.assertRedirects(logout_resp, reverse("landing"))

    @override_settings(MEDIA_ROOT=tempfile.gettempdir())
    def test_edit_profile_with_profile_pic_upload_and_change_password(self) -> None:
        self.client.login(username="ana", password="Password123")
        edit_resp = self.client.post(
            reverse("edit_profile"),
            data={
                "first_name": "Liam",
                "last_name": "Chen",
                "email": "ana@test.com",
                "role": UserProfile.ROLE_ANALYST,
                "department": "Data Science",
                "phone": "555-0100",
                "bio": "ML engineer",
                "avatar_preset": "violet-orbit",
                "profile_pic": _make_test_png(),
            },
        )
        self.assertRedirects(edit_resp, reverse("profile"))
        self.analyst.profile.refresh_from_db()
        self.assertTrue(bool(self.analyst.profile.profile_pic))
        self.assertEqual(self.analyst.profile.avatar_preset, "violet-orbit")

        pw_resp = self.client.post(
            reverse("change_password"),
            data={
                "old_password": "Password123",
                "new_password1": "NewSecret456!",
                "new_password2": "NewSecret456!",
            },
        )
        self.assertRedirects(pw_resp, reverse("profile"))
        self.analyst.refresh_from_db()
        self.assertTrue(self.analyst.check_password("NewSecret456!"))

    def test_role_workspaces_and_permissions(self) -> None:
        # Analyst can view analyst dashboard, not admin dashboard
        self.client.login(username="ana", password="Password123")
        self.assertEqual(self.client.get(reverse("analyst_dashboard")).status_code, 200)
        self.assertRedirects(self.client.get(reverse("admin_dashboard")), reverse("home"))

        # Manager can view manager dashboard and dispatch an offer
        self.client.login(username="mgr", password="Password123")
        self.assertEqual(self.client.get(reverse("manager_dashboard")).status_code, 200)
        self.client.post(
            reverse("manager_dashboard"),
            data={
                "customer_id": "1234-ABCDE",
                "offer_code": "FIBER-SAVE-10",
                "action_title": "10% Fibre Loyalty Discount",
                "churn_probability": "82.4",
            },
        )
        self.assertTrue(RetentionCampaignLog.objects.filter(customer_id="1234-ABCDE").exists())

        # Admin can view admin dashboard and update another user's role
        self.client.login(username="adm", password="Password123")
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 200)
        self.client.post(
            reverse("admin_dashboard"),
            data={
                "action": "update_role",
                "user_id": self.analyst.id,
                "role": UserProfile.ROLE_MANAGER,
            },
        )
        self.analyst.profile.refresh_from_db()
        self.assertEqual(self.analyst.profile.role, UserProfile.ROLE_MANAGER)

    def test_ml_api_endpoints_via_django(self) -> None:
        health = self.client.get(reverse("api_health")).json()
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["total_records"], 7043)

        overview = self.client.get(reverse("api_overview")).json()
        self.assertEqual(len(overview["encoding_catalog"]), 16)

        sim = self.client.post(
            reverse("api_simulate"),
            data=json.dumps(
                {
                    "baseline": {
                        "Contract": "Month-to-month",
                        "InternetService": "Fiber optic",
                        "TechSupport": "No",
                        "OnlineSecurity": "No",
                        "tenure": 3,
                        "MonthlyCharges": 95.0,
                    },
                    "overrides": {
                        "Contract": "Two year",
                        "TechSupport": "Yes",
                        "tenure": 36,
                    },
                    "threshold": 70,
                }
            ),
            content_type="application/json",
        ).json()
        self.assertTrue(sim["risk_reduced"])
