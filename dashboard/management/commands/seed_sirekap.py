"""Idempotent seed command populating realistic SiRekap demo data (OKTO_Kelompok5)."""

from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from grades.models import Assessment, ClassRoster, CourseClass, Grade, GradeHistory, Notification
from grades.services import add_roster_entry, upsert_grade, upsert_pending_grade


class Command(BaseCommand):
    help = "Mengisi database lokal dengan data demo SiRekap (OKTO_Kelompok5 — DDP1 A)."

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Superuser Admin
        admin_user, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "first_name": "Admin",
                "last_name": "SiRekap",
                "email": "admin@sirekap.ui.ac.id",
                "role": User.Role.ASISTEN_DOSEN,
                "is_staff": True,
                "is_superuser": True,
                "fakultas": "Fakultas Ilmu Komputer",
                "program_studi": "Ilmu Komputer",
            },
        )
        if created:
            admin_user.set_password("admin123")
            admin_user.save()

        # 2. Asisten Dosen
        asdos_a = self._upsert_user(
            username="asdos_ddp1a",
            first_name="Fajar",
            last_name="Pratama",
            npm="2306123456",
            email="fajar.pratama@ui.ac.id",
            role=User.Role.ASISTEN_DOSEN,
            angkatan=2023,
            bio="Asisten Dosen DDP1 A & Pengantar Sistem Digital A.",
        )
        asdos_b = self._upsert_user(
            username="asdos_ddp1b",
            first_name="Nadia",
            last_name="Putri",
            npm="2306654321",
            email="nadia.putri@ui.ac.id",
            role=User.Role.ASISTEN_DOSEN,
            angkatan=2023,
            bio="Asisten Dosen DDP1 B.",
        )
        asdos_basdat = self._upsert_user(
            username="asdos_basdat",
            first_name="Raka",
            last_name="Pratama",
            npm="2206112233",
            email="raka.pratama@ui.ac.id",
            role=User.Role.ASISTEN_DOSEN,
            angkatan=2022,
            bio="Asisten Dosen Basis Data A & Matematika Diskret 1.",
        )

        # 3. Mahasiswa (Anggota OKTO_Kelompok5 sesuai dokumen PDF + mahasiswa tambahan)
        gama = self._upsert_user(
            username="gamalinggaa",
            first_name="Gama Lingga",
            last_name="Mahardhika",
            npm="2606887784",
            email="gama.lingga@ui.ac.id",
            role=User.Role.MAHASISWA,
            angkatan=2026,
            bio="Anggota OKTO_Kelompok5 (Authentication & User Management).",
        )
        rafi = self._upsert_user(
            username="fikusuma",
            first_name="Rafi Kusuma",
            last_name="Purwanto",
            npm="2606748843",
            email="rafi.kusuma@ui.ac.id",
            role=User.Role.MAHASISWA,
            angkatan=2026,
            bio="Anggota OKTO_Kelompok5 (Quiz & Grade Management).",
        )
        rheisya = self._upsert_user(
            username="rheisyaand",
            first_name="Rheisya Andhini",
            last_name="Saswanto",
            npm="2606806875",
            email="rheisya.andhini@ui.ac.id",
            role=User.Role.MAHASISWA,
            angkatan=2026,
            bio="Anggota OKTO_Kelompok5 (Dashboard & Data Management).",
        )
        budi = self._upsert_user(
            username="budi.santoso",
            first_name="Budi",
            last_name="Santoso",
            npm="2606701122",
            email="budi.santoso@ui.ac.id",
            role=User.Role.MAHASISWA,
            angkatan=2026,
            bio="Mahasiswa DDP1 A.",
        )
        citra = self._upsert_user(
            username="citra.dewi",
            first_name="Citra Dewi",
            last_name="Lestari",
            npm="2606703344",
            email="citra.dewi@ui.ac.id",
            role=User.Role.MAHASISWA,
            angkatan=2026,
            bio="Mahasiswa DDP1 B.",
        )

        # 4. Course Classes (with readable join_code & assistant_invite_code)
        ddp1_a, _ = CourseClass.objects.get_or_create(
            code="CSGE601020",
            class_name="DDP1 A",
            semester="Gasal 2026/2027",
            defaults={
                "name": "Dasar-Dasar Pemrograman 1",
                "lecturer": "Dr. Rahmat Hidayat, M.Kom.",
                "join_code": "DDP1A-2026",
                "assistant_invite_code": "ASDOS-DDP1A-2026",
                "description": "Pengenalan pemrograman Python, struktur kontrol, fungsi, koleksi data, dan OOP dasar.",
            },
        )
        if ddp1_a.join_code != "DDP1A-2026" or ddp1_a.assistant_invite_code != "ASDOS-DDP1A-2026":
            ddp1_a.join_code = "DDP1A-2026"
            ddp1_a.assistant_invite_code = "ASDOS-DDP1A-2026"
            ddp1_a.save(update_fields=["join_code", "assistant_invite_code"])
        ddp1_a.assistants.set([asdos_a])
        ddp1_a.students.set([gama, rafi, rheisya, budi])

        ddp1_b, _ = CourseClass.objects.get_or_create(
            code="CSGE601020",
            class_name="DDP1 B",
            semester="Gasal 2026/2027",
            defaults={
                "name": "Dasar-Dasar Pemrograman 1",
                "lecturer": "Ir. Hendra Wijaya, M.Sc.",
                "join_code": "DDP1B-2026",
                "assistant_invite_code": "ASDOS-DDP1B-2026",
                "description": "Kelas paralel DDP1 B untuk demonstrasi pembatasan hak akses antar asisten dosen.",
            },
        )
        if ddp1_b.join_code != "DDP1B-2026" or ddp1_b.assistant_invite_code != "ASDOS-DDP1B-2026":
            ddp1_b.join_code = "DDP1B-2026"
            ddp1_b.assistant_invite_code = "ASDOS-DDP1B-2026"
            ddp1_b.save(update_fields=["join_code", "assistant_invite_code"])
        ddp1_b.assistants.set([asdos_b])
        ddp1_b.students.set([citra])

        psd_a, _ = CourseClass.objects.get_or_create(
            code="CSGE601012",
            class_name="PSD A",
            semester="Gasal 2026/2027",
            defaults={
                "name": "Pengantar Sistem Digital",
                "lecturer": "Dr. Siti Aminah, M.T.",
                "join_code": "PSDA-2026",
                "assistant_invite_code": "ASDOS-PSDA-2026",
                "description": "Sistem bilangan, aljabar Boolean, rangkaian kombinasional, dan rangkaian sekuensial.",
            },
        )
        if psd_a.join_code != "PSDA-2026" or psd_a.assistant_invite_code != "ASDOS-PSDA-2026":
            psd_a.join_code = "PSDA-2026"
            psd_a.assistant_invite_code = "ASDOS-PSDA-2026"
            psd_a.save(update_fields=["join_code", "assistant_invite_code"])
        psd_a.assistants.set([asdos_a])
        psd_a.students.set([gama, rafi, rheisya])

        # Upper-level course (demonstrates cross-angkatan + dual-role kating asdos_a as a student)
        basdat_a, _ = CourseClass.objects.get_or_create(
            code="CSGE602070",
            class_name="Basdat A",
            semester="Gasal 2026/2027",
            defaults={
                "name": "Basis Data",
                "lecturer": "Dr. Indra Budi, M.Kom.",
                "join_code": "BASDATA-2026",
                "assistant_invite_code": "ASDOS-BASDATA-2026",
                "description": "Pemodelan ERD, aljabar relasional, normalisasi, SQL lanjutan, dan transaksi basis data.",
            },
        )
        if basdat_a.join_code != "BASDATA-2026" or basdat_a.assistant_invite_code != "ASDOS-BASDATA-2026":
            basdat_a.join_code = "BASDATA-2026"
            basdat_a.assistant_invite_code = "ASDOS-BASDATA-2026"
            basdat_a.save(update_fields=["join_code", "assistant_invite_code"])
        basdat_a.assistants.set([asdos_basdat])
        basdat_a.students.add(asdos_a)

        # Previous-semester course (demonstrates multi-semester archive & filter for kating)
        matdis1_a, _ = CourseClass.objects.get_or_create(
            code="CSGE601010",
            class_name="Matdis1 A",
            semester="Genap 2025/2026",
            defaults={
                "name": "Matematika Diskret 1",
                "lecturer": "Prof. Dr. Aniati Murni",
                "join_code": "MATDIS1A-2025",
                "assistant_invite_code": "ASDOS-MATDIS1A-2025",
                "description": "Logika proposisional, induksi matematika, relasi, fungsi, dan kombinatorika.",
            },
        )
        if matdis1_a.join_code != "MATDIS1A-2025" or matdis1_a.assistant_invite_code != "ASDOS-MATDIS1A-2025":
            matdis1_a.join_code = "MATDIS1A-2025"
            matdis1_a.assistant_invite_code = "ASDOS-MATDIS1A-2025"
            matdis1_a.save(update_fields=["join_code", "assistant_invite_code"])
        matdis1_a.assistants.set([asdos_basdat])
        matdis1_a.students.add(asdos_a)

        # 5. Assessments & Grades for DDP1 A
        ddp1a_assessments = [
            ("Kuis 1: Variabel & Tipe Data", Assessment.AssessmentType.KUIS, date(2026, 9, 10), Decimal("10.00"), "Variabel, ekspresi, dan input/output Python."),
            ("Kuis 2: Percabangan & Perulangan", Assessment.AssessmentType.KUIS, date(2026, 9, 24), Decimal("10.00"), "If/elif/else, for loop, dan while loop."),
            ("Kuis 3: Fungsi & Rekursi", Assessment.AssessmentType.KUIS, date(2026, 10, 8), Decimal("10.00"), "Definisi fungsi, parameter, dan rekursi dasar."),
            ("Ujian Tengah Semester (UTS)", Assessment.AssessmentType.UTS, date(2026, 10, 22), Decimal("30.00"), "Evaluasi materi minggu 1–7."),
            ("Kuis 4: List, Dict & File I/O", Assessment.AssessmentType.KUIS, date(2026, 11, 12), Decimal("10.00"), "Struktur data bawaan Python dan baca/tulis file."),
            ("Ujian Akhir Semester (UAS)", Assessment.AssessmentType.UAS, date(2026, 12, 1), Decimal("30.00"), "Evaluasi menyeluruh termasuk OOP & GUI dasar."),
        ]

        ddp1a_scores = {
            "Kuis 1: Variabel & Tipe Data": [
                (gama, "88.00", "Sangat rapi dan tepat."),
                (rafi, "84.50", "Bagus, perhatikan edge case input."),
                (rheisya, "92.00", "Sempurna pada bagian ekspresi."),
                (budi, "72.00", "Perlu latihan konversi tipe data."),
            ],
            "Kuis 2: Percabangan & Perulangan": [
                (gama, "82.00", "Logika loop sudah baik."),
                (rafi, "90.00", "Implementasi bersih dan efisien."),
                (rheisya, "87.50", "Sangat baik."),
                (budi, "68.50", "Masih ada off-by-one pada perulangan."),
            ],
            "Kuis 3: Fungsi & Rekursi": [
                (gama, "91.00", "Base case rekursi sangat jelas."),
                (rafi, "86.00", "Modularisasi fungsi baik."),
                (rheisya, "94.00", "Nilai tertinggi di kelas!"),
                (budi, "76.00", "Peningkatan signifikan dari kuis 2."),
            ],
            "Ujian Tengah Semester (UTS)": [
                (gama, "85.00", "Konsisten di semua soal."),
                (rafi, "88.00", "Penyelesaian soal studi kasus sangat baik."),
                (rheisya, "90.50", "Sangat memuaskan."),
                (budi, "74.00", "Cukup baik, perkuat analisis tracing."),
            ],
            "Kuis 4: List, Dict & File I/O": [
                (gama, "93.00", "Penggunaan dictionary sangat efektif."),
                (rafi, "89.00", "Penanganan file sudah aman."),
                (rheisya, "91.00", "Sangat rapi."),
                (budi, "80.00", "Kemajuan bagus!"),
            ],
        }

        for title, a_type, a_date, weight, desc in ddp1a_assessments:
            assessment, _ = Assessment.objects.get_or_create(
                course_class=ddp1_a,
                title=title,
                defaults={
                    "assessment_type": a_type,
                    "date": a_date,
                    "weight": weight,
                    "description": desc,
                    "is_published": True,
                    "created_by": asdos_a,
                },
            )
            for student, score_str, note in ddp1a_scores.get(title, []):
                upsert_grade(
                    assessment=assessment,
                    student=student,
                    raw_score=score_str,
                    actor=asdos_a,
                    notes=note,
                    source=GradeHistory.Source.BATCH,
                    reason=f"Publikasi nilai {title}",
                    notify=False,
                )

        # 6. Assessments & Grades for PSD A
        psd_assessments = [
            ("Kuis 1: Konversi Bilangan", Assessment.AssessmentType.KUIS, date(2026, 9, 17), Decimal("15.00"), "Biner, oktal, heksadesimal, dan komplemen 2."),
            ("Kuis 2: Peta Karnaugh", Assessment.AssessmentType.KUIS, date(2026, 10, 15), Decimal("15.00"), "Penyederhanaan fungsi Boolean dengan K-Map."),
            ("UTS Sistem Digital", Assessment.AssessmentType.UTS, date(2026, 10, 29), Decimal("35.00"), "Rangkaian kombinasional & gerbang logika."),
        ]
        psd_scores = {
            "Kuis 1: Konversi Bilangan": [
                (gama, "86.00", "Tepat dalam konversi signed binary."),
                (rafi, "80.00", "Baik."),
                (rheisya, "89.00", "Sangat teliti."),
            ],
            "Kuis 2: Peta Karnaugh": [
                (gama, "84.00", "Grouping K-Map rapi."),
                (rafi, "88.00", "Sangat baik."),
                (rheisya, "85.00", "Konsisten."),
            ],
            "UTS Sistem Digital": [
                (gama, "87.00", "Desain rangkaian bersih."),
                (rafi, "83.50", "Bagus."),
                (rheisya, "91.00", "Sangat baik."),
            ],
        }
        for title, a_type, a_date, weight, desc in psd_assessments:
            assessment, _ = Assessment.objects.get_or_create(
                course_class=psd_a,
                title=title,
                defaults={
                    "assessment_type": a_type,
                    "date": a_date,
                    "weight": weight,
                    "description": desc,
                    "is_published": True,
                    "created_by": asdos_a,
                },
            )
            for student, score_str, note in psd_scores.get(title, []):
                upsert_grade(
                    assessment=assessment,
                    student=student,
                    raw_score=score_str,
                    actor=asdos_a,
                    notes=note,
                    source=GradeHistory.Source.BATCH,
                    reason=f"Publikasi nilai {title}",
                    notify=False,
                )

        # 7. Assessment & Grade for DDP1 B (managed exclusively by asdos_b)
        ddp1b_k1, _ = Assessment.objects.get_or_create(
            course_class=ddp1_b,
            title="Kuis 1: Dasar Python (Kelas B)",
            defaults={
                "assessment_type": Assessment.AssessmentType.KUIS,
                "date": date(2026, 9, 11),
                "weight": Decimal("15.00"),
                "description": "Kuis perdana kelas DDP1 B.",
                "is_published": True,
                "created_by": asdos_b,
            },
        )
        upsert_grade(
            assessment=ddp1b_k1,
            student=citra,
            raw_score="89.00",
            actor=asdos_b,
            notes="Sangat baik pada kelas B.",
            source=GradeHistory.Source.BATCH,
            reason="Publikasi nilai Kuis 1 DDP1 B",
            notify=False,
        )

        # 8. Assessments & Grades for Basdat A (Gasal 2026/2027) & Matdis1 A (Genap 2025/2026) — Dual-role kating asdos_a
        basdat_assessments = [
            ("Kuis 1: Model Relasional & ERD", Assessment.AssessmentType.KUIS, date(2026, 9, 15), Decimal("15.00"), "Pemodelan entitas, kardinalitas, dan konversi ke skema relasional."),
            ("Kuis 2: SQL & Normalisasi", Assessment.AssessmentType.KUIS, date(2026, 10, 6), Decimal("15.00"), "Query agregasi, subquery, dan normalisasi hingga BCNF."),
            ("UTS Basis Data", Assessment.AssessmentType.UTS, date(2026, 10, 27), Decimal("35.00"), "Evaluasi materi ERD, SQL, dan perancangan skema."),
        ]
        basdat_k1 = None
        basdat_k2 = None
        basdat_asdos_scores = {
            "Kuis 1: Model Relasional & ERD": ("91.00", "Pemodelan ERD bersih dan tanpa redundansi."),
            "Kuis 2: SQL & Normalisasi": ("88.50", "Normalisasi BCNF sudah tepat."),
            "UTS Basis Data": ("86.00", "Konsisten pada seluruh bagian studi kasus."),
        }
        for title, a_type, a_date, weight, desc in basdat_assessments:
            assessment, _ = Assessment.objects.get_or_create(
                course_class=basdat_a,
                title=title,
                defaults={
                    "assessment_type": a_type,
                    "date": a_date,
                    "weight": weight,
                    "description": desc,
                    "is_published": True,
                    "created_by": asdos_basdat,
                },
            )
            if title == "Kuis 1: Model Relasional & ERD":
                basdat_k1 = assessment
            elif title == "Kuis 2: SQL & Normalisasi":
                basdat_k2 = assessment
            score_str, note = basdat_asdos_scores[title]
            upsert_grade(
                assessment=assessment,
                student=asdos_a,
                raw_score=score_str,
                actor=asdos_basdat,
                notes=note,
                source=GradeHistory.Source.BATCH,
                reason=f"Publikasi nilai {title}",
                notify=False,
            )

        matdis_assessments = [
            ("Kuis 1: Logika & Bukti", Assessment.AssessmentType.KUIS, date(2026, 3, 10), Decimal("20.00"), "Logika predikat dan teknik pembuktian."),
            ("UTS Matematika Diskret 1", Assessment.AssessmentType.UTS, date(2026, 4, 14), Decimal("40.00"), "Induksi matematika, relasi, dan kombinatorika."),
        ]
        matdis_scores = {
            "Kuis 1: Logika & Bukti": ("84.00", "Pembuktian langsung sangat rapi."),
            "UTS Matematika Diskret 1": ("82.50", "Baik pada soal kombinatorika."),
        }
        for title, a_type, a_date, weight, desc in matdis_assessments:
            assessment, _ = Assessment.objects.get_or_create(
                course_class=matdis1_a,
                title=title,
                defaults={
                    "assessment_type": a_type,
                    "date": a_date,
                    "weight": weight,
                    "description": desc,
                    "is_published": True,
                    "created_by": asdos_basdat,
                },
            )
            score_str, note = matdis_scores[title]
            upsert_grade(
                assessment=assessment,
                student=asdos_a,
                raw_score=score_str,
                actor=asdos_basdat,
                notes=note,
                source=GradeHistory.Source.BATCH,
                reason=f"Publikasi nilai {title}",
                notify=False,
            )

        # 9. Seed SATU UI / SLCM ClassRoster entries (including an unclaimed kating demo NPM 2406556677 with PendingGrades)
        for cls in (ddp1_a, psd_a, basdat_a, matdis1_a):
            for st in cls.students.all():
                if st.npm:
                    add_roster_entry(course_class=cls, raw_npm=st.npm, student_name=st.display_name)

        demo_unclaimed_npm = "2406556677"
        if not User.objects.filter(npm=demo_unclaimed_npm).exists():
            add_roster_entry(
                course_class=basdat_a,
                raw_npm=demo_unclaimed_npm,
                student_name="Salsabila Rahma (Kating 2024)",
            )
            add_roster_entry(
                course_class=ddp1_a,
                raw_npm=demo_unclaimed_npm,
                student_name="Salsabila Rahma (Kating 2024)",
            )
            if basdat_k1 is not None:
                upsert_pending_grade(
                    assessment=basdat_k1,
                    npm=demo_unclaimed_npm,
                    raw_score="87.50",
                    actor=asdos_basdat,
                    notes="Desain ERD sangat rapi (nilai pra-registrasi).",
                )
            if basdat_k2 is not None:
                upsert_pending_grade(
                    assessment=basdat_k2,
                    npm=demo_unclaimed_npm,
                    raw_score="92.00",
                    actor=asdos_basdat,
                    notes="Query SQL efisien (nilai pra-registrasi).",
                )
            ddp1a_k1 = Assessment.objects.filter(
                course_class=ddp1_a, title="Kuis 1: Variabel & Tipe Data"
            ).first()
            if ddp1a_k1 is not None:
                upsert_pending_grade(
                    assessment=ddp1a_k1,
                    npm=demo_unclaimed_npm,
                    raw_score="90.00",
                    actor=asdos_a,
                    notes="Nilai pra-registrasi dari roster SATU UI / SLCM.",
                )

        # Clean up legacy seed history wording & ensure 1 realistic revision record exists for demo
        for hist in GradeHistory.objects.filter(reason__startswith="Seed data "):
            hist.reason = f"Publikasi nilai {hist.grade.assessment.title}"
            hist.source = GradeHistory.Source.BATCH
            hist.save(update_fields=["reason", "source"])

        gama_k2 = Grade.objects.filter(
            student=gama,
            assessment__course_class=ddp1_a,
            assessment__title="Kuis 2: Percabangan & Perulangan",
        ).first()
        if gama_k2 and gama_k2.history.count() == 1:
            GradeHistory.objects.create(
                grade=gama_k2,
                previous_score=Decimal("79.00"),
                new_score=Decimal("82.00"),
                changed_by=asdos_a,
                source=GradeHistory.Source.MANUAL,
                reason="Koreksi ulang soal tracing loop nomor 3",
            )

        # 10. Seed sample unread grade notifications (idempotent: only if user has none yet)
        if not Notification.objects.filter(recipient=gama).exists():
            Notification.objects.create(
                recipient=gama,
                category=Notification.Category.GRADE_NEW,
                title="Nilai baru: Kuis 4: List, Dict & File I/O",
                message="DDP1 A · Nilai 93.00 (A)",
                target_url=f"/grades/my-grades/?course_class={ddp1_a.id}",
            )
            Notification.objects.create(
                recipient=gama,
                category=Notification.Category.GRADE_NEW,
                title="Nilai baru: UTS Sistem Digital",
                message="PSD A · Nilai 87.00 (A)",
                target_url=f"/grades/my-grades/?course_class={psd_a.id}",
            )
        if not Notification.objects.filter(recipient=asdos_a).exists():
            Notification.objects.create(
                recipient=asdos_a,
                category=Notification.Category.GRADE_NEW,
                title="Nilai baru: UTS Basis Data",
                message="Basdat A · Nilai 86.00 (A)",
                target_url=f"/grades/my-grades/?course_class={basdat_a.id}",
            )

        self.stdout.write(self.style.SUCCESS("Seed data SiRekap berhasil dibuat!"))
        self.stdout.write("Akun demo (password: sirekap123):")
        self.stdout.write("  - Mahasiswa : gamalinggaa, fikusuma, rheisyaand, budi.santoso, citra.dewi")
        self.stdout.write("  - Asisten   : asdos_ddp1a (Dual-Mode Kating: Asdos DDP1 A/PSD A + Mhs Basdat A/Matdis1 A)")
        self.stdout.write("                asdos_ddp1b (DDP1 B), asdos_basdat (Basdat A, Matdis1 A)")
        self.stdout.write("  - Admin     : admin (password: admin123)")
        self.stdout.write("  - Demo Auto-Catch Roster NPM (belum registrasi): 2406556677 (Basdat A & DDP1 A + 3 nilai pra-registrasi)")

    def _upsert_user(
        self,
        *,
        username: str,
        first_name: str,
        last_name: str,
        npm: str,
        email: str,
        role: str,
        angkatan: int,
        bio: str,
    ) -> User:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "npm": npm,
                "email": email,
                "role": role,
                "fakultas": "Fakultas Ilmu Komputer",
                "program_studi": "Ilmu Komputer",
                "angkatan": angkatan,
                "bio": bio,
            },
        )
        if created:
            user.set_password("sirekap123")
            user.save()
        return user
