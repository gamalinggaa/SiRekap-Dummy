"""Tests for Login (NPM/Username/Email), Role-Verified Register, Join Class, RBAC & Security Headers."""

from datetime import date
from decimal import Decimal
import re

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from grades.models import Assessment, ClassRoster, CourseClass, Grade, GradeHistory, PendingGrade
from grades.services import add_roster_entry, upsert_grade, upsert_pending_grade


class AccountsAuthAndSecurityTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="dimas.wicaksono",
            email="dimas.wicaksono@ui.ac.id",
            password="Password123!",
            first_name="Dimas",
            last_name="Wicaksono",
            npm="2606100001",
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
            {"identifier": "2606100001", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp_npm, reverse("dashboard:student"))
        self.client.post(reverse("accounts:logout"))

        # Login by email
        resp_email = self.client.post(
            reverse("accounts:login"),
            {"identifier": "dimas.wicaksono@ui.ac.id", "password": "Password123!"},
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
        # Dedicated GET page renders catalog and sets exact NAV_SECTION
        self.client.force_login(self.student)
        page_resp = self.client.get(reverse("accounts:join_class"))
        self.assertEqual(page_resp.status_code, 200)
        self.assertEqual(page_resp.context["NAV_SECTION"], "join_class")
        self.assertContains(page_resp, "DDP1 A")
        # Secret assistant invite code must NEVER be exposed to Mahasiswa
        self.assertNotContains(page_resp, "ASDOS-DDP1A-2026")

        # Student cannot use assistant invite code to escalate or join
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
                "identifier": "dimas.wicaksono",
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
                "first_name": "Dimas",
                "last_name": "Wicaksono",
                "email": "dimas.wicaksono@ui.ac.id",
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
        self.assertEqual(self.student.npm, "2606100001")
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

    def test_angkatan_inferred_automatically_from_npm(self):
        self.assertEqual(self.student.angkatan, 2026)
        self.assertEqual(self.assistant.angkatan, 2023)
        self.assertEqual(User.infer_angkatan_from_npm("2406556677"), 2024)
        self.assertIsNone(User.infer_angkatan_from_npm("invalid"))

    def test_register_auto_catches_rostered_classes_and_claims_pending_grades(self):
        basdat = CourseClass.objects.create(
            code="CSGE602070",
            name="Basis Data",
            class_name="Basdat A",
            semester="Gasal 2026/2027",
            join_code="BASDATA-2026",
            assistant_invite_code="ASDOS-BASDATA-2026",
        )
        asdos_basdat = User.objects.create_user(
            username="asdos_basdat_t",
            password="Password123!",
            npm="2206112233",
            role=User.Role.ASISTEN_DOSEN,
        )
        basdat.assistants.add(asdos_basdat)

        k1_ddp = Assessment.objects.create(
            course_class=self.course,
            title="Kuis 1 DDP1",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 9, 10),
            weight=Decimal("10.00"),
            created_by=self.assistant,
        )
        k1_bd = Assessment.objects.create(
            course_class=basdat,
            title="Kuis 1 Basdat",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 9, 15),
            weight=Decimal("15.00"),
            created_by=asdos_basdat,
        )

        # Pre-enroll NPM 2406556677 in both classes & pre-record grades before account exists
        add_roster_entry(course_class=self.course, raw_npm="2406556677", student_name="Salsabila")
        add_roster_entry(course_class=basdat, raw_npm="2406556677", student_name="Salsabila")
        upsert_pending_grade(assessment=k1_ddp, npm="2406556677", raw_score="90.00", actor=self.assistant)
        upsert_pending_grade(assessment=k1_bd, npm="2406556677", raw_score="87.50", actor=asdos_basdat)

        # Register WITHOUT providing any class_code
        resp = self.client.post(
            reverse("accounts:register"),
            {
                "account_type": User.Role.MAHASISWA,
                "full_name": "Salsabila Rahma",
                "npm": "2406556677",
                "username": "salsabila.rahma",
                "email": "salsabila@ui.ac.id",
                "program_studi": "Ilmu Komputer",
                "class_code": "",
                "password1": "StrongPass2026!",
                "password2": "StrongPass2026!",
            },
            follow=True,
        )
        self.assertRedirects(resp, reverse("dashboard:student"))
        salsa = User.objects.get(username="salsabila.rahma")
        self.assertEqual(salsa.angkatan, 2024)
        self.assertTrue(self.course.students.filter(pk=salsa.pk).exists())
        self.assertTrue(basdat.students.filter(pk=salsa.pk).exists())
        self.assertEqual(Grade.objects.filter(student=salsa).count(), 2)
        self.assertEqual(GradeHistory.objects.filter(grade__student=salsa).count(), 2)
        self.assertEqual(PendingGrade.objects.filter(npm="2406556677").count(), 0)
        self.assertEqual(ClassRoster.objects.filter(npm="2406556677", claimed_user=salsa).count(), 2)

    def test_dual_role_kating_mode_switch_and_anti_self_grading_join(self):
        basdat = CourseClass.objects.create(
            code="CSGE602070",
            name="Basis Data",
            class_name="Basdat A",
            semester="Gasal 2026/2027",
            join_code="BASDATA-2026",
            assistant_invite_code="ASDOS-BASDATA-2026",
        )
        self.client.force_login(self.assistant)

        # Cannot join own assisted class (DDP1A-2026) as a student
        self.client.post(reverse("accounts:join_class"), {"code": "DDP1A-2026"})
        self.assertFalse(self.course.students.filter(pk=self.assistant.pk).exists())
        self.assertFalse(self.assistant.is_dual_role)

        # CAN join another course (BASDATA-2026) as a student -> becomes dual-role kating
        resp_join = self.client.post(reverse("accounts:join_class"), {"code": "BASDATA-2026"}, follow=True)
        self.assertRedirects(resp_join, reverse("dashboard:student"))
        self.assertTrue(basdat.students.filter(pk=self.assistant.pk).exists())
        self.assertTrue(self.assistant.is_dual_role)

        # Mode switching between assistant and student persists in session
        resp_asst = self.client.get(reverse("accounts:switch_mode", args=["assistant"]))
        self.assertRedirects(resp_asst, reverse("dashboard:assistant"))
        self.assertEqual(self.client.session.get("active_mode"), "assistant")

        resp_std = self.client.get(reverse("accounts:switch_mode", args=["student"]))
        self.assertRedirects(resp_std, reverse("dashboard:student"))
        self.assertEqual(self.client.session.get("active_mode"), "student")
        self.assertRedirects(self.client.get(reverse("dashboard:home")), reverse("dashboard:student"))

    def test_change_password_from_profile_keeps_session_active(self):
        self.client.force_login(self.student)

        # Wrong current password must be rejected
        bad_resp = self.client.post(
            reverse("accounts:profile"),
            {
                "action": "change_password",
                "old_password": "WrongPassword!",
                "new_password1": "BrandNewPass2026!",
                "new_password2": "BrandNewPass2026!",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password("Password123!"))

        # Valid change updates password AND keeps user authenticated
        ok_resp = self.client.post(
            reverse("accounts:profile"),
            {
                "action": "change_password",
                "old_password": "Password123!",
                "new_password1": "BrandNewPass2026!",
                "new_password2": "BrandNewPass2026!",
            },
            follow=True,
        )
        self.assertRedirects(ok_resp, reverse("accounts:profile"))
        self.assertTrue(ok_resp.wsgi_request.user.is_authenticated)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password("BrandNewPass2026!"))

    def test_leave_class_requires_post_preserves_grades_and_does_not_auto_reenroll(self):
        # Enroll via SATU UI / SLCM roster + record a grade
        add_roster_entry(course_class=self.course, raw_npm=self.student.npm, student_name="Dimas")
        quiz = Assessment.objects.create(
            course_class=self.course,
            title="Kuis 1",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 9, 10),
            weight=Decimal("10.00"),
            created_by=self.assistant,
        )
        upsert_grade(assessment=quiz, student=self.student, raw_score="90.00", actor=self.assistant)

        self.client.force_login(self.student)
        leave_url = reverse("accounts:leave_class", args=[self.course.id])

        # GET must be rejected with 405
        self.assertEqual(self.client.get(leave_url).status_code, 405)

        # POST removes enrollment while preserving Grade record
        resp = self.client.post(leave_url, {"next": "join_class"})
        self.assertRedirects(resp, reverse("accounts:join_class"))
        self.assertFalse(self.course.students.filter(pk=self.student.pk).exists())
        self.assertTrue(Grade.objects.filter(student=self.student, assessment=quiz).exists())

        # Logging out and back in must NOT force-re-enroll a claimed roster entry
        self.client.post(reverse("accounts:logout"))
        self.client.post(
            reverse("accounts:login"),
            {"identifier": "dimas.wicaksono", "password": "Password123!"},
        )
        self.assertFalse(self.course.students.filter(pk=self.student.pk).exists())

        # Rejoining via join_code restores access to class and preserved grade
        self.client.post(reverse("accounts:join_class"), {"code": "DDP1A-2026"})
        self.assertTrue(self.course.students.filter(pk=self.student.pk).exists())

    def test_forgot_password_reset_flow_end_to_end(self):
        resp_get = self.client.get(reverse("accounts:password_reset"))
        self.assertEqual(resp_get.status_code, 200)

        # Submit registered email
        resp_post = self.client.post(
            reverse("accounts:password_reset"),
            {"email": self.student.email},
        )
        self.assertRedirects(resp_post, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)

        # Extract cryptographic reset link from email body
        match = re.search(r"(/accounts/password-reset/[^\s]+/)", mail.outbox[0].body)
        self.assertIsNotNone(match)
        reset_path = match.group(1)

        # Open reset link (Django redirects to set-password token view)
        confirm_get = self.client.get(reset_path, follow=True)
        self.assertEqual(confirm_get.status_code, 200)
        self.assertTrue(confirm_get.context["validlink"])

        # Set new password
        confirm_post = self.client.post(
            confirm_get.redirect_chain[-1][0],
            {
                "new_password1": "ResetSuccess2026!",
                "new_password2": "ResetSuccess2026!",
            },
        )
        self.assertRedirects(confirm_post, reverse("accounts:password_reset_complete"))

        self.student.refresh_from_db()
        self.assertFalse(self.student.check_password("Password123!"))
        self.assertTrue(self.student.check_password("ResetSuccess2026!"))

        # Reusing the same reset link must fail (single-use token)
        reused = self.client.get(reset_path, follow=True)
        self.assertFalse(reused.context["validlink"])
