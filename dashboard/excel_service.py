"""Excel import and export services powered by openpyxl."""

from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from django.core.exceptions import ValidationError
from django.utils import timezone
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from accounts.models import User
from grades.models import Assessment, ClassRoster, CourseClass, Grade, GradeHistory, PendingGrade
from grades.services import add_roster_entry, upsert_grade, upsert_pending_grade

NAVY_FILL = PatternFill(start_color="0B2545", end_color="0B2545", fill_type="solid")
GOLD_FILL = PatternFill(start_color="FFCD00", end_color="FFCD00", fill_type="solid")
SUBHEADER_FILL = PatternFill(start_color="E9F1FA", end_color="E9F1FA", fill_type="solid")
ZEBRA_FILL = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0B2545")
BOLD_FONT = Font(name="Calibri", size=11, bold=True, color="0B2545")
REGULAR_FONT = Font(name="Calibri", size=11, color="1E293B")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _safe_excel_text(value: str | None) -> str:
    """Neutralize Excel formula injection (=, +, -, @) in exported text cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _autofit_columns(ws, min_width: int = 12, max_width: int = 44) -> None:
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            val = "" if cell.value is None else str(cell.value)
            if len(val) > max_len:
                max_len = len(val)
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 4, max_width))


def export_student_grades_xlsx(
    student: User,
    course_class: CourseClass | None = None,
    semester: str | None = None,
) -> BytesIO:
    """Export personal published grades of one student into a formatted .xlsx workbook."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rekap Nilai Pribadi"

    enrolled_classes = student.enrolled_classes.all().order_by("code", "class_name")
    if semester:
        enrolled_classes = enrolled_classes.filter(semester=semester)

    grades_qs = (
        Grade.objects.filter(
            student=student,
            assessment__is_published=True,
            assessment__course_class__in=enrolled_classes,
        )
        .select_related("assessment__course_class")
        .order_by("assessment__course_class__code", "assessment__date", "assessment__title")
    )
    if course_class is not None:
        grades_qs = grades_qs.filter(assessment__course_class=course_class)

    grades = list(grades_qs)
    scores = [float(g.score) for g in grades]
    avg_val = round(sum(scores) / len(scores), 2) if scores else 0.0
    max_val = round(max(scores), 2) if scores else 0.0
    min_val = round(min(scores), 2) if scores else 0.0

    # Title & Student Metadata
    ws["A1"] = "SIREKAP — REKAPITULASI NILAI PRIBADI MAHASISWA"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A1:J1")

    meta_rows = [
        ("Nama Mahasiswa", _safe_excel_text(student.display_name), "Jumlah Komponen", len(grades)),
        ("NPM", _safe_excel_text(student.npm or "-"), "Rata-Rata Nilai", avg_val if scores else "-"),
        (
            "Program Studi",
            _safe_excel_text(
                f"{student.program_studi or '-'}"
                + (f" (Angkatan {student.angkatan})" if student.angkatan else "")
            ),
            "Nilai Tertinggi",
            max_val if scores else "-",
        ),
        (
            "Semester / Ekspor",
            _safe_excel_text(
                f"{semester or 'Semua Semester'} · {timezone.localtime(timezone.now()).strftime('%d %B %Y %H:%M WIB')}"
            ),
            "Nilai Terendah",
            min_val if scores else "-",
        ),
    ]
    for idx, (k1, v1, k2, v2) in enumerate(meta_rows, start=3):
        ws.cell(row=idx, column=1, value=k1).font = BOLD_FONT
        ws.cell(row=idx, column=2, value=v1).font = REGULAR_FONT
        ws.cell(row=idx, column=6, value=k2).font = BOLD_FONT
        ws.cell(row=idx, column=7, value=v2).font = REGULAR_FONT

    # Table Header
    header_row = 8
    headers = [
        "No",
        "Kode MK",
        "Kelas",
        "Mata Kuliah",
        "Judul Komponen",
        "Jenis",
        "Tanggal",
        "Bobot (%)",
        "Nilai",
        "Huruf Mutu",
        "Catatan",
    ]
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=text)
        cell.font = HEADER_FONT
        cell.fill = NAVY_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER
    ws.row_dimensions[header_row].height = 24

    for row_num, grade in enumerate(grades, start=1):
        r = header_row + row_num
        row_values = [
            row_num,
            _safe_excel_text(grade.assessment.course_class.code),
            _safe_excel_text(grade.assessment.course_class.class_name),
            _safe_excel_text(grade.assessment.course_class.name),
            _safe_excel_text(grade.assessment.title),
            _safe_excel_text(grade.assessment.get_assessment_type_display()),
            grade.assessment.date.strftime("%Y-%m-%d"),
            float(grade.assessment.weight),
            float(grade.score),
            grade.letter_grade,
            _safe_excel_text(grade.notes),
        ]
        for col_idx, val in enumerate(row_values, start=1):
            cell = ws.cell(row=r, column=col_idx, value=val)
            cell.font = REGULAR_FONT
            cell.border = THIN_BORDER
            if row_num % 2 == 0:
                cell.fill = ZEBRA_FILL
            if col_idx in (1, 7, 8, 9, 10):
                cell.alignment = Alignment(horizontal="center")
            if col_idx in (8, 9):
                cell.number_format = "0.00"

    ws.freeze_panes = "A9"
    _autofit_columns(ws)

    # Sheet 2: Per-Course Summary
    ws2 = wb.create_sheet(title="Ringkasan per Kelas")
    ws2["A1"] = "RINGKASAN STATISTIK NILAI PER KELAS"
    ws2["A1"].font = TITLE_FONT
    ws2.merge_cells("A1:F1")

    s2_headers = ["Kode MK", "Kelas", "Mata Kuliah", "Jumlah Nilai", "Rata-Rata", "Tertinggi", "Terendah"]
    for col_idx, text in enumerate(s2_headers, start=1):
        cell = ws2.cell(row=3, column=col_idx, value=text)
        cell.font = HEADER_FONT
        cell.fill = NAVY_FILL
        cell.alignment = Alignment(horizontal="center")
        cell.border = THIN_BORDER

    row_cursor = 4
    for c in enrolled_classes:
        c_scores = [float(g.score) for g in grades if g.assessment.course_class_id == c.id]
        vals = [
            _safe_excel_text(c.code),
            _safe_excel_text(c.class_name),
            _safe_excel_text(c.name),
            len(c_scores),
            round(sum(c_scores) / len(c_scores), 2) if c_scores else "-",
            round(max(c_scores), 2) if c_scores else "-",
            round(min(c_scores), 2) if c_scores else "-",
        ]
        for col_idx, val in enumerate(vals, start=1):
            cell = ws2.cell(row=row_cursor, column=col_idx, value=val)
            cell.font = REGULAR_FONT
            cell.border = THIN_BORDER
            if col_idx >= 4:
                cell.alignment = Alignment(horizontal="center")
        row_cursor += 1
    _autofit_columns(ws2)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def export_class_grades_xlsx(course_class: CourseClass) -> BytesIO:
    """Export complete student × assessment grade matrix for an Asisten Dosen's class."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rekap Kelas"

    assessments = list(course_class.assessments.all().order_by("date", "id"))
    students = list(course_class.students.all().order_by("npm", "first_name"))
    grade_map = {
        (g.student_id, g.assessment_id): g
        for g in Grade.objects.filter(assessment__course_class=course_class)
    }

    ws["A1"] = f"SIREKAP — REKAP NILAI KELAS {course_class.class_name} ({course_class.name})"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"Kode MK: {course_class.code} | Semester: {course_class.semester} | Dosen: {course_class.lecturer or '-'}"
    ws["A2"].font = REGULAR_FONT

    headers = ["No", "NPM", "Nama Mahasiswa"] + [a.title for a in assessments] + ["Rata-Rata"]
    header_row = 4
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=_safe_excel_text(text))
        cell.font = HEADER_FONT
        cell.fill = NAVY_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER
    ws.row_dimensions[header_row].height = 24

    for idx, student in enumerate(students, start=1):
        r = header_row + idx
        student_scores = []
        row_vals = [idx, _safe_excel_text(student.npm or "-"), _safe_excel_text(student.display_name)]
        for a in assessments:
            grade = grade_map.get((student.id, a.id))
            if grade is not None:
                val = float(grade.score)
                student_scores.append(val)
                row_vals.append(val)
            else:
                row_vals.append("-")
        avg_val = round(sum(student_scores) / len(student_scores), 2) if student_scores else "-"
        row_vals.append(avg_val)

        for col_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=r, column=col_idx, value=val)
            cell.font = REGULAR_FONT
            cell.border = THIN_BORDER
            if idx % 2 == 0:
                cell.fill = ZEBRA_FILL
            if col_idx != 3:
                cell.alignment = Alignment(horizontal="center")
            if isinstance(val, float):
                cell.number_format = "0.00"

    ws.freeze_panes = "D5"
    _autofit_columns(ws)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def generate_import_template_xlsx(
    course_class: CourseClass,
    assessment: Assessment | None = None,
) -> BytesIO:
    """Generate a pre-populated .xlsx template for Asisten Dosen to upload scores."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Input Nilai"

    headers = ["NPM", "Nama Mahasiswa", "Nilai", "Catatan"]
    for col_idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=title)
        cell.font = HEADER_FONT
        cell.fill = NAVY_FILL
        cell.alignment = Alignment(horizontal="center")
        cell.border = THIN_BORDER
    ws.row_dimensions[1].height = 24

    existing_map = {}
    pending_map = {}
    if assessment is not None:
        existing_map = {
            g.student_id: g for g in Grade.objects.filter(assessment=assessment)
        }
        pending_map = {
            p.npm: p for p in PendingGrade.objects.filter(assessment=assessment)
        }

    students = list(course_class.students.all().order_by("npm", "first_name"))
    enrolled_npms = {s.npm for s in students if s.npm}
    row_idx = 2
    for student in students:
        existing = existing_map.get(student.id)
        ws.cell(row=row_idx, column=1, value=_safe_excel_text(student.npm or student.username)).border = THIN_BORDER
        ws.cell(row=row_idx, column=2, value=_safe_excel_text(student.display_name)).border = THIN_BORDER
        score_cell = ws.cell(
            row=row_idx,
            column=3,
            value=float(existing.score) if existing else "",
        )
        score_cell.border = THIN_BORDER
        score_cell.alignment = Alignment(horizontal="center")
        notes_cell = ws.cell(
            row=row_idx,
            column=4,
            value=_safe_excel_text(existing.notes) if existing else "",
        )
        notes_cell.border = THIN_BORDER
        row_idx += 1

    # Also include unclaimed ClassRoster entries so Asisten can pre-grade before student sign-up
    for roster in course_class.roster_entries.exclude(npm__in=enrolled_npms).order_by("npm"):
        pending = pending_map.get(roster.npm)
        ws.cell(row=row_idx, column=1, value=_safe_excel_text(roster.npm)).border = THIN_BORDER
        ws.cell(row=row_idx, column=2, value=_safe_excel_text(roster.student_name or "(Belum registrasi)")).border = THIN_BORDER
        score_cell = ws.cell(
            row=row_idx,
            column=3,
            value=float(pending.score) if pending else "",
        )
        score_cell.border = THIN_BORDER
        score_cell.alignment = Alignment(horizontal="center")
        notes_cell = ws.cell(
            row=row_idx,
            column=4,
            value=_safe_excel_text(pending.notes) if pending else "",
        )
        notes_cell.border = THIN_BORDER
        row_idx += 1

    _autofit_columns(ws)

    guide = wb.create_sheet(title="Petunjuk")
    guide_rows = [
        ("Panduan Impor Nilai Excel — SiRekap", ""),
        ("Kelas", course_class.full_label),
        ("Komponen", assessment.title if assessment else "(Pilih komponen saat upload)"),
        ("Format Kolom", "Wajib memiliki kolom 'NPM' dan 'Nilai'. Kolom 'Catatan' bersifat opsional."),
        ("Validasi Nilai", "Nilai harus berupa angka dalam rentang 0 sampai 100."),
        ("Baris Kosong", "Baris dengan kolom Nilai kosong akan dilewati secara otomatis."),
    ]
    for r_idx, (k, v) in enumerate(guide_rows, start=1):
        c1 = guide.cell(row=r_idx, column=1, value=k)
        c1.font = TITLE_FONT if r_idx == 1 else BOLD_FONT
        c2 = guide.cell(row=r_idx, column=2, value=v)
        c2.font = REGULAR_FONT
    _autofit_columns(guide)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output


@dataclass
class ExcelImportResult:
    created_count: int = 0
    updated_count: int = 0
    pending_count: int = 0
    skipped_count: int = 0
    errors: list[dict] = field(default_factory=list)

    @property
    def success_total(self) -> int:
        return self.created_count + self.updated_count + self.pending_count


@dataclass
class RosterImportResult:
    added_count: int = 0
    updated_count: int = 0
    auto_linked_count: int = 0
    errors: list[dict] = field(default_factory=list)

    @property
    def total_processed(self) -> int:
        return self.added_count + self.updated_count


def generate_roster_template_xlsx(course_class: CourseClass) -> BytesIO:
    """Generate a clean SATU UI / SLCM-compatible .xlsx roster template (NPM, Nama Mahasiswa)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Daftar Peserta"

    headers = ["NPM", "Nama Mahasiswa"]
    for col_idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=title)
        cell.font = HEADER_FONT
        cell.fill = NAVY_FILL
        cell.alignment = Alignment(horizontal="center")
        cell.border = THIN_BORDER
    ws.row_dimensions[1].height = 24

    sample_rows = [
        ("2606887784", "Gama Lingga Mahardhika"),
        ("2406331122", "Contoh Kating Angkatan 2024"),
    ]
    for r_idx, (npm, nama) in enumerate(sample_rows, start=2):
        ws.cell(row=r_idx, column=1, value=npm).border = THIN_BORDER
        ws.cell(row=r_idx, column=2, value=nama).border = THIN_BORDER
    _autofit_columns(ws)

    guide = wb.create_sheet(title="Petunjuk")
    guide_rows = [
        ("Panduan Impor Roster Peserta Kelas (SATU UI / SLCM)", ""),
        ("Kelas", course_class.full_label),
        ("Format Kolom", "Wajib memiliki kolom 'NPM' (8–20 digit angka). Kolom 'Nama' bersifat opsional."),
        ("Cara Kerja Auto-Catch", "Mahasiswa/kating yang NPM-nya tercantum di sini akan OTOMATIS masuk ke kelas ini begitu mereka mendaftar atau login di SiRekap."),
        ("Pra-Penilaian", "Asisten dosen sudah bisa mengimpor nilai untuk NPM di roster meski mahasiswanya belum membuat akun."),
    ]
    for r_idx, (k, v) in enumerate(guide_rows, start=1):
        c1 = guide.cell(row=r_idx, column=1, value=k)
        c1.font = TITLE_FONT if r_idx == 1 else BOLD_FONT
        guide.cell(row=r_idx, column=2, value=v).font = REGULAR_FONT
    _autofit_columns(guide)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def import_roster_from_xlsx(*, uploaded_file, course_class: CourseClass) -> RosterImportResult:
    """Import pre-enrollment student NPM list from a SATU UI / SLCM Excel (.xlsx) sheet."""
    ext = Path(getattr(uploaded_file, "name", "")).suffix.lower()
    if ext != ".xlsx":
        raise ValidationError("Format file tidak didukung. Unggah file Excel berformat .xlsx.")

    try:
        wb = openpyxl.load_workbook(uploaded_file, data_only=True, read_only=True)
    except Exception as exc:
        raise ValidationError("File Excel tidak dapat dibaca. Pastikan file berupa .xlsx yang valid.") from exc

    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    try:
        raw_headers = next(rows_iter)
    except StopIteration as exc:
        wb.close()
        raise ValidationError("File Excel kosong (tidak memiliki baris header).") from exc

    header_map = {
        str(col).strip().lower(): idx
        for idx, col in enumerate(raw_headers)
        if col is not None
    }

    npm_col = None
    for candidate in ("npm", "nim", "no pokok", "nomor pokok mahasiswa"):
        if candidate in header_map:
            npm_col = header_map[candidate]
            break

    name_col = None
    for candidate in ("nama", "nama mahasiswa", "nama lengkap", "name"):
        if candidate in header_map:
            name_col = header_map[candidate]
            break

    if npm_col is None:
        wb.close()
        raise ValidationError(
            "Kolom wajib 'NPM' tidak ditemukan pada baris pertama file Excel."
        )

    result = RosterImportResult()
    for row_number, row in enumerate(rows_iter, start=2):
        if not row or all(v is None or str(v).strip() == "" for v in row):
            continue

        raw_npm = row[npm_col] if npm_col < len(row) else None
        raw_name = row[name_col] if (name_col is not None and name_col < len(row)) else ""
        try:
            _, created, linked = add_roster_entry(
                course_class=course_class,
                raw_npm=raw_npm,
                student_name="" if raw_name is None else str(raw_name),
            )
            if created:
                result.added_count += 1
            else:
                result.updated_count += 1
            if linked:
                result.auto_linked_count += 1
        except ValidationError as exc:
            msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
            result.errors.append({"row": row_number, "npm": str(raw_npm or "-"), "message": msg})

    wb.close()
    return result


def import_grades_from_xlsx(
    *,
    uploaded_file,
    assessment: Assessment,
    actor: User,
) -> ExcelImportResult:
    """
    Parse an uploaded .xlsx file and upsert student grades for `assessment`.
    Strictly enforces:
    - File format (.xlsx)
    - Assistant owns `assessment.course_class`
    - Student NPM belongs to `assessment.course_class`
    - Score strictly in range 0-100
    """
    ext = Path(getattr(uploaded_file, "name", "")).suffix.lower()
    if ext != ".xlsx":
        raise ValidationError("Format file tidak didukung. Unggah file Excel berformat .xlsx.")

    try:
        wb = openpyxl.load_workbook(uploaded_file, data_only=True, read_only=True)
    except Exception as exc:
        raise ValidationError(
            "File Excel tidak dapat dibaca. Pastikan file berupa .xlsx yang valid."
        ) from exc

    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)

    try:
        raw_headers = next(rows_iter)
    except StopIteration as exc:
        wb.close()
        raise ValidationError("File Excel kosong (tidak memiliki baris header).") from exc

    header_map: dict[str, int] = {}
    for idx, col in enumerate(raw_headers):
        if col is None:
            continue
        normalized = str(col).strip().lower()
        header_map[normalized] = idx

    npm_col = None
    for candidate in ("npm", "nim", "username", "npm / username"):
        if candidate in header_map:
            npm_col = header_map[candidate]
            break

    score_col = None
    for candidate in ("nilai", "score", "nilai (0-100)", "skor"):
        if candidate in header_map:
            score_col = header_map[candidate]
            break

    notes_col = None
    for candidate in ("catatan", "notes", "keterangan", "feedback"):
        if candidate in header_map:
            notes_col = header_map[candidate]
            break

    if npm_col is None or score_col is None:
        wb.close()
        raise ValidationError(
            "Header wajib tidak ditemukan. Pastikan baris pertama memiliki kolom 'NPM' dan 'Nilai'."
        )

    enrolled_students = list(assessment.course_class.students.all())
    by_npm = {s.npm.strip(): s for s in enrolled_students if s.npm}
    by_username = {s.username.strip().lower(): s for s in enrolled_students}
    rostered_npms = set(
        ClassRoster.objects.filter(course_class=assessment.course_class).values_list("npm", flat=True)
    )

    result = ExcelImportResult()
    for row_number, row in enumerate(rows_iter, start=2):
        if not row or all(v is None or str(v).strip() == "" for v in row):
            continue

        raw_npm = row[npm_col] if npm_col < len(row) else None
        raw_score = row[score_col] if score_col < len(row) else None
        raw_notes = row[notes_col] if (notes_col is not None and notes_col < len(row)) else ""

        if raw_npm is None or str(raw_npm).strip() == "":
            result.errors.append(
                {"row": row_number, "npm": "-", "message": "Kolom NPM kosong."}
            )
            continue

        # Normalize numeric Excel NPM cells (e.g., 2606887784.0 -> "2606887784")
        if isinstance(raw_npm, float) and raw_npm.is_integer():
            npm_str = str(int(raw_npm))
        else:
            npm_str = str(raw_npm).strip()

        if raw_score is None or str(raw_score).strip() == "":
            result.skipped_count += 1
            continue

        notes_str = "" if raw_notes is None else str(raw_notes).strip()
        student = by_npm.get(npm_str) or by_username.get(npm_str.lower())
        if student is None:
            # Support pre-registration grading if NPM exists in ClassRoster (SATU UI / SLCM list)
            if npm_str in rostered_npms:
                try:
                    upsert_pending_grade(
                        assessment=assessment,
                        npm=npm_str,
                        raw_score=raw_score,
                        actor=actor,
                        notes=notes_str,
                    )
                    result.pending_count += 1
                except ValidationError as exc:
                    msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
                    result.errors.append({"row": row_number, "npm": npm_str, "message": msg})
                continue

            result.errors.append(
                {
                    "row": row_number,
                    "npm": npm_str,
                    "message": f"Mahasiswa dengan NPM/username '{npm_str}' tidak terdaftar pada kelas maupun roster {assessment.course_class.class_name}.",
                }
            )
            continue

        try:
            _, created = upsert_grade(
                assessment=assessment,
                student=student,
                raw_score=raw_score,
                actor=actor,
                notes=notes_str,
                source=GradeHistory.Source.EXCEL,
                reason=f"Impor Excel ({getattr(uploaded_file, 'name', 'upload.xlsx')})",
            )
            if created:
                result.created_count += 1
            else:
                result.updated_count += 1
        except ValidationError as exc:
            msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
            result.errors.append({"row": row_number, "npm": npm_str, "message": msg})

    wb.close()
    return result
