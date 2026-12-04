"""Tests for Authentication, SSO UI CAS 2.0, RBAC, Profile Security, and Security Headers."""

from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from accounts.sso_ui import (
    SSOUIError,
    SSOUIPayload,
    create_mock_sso_ticket,
    parse_cas2_xml,
    sync_sso_user,
)


class AccountsAuthAndSecurityTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="gamalinggaa",
            password="Password123!",
            first_name="Gama Lingga",
            last_name="Mahardhika",
            npm="2606887784",
            sso_username="gama.lingga",
            role=User.Role.MAHASISWA,
            is_sso_linked=True,
        )
        self.assistant = User.objects.create_user(
            username="asdos_ddp1a",
            password="Password123!",
            first_name="Fajar",
            last_name="Pratama",
            npm="2306123456",
            sso_username="asdos.ddp1a",
            role=User.Role.ASISTEN_DOSEN,
            is_sso_linked=True,
        )

    def test_standard_login_redirects_by_role(self):
        resp = self.client.post(
            reverse("accounts:login"),
            {"username": "gamalinggaa", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp, reverse("dashboard:student"))

        self.client.post(reverse("accounts:logout"))

        resp2 = self.client.post(
            reverse("accounts:login"),
            {"username": "asdos_ddp1a", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp2, reverse("dashboard:assistant"))

    def test_logout_requires_post(self):
        self.client.force_login(self.student)
        resp = self.client.get(reverse("accounts:logout"))
        self.assertEqual(resp.status_code, 405)

    def test_open_redirect_blocked_on_login(self):
        resp = self.client.post(
            reverse("accounts:login"),
            {
                "username": "gamalinggaa",
                "password": "Password123!",
                "next": "https://evil.example.com/phish",
            },
        )
        self.assertRedirects(resp, reverse("dashboard:home"), fetch_redirect_response=False)

    def test_parse_cas2_xml_success(self):
        xml = """
        <cas:serviceResponse xmlns:cas='http://www.yale.edu/tp/cas'>
          <cas:authenticationSuccess>
            <cas:user>gama.lingga</cas:user>
            <cas:attributes>
              <cas:nama>Gama Lingga Mahardhika</cas:nama>
              <cas:npm>2606887784</cas:npm>
              <cas:kd_org>01.00.12.01</cas:kd_org>
              <cas:peran_user>mahasiswa</cas:peran_user>
            </cas:attributes>
          </cas:authenticationSuccess>
        </cas:serviceResponse>
        """
        payload = parse_cas2_xml(xml)
        self.assertEqual(payload.username, "gama.lingga")
        self.assertEqual(payload.npm, "2606887784")
        self.assertEqual(payload.nama, "Gama Lingga Mahardhika")
        self.assertEqual(payload.peran_user, "mahasiswa")

    def test_parse_cas2_xml_rejects_xxe_and_failure(self):
        xxe_xml = '<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><cas:serviceResponse/>'
        with self.assertRaises(SSOUIError):
            parse_cas2_xml(xxe_xml)

        fail_xml = """
        <cas:serviceResponse xmlns:cas='http://www.yale.edu/tp/cas'>
          <cas:authenticationFailure code="INVALID_TICKET">Ticket not recognized</cas:authenticationFailure>
        </cas:serviceResponse>
        """
        with self.assertRaises(SSOUIError):
            parse_cas2_xml(fail_xml)

    def test_sso_sync_never_auto_elevates_role(self):
        # Even if external claims say staff/dosen, a new user defaults strictly to Mahasiswa
        new_user = sync_sso_user(
            SSOUIPayload(
                username="mahasiswa.baru",
                nama="Mahasiswa Baru",
                npm="2606999999",
                peran_user="asisten_dosen",
            )
        )
        self.assertEqual(new_user.role, User.Role.MAHASISWA)
        self.assertFalse(new_user.is_staff)

        # Existing database Asisten Dosen retains their database-assigned role
        synced_asdos = sync_sso_user(
            SSOUIPayload(
                username="asdos.ddp1a",
                nama="Fajar Pratama",
                npm="2306123456",
                peran_user="mahasiswa",
            )
        )
        self.assertEqual(synced_asdos.pk, self.assistant.pk)
        self.assertEqual(synced_asdos.role, User.Role.ASISTEN_DOSEN)

    @override_settings(SSO_UI_MODE="mock")
    def test_mock_sso_flow_and_tampered_ticket_rejection(self):
        ticket = create_mock_sso_ticket("gama.lingga")
        resp = self.client.get(reverse("accounts:sso_callback"), {"ticket": ticket}, follow=True)
        self.assertRedirects(resp, reverse("dashboard:student"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.student.pk)

        self.client.post(reverse("accounts:logout"))

        bad_resp = self.client.get(
            reverse("accounts:sso_callback"),
            {"ticket": "MOCK-ST-tampered-invalid-signature"},
        )
        self.assertRedirects(bad_resp, reverse("accounts:login"))

    @override_settings(SSO_UI_MODE="cas")
    def test_live_cas_mode_disables_mock_portal_and_validates_ticket(self):
        mock_resp = self.client.get(reverse("accounts:sso_mock"))
        self.assertEqual(mock_resp.status_code, 404)

        with patch(
            "accounts.views.validate_cas_ticket",
            return_value=SSOUIPayload(
                username="asdos.ddp1a",
                nama="Fajar Pratama",
                npm="2306123456",
                peran_user="mahasiswa",
            ),
        ):
            resp = self.client.get(
                reverse("accounts:sso_callback"),
                {"ticket": "ST-12345-ui"},
                follow=True,
            )
            self.assertRedirects(resp, reverse("dashboard:assistant"))

    def test_profile_update_prevents_mass_assignment_privilege_escalation(self):
        self.client.force_login(self.student)
        resp = self.client.post(
            reverse("accounts:profile"),
            {
                "first_name": "Gama",
                "last_name": "Mahardhika",
                "email": "gama.lingga@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "bio": "Updated safely",
                # Malicious privilege escalation fields must be ignored
                "role": User.Role.ASISTEN_DOSEN,
                "is_staff": "true",
                "is_superuser": "true",
                "npm": "9999999999",
            },
        )
        self.assertRedirects(resp, reverse("accounts:profile"))
        self.student.refresh_from_db()
        self.assertEqual(self.student.role, User.Role.MAHASISWA)
        self.assertFalse(self.student.is_staff)
        self.assertFalse(self.student.is_superuser)
        self.assertEqual(self.student.npm, "2606887784")
        self.assertEqual(self.student.bio, "Updated safely")

    def test_security_headers_present_on_responses(self):
        self.client.force_login(self.student)
        resp = self.client.get(reverse("accounts:profile"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["X-Frame-Options"], "DENY")
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertIn("Permissions-Policy", resp)
        self.assertIn("Content-Security-Policy", resp)
        self.assertNotIn("'unsafe-inline'", resp["Content-Security-Policy"].split("style-src")[0])
        self.assertIn("no-store", resp["Cache-Control"])
