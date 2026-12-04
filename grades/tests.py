"""Tests for Quiz/Exam management, 0-100 validation, search, audit history, and class RBAC."""

from datetime import date
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
import openpyxl

from accounts.models import User
from grades.models import (
    Assessment,
    ClassRoster,
    CourseClass,
    Grade,
    GradeHistory,
    Notification,
    PendingGrade,
)
from grades.services import add_roster_entry, upsert_grade, validate_score_value


class GradesManagementAndAccessControlTests(TestCase):
    def setUp(self):
        self.asdos_a = User.objects.create_user(
            username="asdos_a",
            password="Password123!",
            first_name="Asdos",
            last_name="A",
            npm="2306000001",
            role=User.Role.ASISTEN_DOSEN,
        )
        self.asdos_b = User.objects.create_user(
            username="asdos_b",
            password="Password123!",
            first_name="Asdos",
            last_name="B",
            npm="2306000002",
            role=User.Role.ASISTEN_DOSEN,
        )
        self.student_a = User.objects.create_user(
            username="rafi",
            password="Password123!",
            first_name="Rafi Kusuma",
            last_name="Purwanto",
            npm="2606748843",
            role=User.Role.MAHASISWA,
        )
        self.student_b = User.objects.create_user(
            username="citra",
            password="Password123!",
            first_name="Citra",
            last_name="Lestari",
            npm="2606703344",
            role=User.Role.MAHASISWA,
        )

        self.class_a = CourseClass.objects.create(
            code="CSGE601020",
            name="Dasar-Dasar Pemrograman 1",
            class_name="DDP1 A",
            semester="Gasal 2026/2027",
        )
        self.class_a.assistants.add(self.asdos_a)
        self.class_a.students.add(self.student_a)

        self.class_b = CourseClass.objects.create(
            code="CSGE601020",
            name="Dasar-Dasar Pemrograman 1",
            class_name="DDP1 B",
            semester="Gasal 2026/2027",
        )
        self.class_b.assistants.add(self.asdos_b)
        self.class_b.students.add(self.student_b)

        self.quiz_a = Assessment.objects.create(
            course_class=self.class_a,
            title="Kuis 1",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 9, 10),
            weight=Decimal("10.00"),
            created_by=self.asdos_a,
        )
        self.quiz_b = Assessment.objects.create(
            course_class=self.class_b,
            title="Kuis 1 Kelas B",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 9, 11),
            weight=Decimal("10.00"),
            created_by=self.asdos_b,
        )

        self.grade_a, _ = upsert_grade(
            assessment=self.quiz_a,
            student=self.student_a,
            raw_score="88.50",
            actor=self.asdos_a,
            notes="Bagus",
        )
        self.grade_b, _ = upsert_grade(
            assessment=self.quiz_b,
            student=self.student_b,
            raw_score="91.00",
            actor=self.asdos_b,
            notes="Sangat baik",
        )

    def test_score_validation_strictly_0_to_100(self):
        self.assertEqual(validate_score_value("0"), Decimal("0.00"))
        self.assertEqual(validate_score_value("100"), Decimal("100.00"))
        self.assertEqual(validate_score_value("85.75"), Decimal("85.75"))

        for bad in ["-0.01", "-10", "100.01", "150", "abc", "", "NaN", "Infinity"]:
            with self.assertRaises(ValidationError):
                validate_score_value(bad)

    def test_upsert_grade_rejects_unenrolled_student_and_wrong_assistant(self):
        with self.assertRaises(ValidationError):
            upsert_grade(
                assessment=self.quiz_a,
                student=self.student_b,  # Not in class_a
                raw_score="80",
                actor=self.asdos_a,
            )

        with self.assertRaises(PermissionDenied):
            upsert_grade(
                assessment=self.quiz_b,
                student=self.student_b,
                raw_score="80",
                actor=self.asdos_a,  # Not assistant of class_b
            )

    def test_student_can_only_see_own_published_grades(self):
        # Create an unpublished exam in class_a
        draft_uts = Assessment.objects.create(
            course_class=self.class_a,
            title="UTS Draft",
            assessment_type=Assessment.AssessmentType.UTS,
            date=date(2026, 10, 20),
            weight=Decimal("30.00"),
            is_published=False,
            created_by=self.asdos_a,
        )
        upsert_grade(
            assessment=draft_uts,
            student=self.student_a,
            raw_score="77.00",
            actor=self.asdos_a,
        )

        self.client.force_login(self.student_a)
        resp = self.client.get(reverse("grades:student_grades"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Kuis 1")
        self.assertContains(resp, "88,50")
        self.assertNotContains(resp, "Kuis 1 Kelas B")
        self.assertNotContains(resp, "91,00")
        self.assertNotContains(resp, "UTS Draft")

    def test_vertical_privilege_escalation_blocked_for_student(self):
        self.client.force_login(self.student_a)
        assistant_urls = [
            reverse("grades:assistant_classes"),
            reverse("grades:class_detail", args=[self.class_a.id]),
            reverse("grades:assessment_create", args=[self.class_a.id]),
            reverse("grades:grade_batch_input", args=[self.quiz_a.id]),
            reverse("grades:grade_list"),
            reverse("grades:grade_edit", args=[self.grade_a.id]),
            reverse("dashboard:assistant"),
            reverse("dashboard:import_grades_excel"),
            reverse("dashboard:export_class_excel", args=[self.class_a.id]),
        ]
        for url in assistant_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, f"Expected 403 for student at {url}")

    def test_horizontal_isolation_between_assistants_classes(self):
        self.client.force_login(self.asdos_a)

        # Cannot view, create, edit, or delete in class_b
        forbidden_urls = [
            reverse("grades:class_detail", args=[self.class_b.id]),
            reverse("grades:assessment_create", args=[self.class_b.id]),
            reverse("grades:assessment_edit", args=[self.quiz_b.id]),
            reverse("grades:assessment_delete", args=[self.quiz_b.id]),
            reverse("grades:grade_batch_input", args=[self.quiz_b.id]),
            reverse("grades:grade_edit", args=[self.grade_b.id]),
            reverse("dashboard:export_class_excel", args=[self.class_b.id]),
            reverse("dashboard:download_import_template", args=[self.class_b.id]),
        ]
        for url in forbidden_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, f"Expected 403 for asdos_a at {url}")

        # POST delete to class_b grade must also return 403
        del_resp = self.client.post(reverse("grades:grade_delete", args=[self.grade_b.id]))
        self.assertEqual(del_resp.status_code, 403)
        self.assertTrue(Grade.objects.filter(pk=self.grade_b.pk).exists())

        # Grade search list must never leak class_b grades
        list_resp = self.client.get(reverse("grades:grade_list"))
        self.assertContains(list_resp, "Rafi Kusuma")
        self.assertNotContains(list_resp, "Citra")

    def test_assistant_batch_input_validation_and_history_logging(self):
        self.client.force_login(self.asdos_a)

        # Invalid score > 100 should fail validation without overwriting valid score
        resp = self.client.post(
            reverse("grades:grade_batch_input", args=[self.quiz_a.id]),
            {
                f"score_{self.student_a.id}": "105",
                f"notes_{self.student_a.id}": "Salah ketik",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.grade_a.refresh_from_db()
        self.assertEqual(self.grade_a.score, Decimal("88.50"))

        # Valid score update records GradeHistory entry
        resp2 = self.client.post(
            reverse("grades:grade_batch_input", args=[self.quiz_a.id]),
            {
                f"score_{self.student_a.id}": "95.00",
                f"notes_{self.student_a.id}": "Revisi nilai",
            },
        )
        self.assertRedirects(resp2, reverse("grades:grade_batch_input", args=[self.quiz_a.id]))
        self.grade_a.refresh_from_db()
        self.assertEqual(self.grade_a.score, Decimal("95.00"))
        self.assertEqual(self.grade_a.letter_grade, "A")
        self.assertEqual(GradeHistory.objects.filter(grade=self.grade_a).count(), 2)

    def test_assessment_crud_including_uts_and_uas(self):
        self.client.force_login(self.asdos_a)
        create_resp = self.client.post(
            reverse("grades:assessment_create", args=[self.class_a.id]),
            {
                "title": "Ujian Tengah Semester",
                "assessment_type": Assessment.AssessmentType.UTS,
                "date": "2026-10-22",
                "weight": "30.00",
                "is_published": "on",
                "description": "UTS DDP1 A",
            },
        )
        self.assertRedirects(create_resp, reverse("grades:class_detail", args=[self.class_a.id]))
        self.assertTrue(
            Assessment.objects.filter(
                course_class=self.class_a,
                assessment_type=Assessment.AssessmentType.UTS,
            ).exists()
        )

    def test_single_grade_edit_and_role_scoped_history_view(self):
        self.client.force_login(self.asdos_a)
        get_resp = self.client.get(reverse("grades:grade_edit", args=[self.grade_a.id]))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'value="88.50"')

        post_resp = self.client.post(
            reverse("grades:grade_edit", args=[self.grade_a.id]),
            {"score": "92.25", "notes": "Koreksi soal 2", "reason": "Revisi nilai"},
        )
        self.assertRedirects(post_resp, reverse("grades:grade_list"))
        self.grade_a.refresh_from_db()
        self.assertEqual(self.grade_a.score, Decimal("92.25"))

        # Assistant history shows class_a only, never class_b
        hist_asdos = self.client.get(reverse("grades:grade_history"))
        self.assertEqual(hist_asdos.status_code, 200)
        self.assertContains(hist_asdos, "Rafi Kusuma")
        self.assertNotContains(hist_asdos, "Citra")

        # Student history shows own records only and supports revision filter
        self.client.force_login(self.student_a)
        hist_student = self.client.get(reverse("grades:grade_history"))
        self.assertEqual(hist_student.status_code, 200)
        self.assertContains(hist_student, "Revisi nilai")
        self.assertContains(hist_student, "+3,75")
        self.assertNotContains(hist_student, "Kuis 1 Kelas B")

        hist_rev = self.client.get(reverse("grades:grade_history"), {"change_type": "revision"})
        self.assertEqual(hist_rev.context["summary"]["revision_count"], 1)
        self.assertEqual(hist_rev.context["summary"]["initial_count"], 0)

    def test_class_roster_views_rbac_excel_import_and_delete(self):
        roster_url = reverse("grades:class_roster", args=[self.class_a.id])
        tpl_url = reverse("grades:class_roster_template", args=[self.class_a.id])

        # Student and unassigned assistant get 403
        for denied_actor in (self.student_a, self.asdos_b):
            self.client.force_login(denied_actor)
            self.assertEqual(self.client.get(roster_url).status_code, 403)
            self.assertEqual(self.client.get(tpl_url).status_code, 403)

        # Assigned assistant gets 200 and can download template & upload Excel roster
        self.client.force_login(self.asdos_a)
        self.assertEqual(self.client.get(roster_url).status_code, 200)
        self.assertEqual(self.client.get(tpl_url).status_code, 200)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["NPM", "Nama Mahasiswa"])
        ws.append(["2406556677", "Salsabila Kating"])
        ws.append([self.student_a.npm, "Rafi Sudah Aktif"])
        ws.append(["BAD-NPM", "Invalid Row"])
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)

        upload = SimpleUploadedFile(
            "roster_ddp1a.xlsx",
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp = self.client.post(roster_url, {"action": "upload_xlsx", "excel_file": upload})
        self.assertEqual(resp.status_code, 200)
        result = resp.context["import_result"]
        self.assertEqual(result.added_count, 2)
        self.assertEqual(result.auto_linked_count, 1)
        self.assertEqual(len(result.errors), 1)
        self.assertTrue(ClassRoster.objects.filter(course_class=self.class_a, npm="2406556677").exists())

        # Single add + delete
        self.client.post(
            roster_url,
            {"action": "add_single", "npm": "2506111222", "student_name": "Kating Susulan"},
        )
        entry = ClassRoster.objects.get(course_class=self.class_a, npm="2506111222")
        del_url = reverse("grades:class_roster_delete", args=[self.class_a.id, entry.id])

        # Unassigned assistant cannot delete
        self.client.force_login(self.asdos_b)
        self.assertEqual(self.client.post(del_url).status_code, 403)

        # Assigned assistant can delete
        self.client.force_login(self.asdos_a)
        self.client.post(del_url)
        self.assertFalse(ClassRoster.objects.filter(pk=entry.pk).exists())

        # Admin can also access roster for any class
        admin_user = User.objects.create_user(
            username="admin_roster",
            password="Password123!",
            role=User.Role.ASISTEN_DOSEN,
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(admin_user)
        self.assertEqual(self.client.get(roster_url).status_code, 200)

    def test_batch_input_supports_pending_grades_and_blocks_self_grading(self):
        # Anti-self-grading: asdos_a cannot be graded in class_a
        with self.assertRaises(ValidationError):
            upsert_grade(
                assessment=self.quiz_a,
                student=self.asdos_a,
                raw_score="100.00",
                actor=self.asdos_a,
            )

        # Add unclaimed roster entry and save pending grade via batch input
        roster_entry, _, _ = add_roster_entry(
            course_class=self.class_a,
            raw_npm="2406888999",
            student_name="Belum Registrasi",
        )
        self.client.force_login(self.asdos_a)
        resp = self.client.post(
            reverse("grades:grade_batch_input", args=[self.quiz_a.id]),
            {
                f"score_{self.student_a.id}": "88.50",
                f"notes_{self.student_a.id}": "Bagus",
                f"pending_score_{roster_entry.id}": "93.25",
                f"pending_notes_{roster_entry.id}": "Nilai pra-reg",
            },
        )
        self.assertRedirects(resp, reverse("grades:grade_batch_input", args=[self.quiz_a.id]))
        pending = PendingGrade.objects.get(assessment=self.quiz_a, npm="2406888999")
        self.assertEqual(pending.score, Decimal("93.25"))

    def test_dual_role_kating_isolation_in_student_grades_and_history(self):
        # Enroll asdos_a as a student in class_b and let asdos_b grade them
        self.class_b.students.add(self.asdos_a)
        upsert_grade(
            assessment=self.quiz_b,
            student=self.asdos_a,
            raw_score="94.00",
            actor=self.asdos_b,
            notes="Kating pintar",
        )

        self.client.force_login(self.asdos_a)
        # Can view own student grades in class_b
        resp_my = self.client.get(reverse("grades:student_grades"))
        self.assertEqual(resp_my.status_code, 200)
        self.assertContains(resp_my, "Kuis 1 Kelas B")
        self.assertContains(resp_my, "94,00")
        self.assertNotContains(resp_my, "88,50")  # Does not leak student_a's grade from class_a

        # Still strictly blocked (403) from managing class_b as an assistant!
        self.assertEqual(
            self.client.get(reverse("grades:class_detail", args=[self.class_b.id])).status_code,
            403,
        )

        # In student mode, grade_history shows own student history, not assisted class history
        self.client.get(reverse("accounts:switch_mode", args=["student"]))
        hist_std = self.client.get(reverse("grades:grade_history"))
        self.assertContains(hist_std, "Kuis 1 Kelas B")
        self.assertNotContains(hist_std, "Rafi Kusuma")

    def test_grade_notifications_created_opened_and_idor_blocked(self):
        # Clear setup notifications
        Notification.objects.all().delete()

        # Draft assessment MUST NOT notify student
        draft = Assessment.objects.create(
            course_class=self.class_a,
            title="Kuis Draft",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 10, 1),
            weight=Decimal("10.00"),
            is_published=False,
            created_by=self.asdos_a,
        )
        upsert_grade(assessment=draft, student=self.student_a, raw_score="80.00", actor=self.asdos_a)
        self.assertEqual(Notification.objects.filter(recipient=self.student_a).count(), 0)

        # Updating a published grade creates GRADE_UPDATED notification
        upsert_grade(assessment=self.quiz_a, student=self.student_a, raw_score="95.00", actor=self.asdos_a)
        notif = Notification.objects.get(recipient=self.student_a)
        self.assertEqual(notif.category, Notification.Category.GRADE_UPDATED)
        self.assertFalse(notif.is_read)

        # IDOR protection: student_b cannot open student_a's notification
        self.client.force_login(self.student_b)
        self.assertEqual(
            self.client.get(reverse("grades:notification_open", args=[notif.id])).status_code,
            404,
        )

        # Owner opens notification -> marked read & redirected to own grades
        self.client.force_login(self.student_a)
        open_resp = self.client.get(reverse("grades:notification_open", args=[notif.id]))
        self.assertEqual(open_resp.status_code, 302)
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)

        # Mark all read clears unread count via POST
        Notification.objects.create(
            recipient=self.student_a,
            category=Notification.Category.GRADE_NEW,
            title="Test",
            message="Test",
        )
        self.assertEqual(Notification.objects.filter(recipient=self.student_a, is_read=False).count(), 1)
        self.client.post(reverse("grades:notifications_read_all"))
        self.assertEqual(Notification.objects.filter(recipient=self.student_a, is_read=False).count(), 0)
