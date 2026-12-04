"""Tests for Login (NPM/Username/Email), Role-Verified Register, Join Class, RBAC & Security Headers."""

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from grades.models import CourseClass


class AccountsAuthAndSecurityTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="gamalinggaa",
            email="gama.lingga@ui.ac.id",
            password="Password123!",
            first_name="Gama Lingga",
            last_name="Mahardhika",
            npm="2606887784",
            role=User.Role.MAHASISWA,
        )
        self.assistant = User.objects.create_user(
            username="asdos_ddp1a",
            email="fajar.pratama@ui.ac.id",
            password="Password123!",
            first_name="Fajar",
            last_name="Pratama",
            npm="2306123456",
            role=User.Role.ASISTEN_DOSEN,
        )
        self.course = CourseClass.objects.create(
            code="CSGE601020",
            name="Dasar-Dasar Pemrograman 1",
            class_name="DDP1 A",
            semester="Gasal 2026/2027",
            join_code="DDP1A-2026",
            assistant_invite_code="ASDOS-DDP1A-2026",
        )
        self.course.assistants.add(self.assistant)

    def test_login_supports_npm_username_and_email_and_redirects_by_role(self):
        # Login by NPM
        resp_npm = self.client.post(
            reverse("accounts:login"),
            {"identifier": "2606887784", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp_npm, reverse("dashboard:student"))
        self.client.post(reverse("accounts:logout"))

        # Login by email
        resp_email = self.client.post(
            reverse("accounts:login"),
            {"identifier": "gama.lingga@ui.ac.id", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp_email, reverse("dashboard:student"))
        self.client.post(reverse("accounts:logout"))

        # Login by username
        resp_asdos = self.client.post(
            reverse("accounts:login"),
            {"identifier": "asdos_ddp1a", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp_asdos, reverse("dashboard:assistant"))

    def test_register_mahasiswa_with_optional_class_join_code(self):
        resp = self.client.post(
            reverse("accounts:register"),
            {
                "account_type": User.Role.MAHASISWA,
                "full_name": "Bintang Ramadhan",
                "npm": "2606912345",
                "username": "bintang.ramadhan",
                "email": "bintang@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "class_code": "DDP1A-2026",
                "password1": "StrongPass2026!",
                "password2": "StrongPass2026!",
                # Malicious flags must be ignored
                "is_staff": "true",
                "is_superuser": "true",
            },
            follow=True,
        )
        self.assertRedirects(resp, reverse("dashboard:student"))
        created = User.objects.get(username="bintang.ramadhan")
        self.assertEqual(created.role, User.Role.MAHASISWA)
        self.assertFalse(created.is_staff)
        self.assertTrue(self.course.students.filter(pk=created.pk).exists())

    def test_register_asisten_requires_valid_invite_code(self):
        # Forged / invalid invite code MUST be rejected
        bad_resp = self.client.post(
            reverse("accounts:register"),
            {
                "account_type": User.Role.ASISTEN_DOSEN,
                "full_name": "Penyusup Iseng",
                "npm": "2606999888",
                "username": "penyusup",
                "email": "penyusup@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "invite_code": "KODE-PALSU",
                "password1": "StrongPass2026!",
                "password2": "StrongPass2026!",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="penyusup").exists())

        # Valid official assistant invite code creates verified Asisten Dosen assigned to that class
        ok_resp = self.client.post(
            reverse("accounts:register"),
            {
                "account_type": User.Role.ASISTEN_DOSEN,
                "full_name": "Dimas Saputra",
                "npm": "2306987654",
                "username": "dimas.saputra",
                "email": "dimas.saputra@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "invite_code": "ASDOS-DDP1A-2026",
                "password1": "StrongPass2026!",
                "password2": "StrongPass2026!",
            },
            follow=True,
        )
        self.assertRedirects(ok_resp, reverse("dashboard:assistant"))
        asdos = User.objects.get(username="dimas.saputra")
        self.assertEqual(asdos.role, User.Role.ASISTEN_DOSEN)
        self.assertFalse(asdos.is_staff)
        self.assertTrue(self.course.assistants.filter(pk=asdos.pk).exists())

    def test_join_class_enforces_student_vs_assistant_codes(self):
        # Student cannot use assistant invite code to escalate or join
        self.client.force_login(self.student)
        self.client.post(reverse("accounts:join_class"), {"code": "ASDOS-DDP1A-2026"})
        self.assertFalse(self.course.assistants.filter(pk=self.student.pk).exists())
        self.assertFalse(self.course.students.filter(pk=self.student.pk).exists())

        # Student joins properly with student join_code
        self.client.post(reverse("accounts:join_class"), {"code": "DDP1A-2026"})
        self.assertTrue(self.course.students.filter(pk=self.student.pk).exists())

    def test_logout_requires_post(self):
        self.client.force_login(self.student)
        resp = self.client.get(reverse("accounts:logout"))
        self.assertEqual(resp.status_code, 405)

    def test_open_redirect_blocked_on_login(self):
        resp = self.client.post(
            reverse("accounts:login"),
            {
                "identifier": "gamalinggaa",
                "password": "Password123!",
                "next": "https://evil.example.com/phish",
            },
        )
        self.assertRedirects(resp, reverse("dashboard:home"), fetch_redirect_response=False)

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
