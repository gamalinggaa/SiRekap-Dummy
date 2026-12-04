"""Tests for Dashboards, Chart.js stats, Target Grade Planner, and Excel Import/Export."""

from datetime import date
from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
import openpyxl

from accounts.models import User
from dashboard.services import calculate_target_grade_plan
from grades.models import Assessment, CourseClass, Grade, GradeHistory, PendingGrade
from grades.services import add_roster_entry, upsert_grade


class DashboardPlannerAndExcelTests(TestCase):
    def setUp(self):
        self.asdos = User.objects.create_user(
            username="asdos_ddp1a",
            password="Password123!",
            first_name="Fajar",
            last_name="Pratama",
            npm="2306123456",
            role=User.Role.ASISTEN_DOSEN,
        )
        self.student = User.objects.create_user(
            username="rheisyaand",
            password="Password123!",
            first_name="Rheisya Andhini",
            last_name="Saswanto",
            npm="2606806875",
            role=User.Role.MAHASISWA,
        )
        self.other_student = User.objects.create_user(
            username="other_mhs",
            password="Password123!",
            first_name="Mahasiswa",
            last_name="Lain",
            npm="2606111111",
            role=User.Role.MAHASISWA,
        )

        self.course = CourseClass.objects.create(
            code="CSGE601020",
            name="Dasar-Dasar Pemrograman 1",
            class_name="DDP1 A",
            semester="Gasal 2026/2027",
        )
        self.course.assistants.add(self.asdos)
        self.course.students.add(self.student)

        self.k1 = Assessment.objects.create(
            course_class=self.course,
            title="Kuis 1",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 9, 10),
            weight=Decimal("20.00"),
            created_by=self.asdos,
        )
        self.k2 = Assessment.objects.create(
            course_class=self.course,
            title="Kuis 2",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 9, 24),
            weight=Decimal("20.00"),
            created_by=self.asdos,
        )
        self.uts = Assessment.objects.create(
            course_class=self.course,
            title="UTS",
            assessment_type=Assessment.AssessmentType.UTS,
            date=date(2026, 10, 20),
            weight=Decimal("30.00"),
            created_by=self.asdos,
        )

        upsert_grade(
            assessment=self.k1,
            student=self.student,
            raw_score="80.00",
            actor=self.asdos,
            notes="=SUM(1,2) formula test",
        )
        upsert_grade(
            assessment=self.k2,
            student=self.student,
            raw_score="90.00",
            actor=self.asdos,
            notes="Sangat baik",
        )

    def test_student_dashboard_stats_and_charts_render(self):
        self.client.force_login(self.student)
        resp = self.client.get(reverse("dashboard:student"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["stats"]["avg_score"], 85.0)
        self.assertEqual(resp.context["stats"]["median_score"], 85.0)
        self.assertContains(resp, "student-chart-data")
        self.assertContains(resp, "studentTrendChart")

    def test_assistant_dashboard_stats_and_charts_render(self):
        self.client.force_login(self.asdos)
        resp = self.client.get(reverse("dashboard:assistant"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["stats"]["total_classes"], 1)
        self.assertEqual(resp.context["stats"]["avg_score"], 85.0)
        self.assertEqual(resp.context["NAV_SECTION"], "overview")
        # Ensure only Ringkasan is highlighted (not Kelas & Kuis via substring bug)
        html = resp.content.decode("utf-8")
        self.assertEqual(html.count('class="csui-nav-link active"'), 1)
        self.assertContains(resp, "assistant-chart-data")
        self.assertContains(resp, "assistantDistributionChart")

    def test_target_grade_planner_average_and_weighted_modes(self):
        # Current scores: 80 and 90 (sum=170, count=2). Target 88 across 2 upcoming -> (88*4 - 170)/2 = 91.0
        plan_avg = calculate_target_grade_plan(
            student=self.student,
            course_class=self.course,
            target_score=Decimal("88.00"),
            upcoming_count=2,
            calculation_mode="average",
        )
        self.assertEqual(plan_avg["required_score"], 91.0)
        self.assertEqual(plan_avg["status"], "challenging")

        # Weighted: earned = 80*0.2 + 90*0.2 = 34.0, remaining weight = 60%. Target 85 -> (85-34)/0.6 = 85.0
        plan_w = calculate_target_grade_plan(
            student=self.student,
            course_class=self.course,
            target_score=Decimal("85.00"),
            upcoming_count=2,
            calculation_mode="weighted",
        )
        self.assertEqual(plan_w["required_score"], 85.0)
        self.assertEqual(plan_w["status"], "moderate")

        # View loads cleanly for student
        self.client.force_login(self.student)
        resp = self.client.get(
            reverse("dashboard:target_planner"),
            {
                "course_class": self.course.id,
                "target_score": "85",
                "upcoming_count": "2",
                "calculation_mode": "average",
                "component_scope": "ALL",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "85.00")

    def test_student_personal_excel_export_sanitizes_formulas(self):
        self.client.force_login(self.student)
        resp = self.client.get(reverse("dashboard:export_student_excel"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("spreadsheetml.sheet", resp["Content-Type"])

        wb = openpyxl.load_workbook(BytesIO(resp.content))
        ws = wb["Rekap Nilai Pribadi"]
        # Row 9 is first grade (Kuis 1), column 11 is Catatan
        note_cell = ws.cell(row=9, column=11).value
        self.assertTrue(str(note_cell).startswith("'="))
        self.assertEqual(ws.cell(row=9, column=9).value, 80.0)
        self.assertEqual(ws.cell(row=10, column=9).value, 90.0)

    def test_assistant_excel_template_export_and_import_validation(self):
        self.client.force_login(self.asdos)

        # Download template
        tpl_resp = self.client.get(reverse("dashboard:download_import_template", args=[self.course.id]))
        self.assertEqual(tpl_resp.status_code, 200)

        # Build test workbook with 1 valid row, 1 out-of-range row, and 1 unenrolled NPM
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["NPM", "Nama Mahasiswa", "Nilai", "Catatan"])
        ws.append([self.student.npm, self.student.display_name, 94.5, "Impor UTS"])
        ws.append([self.other_student.npm, "Mahasiswa Lain", 85, "Tidak terdaftar"])
        ws.append([self.student.npm, self.student.display_name, 120, "Melebihi 100"])
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)

        upload = SimpleUploadedFile(
            "nilai_uts.xlsx",
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp = self.client.post(
            reverse("dashboard:import_grades_excel"),
            {"assessment": self.uts.id, "excel_file": upload},
        )
        self.assertEqual(resp.status_code, 200)
        result = resp.context["import_result"]
        self.assertEqual(result.created_count, 1)
        self.assertEqual(len(result.errors), 2)

        grade = Grade.objects.get(assessment=self.uts, student=self.student)
        self.assertEqual(grade.score, Decimal("94.50"))
        self.assertTrue(
            GradeHistory.objects.filter(grade=grade, source=GradeHistory.Source.EXCEL).exists()
        )

        # Export class recap Excel
        class_xlsx = self.client.get(reverse("dashboard:export_class_excel", args=[self.course.id]))
        self.assertEqual(class_xlsx.status_code, 200)
        wb_out = openpyxl.load_workbook(BytesIO(class_xlsx.content))
        ws_out = wb_out["Rekap Kelas"]
        self.assertEqual(ws_out.cell(row=5, column=2).value, self.student.npm)

    def test_excel_grade_import_creates_pending_grade_for_rostered_npm(self):
        add_roster_entry(course_class=self.course, raw_npm="2406556677", student_name="Kating Roster")
        self.client.force_login(self.asdos)

        # Template should include unclaimed rostered NPM
        tpl_resp = self.client.get(reverse("dashboard:download_import_template", args=[self.course.id]))
        wb_tpl = openpyxl.load_workbook(BytesIO(tpl_resp.content))
        ws_tpl = wb_tpl["Input Nilai"]
        npms_in_tpl = [ws_tpl.cell(row=r, column=1).value for r in range(2, ws_tpl.max_row + 1)]
        self.assertIn("2406556677", npms_in_tpl)

        # Import score for unclaimed rostered NPM + completely unknown NPM
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["NPM", "Nama Mahasiswa", "Nilai", "Catatan"])
        ws.append(["2406556677", "Kating Roster", 91.5, "Pra-registrasi UTS"])
        ws.append(["2606999999", "Tidak Ada", 80, "Harus ditolak"])
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)

        upload = SimpleUploadedFile(
            "nilai_roster.xlsx",
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp = self.client.post(
            reverse("dashboard:import_grades_excel"),
            {"assessment": self.uts.id, "excel_file": upload},
        )
        self.assertEqual(resp.status_code, 200)
        result = resp.context["import_result"]
        self.assertEqual(result.pending_count, 1)
        self.assertEqual(len(result.errors), 1)
        pending = PendingGrade.objects.get(assessment=self.uts, npm="2406556677")
        self.assertEqual(pending.score, Decimal("91.50"))

    def test_semester_filtering_on_student_and_assistant_dashboards(self):
        old_course = CourseClass.objects.create(
            code="CSGE601010",
            name="Matematika Diskret 1",
            class_name="Matdis1 A",
            semester="Genap 2025/2026",
        )
        old_course.assistants.add(self.asdos)
        old_course.students.add(self.student)
        old_quiz = Assessment.objects.create(
            course_class=old_course,
            title="Kuis Matdis",
            assessment_type=Assessment.AssessmentType.KUIS,
            date=date(2026, 3, 10),
            weight=Decimal("20.00"),
            created_by=self.asdos,
        )
        upsert_grade(assessment=old_quiz, student=self.student, raw_score="70.00", actor=self.asdos)

        # Student dashboard semester filter
        self.client.force_login(self.student)
        resp_all = self.client.get(reverse("dashboard:student"))
        self.assertEqual(resp_all.context["available_semesters"], ["Gasal 2026/2027", "Genap 2025/2026"])
        self.assertEqual(resp_all.context["stats"]["total_classes"], 2)

        resp_old = self.client.get(reverse("dashboard:student"), {"semester": "Genap 2025/2026"})
        self.assertEqual(resp_old.context["stats"]["total_classes"], 1)
        self.assertEqual(resp_old.context["stats"]["avg_score"], 70.0)

        # Assistant dashboard semester filter
        self.client.force_login(self.asdos)
        resp_asst_old = self.client.get(reverse("dashboard:assistant"), {"semester": "Genap 2025/2026"})
        self.assertEqual(resp_asst_old.context["stats"]["total_classes"], 1)
        self.assertEqual(resp_asst_old.context["stats"]["avg_score"], 70.0)

        # Student Excel export honors semester filter
        self.client.force_login(self.student)
        xlsx_resp = self.client.get(
            reverse("dashboard:export_student_excel"),
            {"semester": "Genap 2025/2026"},
        )
        self.assertEqual(xlsx_resp.status_code, 200)
        wb = openpyxl.load_workbook(BytesIO(xlsx_resp.content))
        ws = wb["Rekap Nilai Pribadi"]
        exported_titles = [ws.cell(row=r, column=5).value for r in range(9, ws.max_row + 1)]
        self.assertEqual(exported_titles, ["Kuis Matdis"])


class IntegratedAdminPanelTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_panel",
            password="Password123!",
            first_name="Admin",
            last_name="SiRekap",
            role=User.Role.ASISTEN_DOSEN,
            is_staff=True,
            is_superuser=True,
        )
        self.asdos = User.objects.create_user(
            username="asdos_test",
            password="Password123!",
            first_name="Asdos",
            last_name="Satu",
            npm="2306123456",
            role=User.Role.ASISTEN_DOSEN,
        )
        self.student = User.objects.create_user(
            username="mhs_test",
            password="Password123!",
            first_name="Mahasiswa",
            last_name="Satu",
            npm="2606123456",
            role=User.Role.MAHASISWA,
        )
        self.course = CourseClass.objects.create(
            code="CSGE601020",
            name="Dasar-Dasar Pemrograman 1",
            class_name="DDP1 A",
            semester="Gasal 2026/2027",
        )
        self.course.assistants.add(self.asdos)
        self.course.students.add(self.student)

    def test_admin_login_redirects_to_integrated_admin_panel(self):
        resp = self.client.post(
            reverse("accounts:login"),
            {"identifier": "admin_panel", "password": "Password123!"},
            follow=True,
        )
        self.assertRedirects(resp, reverse("dashboard:admin_overview"))

    def test_non_admin_blocked_from_admin_panel(self):
        admin_urls = [
            reverse("dashboard:admin_overview"),
            reverse("dashboard:admin_users"),
            reverse("dashboard:admin_user_create"),
            reverse("dashboard:admin_classes"),
            reverse("dashboard:admin_class_create"),
            reverse("dashboard:admin_grades"),
            reverse("dashboard:admin_export_class_excel", args=[self.course.id]),
        ]
        for actor in (self.student, self.asdos):
            self.client.force_login(actor)
            for url in admin_urls:
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 403, f"Expected 403 for {actor.username} at {url}")

    def test_admin_user_crud_and_self_protection(self):
        self.client.force_login(self.admin)

        # Create user
        create_resp = self.client.post(
            reverse("dashboard:admin_user_create"),
            {
                "username": "new_mhs",
                "first_name": "Dewi",
                "last_name": "Kartika",
                "email": "dewi.kartika@ui.ac.id",
                "npm": "2606998877",
                "role": User.Role.MAHASISWA,
                "is_active": "on",
                "fakultas": "Fakultas Ilmu Komputer",
                "program_studi": "Ilmu Komputer",
                "password": "StrongPassword123!",
            },
        )
        self.assertRedirects(create_resp, reverse("dashboard:admin_users"))
        created = User.objects.get(username="new_mhs")
        self.assertEqual(created.role, User.Role.MAHASISWA)

        # Promote role to Asisten Dosen
        edit_resp = self.client.post(
            reverse("dashboard:admin_user_edit", args=[created.id]),
            {
                "username": "new_mhs",
                "first_name": "Dewi",
                "last_name": "Kartika",
                "email": "dewi.kartika@ui.ac.id",
                "npm": "2606998877",
                "role": User.Role.ASISTEN_DOSEN,
                "is_active": "on",
                "fakultas": "Fakultas Ilmu Komputer",
                "program_studi": "Ilmu Komputer",
            },
        )
        self.assertRedirects(edit_resp, reverse("dashboard:admin_users"))
        created.refresh_from_db()
        self.assertEqual(created.role, User.Role.ASISTEN_DOSEN)

        # Self-delete blocked
        self.client.post(reverse("dashboard:admin_user_delete", args=[self.admin.id]))
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

        # Deleting another user succeeds
        self.client.post(reverse("dashboard:admin_user_delete", args=[created.id]))
        self.assertFalse(User.objects.filter(pk=created.pk).exists())

    def test_admin_class_crud_and_participant_assignment(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse("dashboard:admin_class_create"),
            {
                "code": "CSGE601030",
                "name": "Matematika Diskret 1",
                "class_name": "MD1 A",
                "semester": "Gasal 2026/2027",
                "lecturer": "Dr. Ahmad",
                "description": "Logika dan kombinatorika",
                "assistants": [self.asdos.id],
                "students": [self.student.id],
            },
        )
        self.assertRedirects(resp, reverse("dashboard:admin_classes"))
        cls = CourseClass.objects.get(code="CSGE601030", class_name="MD1 A")
        self.assertTrue(cls.assistants.filter(pk=self.asdos.pk).exists())
        self.assertTrue(cls.students.filter(pk=self.student.pk).exists())

        # Admin grades monitor & Excel export
        self.assertEqual(self.client.get(reverse("dashboard:admin_grades")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("dashboard:admin_export_class_excel", args=[cls.id])).status_code,
            200,
        )

