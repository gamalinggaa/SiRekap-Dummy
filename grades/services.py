"""Domain services for strict class-scoped authorization and validated grade operations."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from accounts.models import User

from .models import Assessment, CourseClass, Grade, GradeHistory


def validate_score_value(raw_value) -> Decimal:
    """Parse and strictly validate a score in range [0, 100]."""
    if raw_value is None or str(raw_value).strip() == "":
        raise ValidationError("Nilai tidak boleh kosong.")

    cleaned = str(raw_value).strip().replace(",", ".")
    try:
        dec = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValidationError(f"Nilai '{raw_value}' bukan angka yang valid.") from exc

    if not dec.is_finite():
        raise ValidationError("Nilai harus berupa angka terbatas (0 hingga 100).")

    if dec < Decimal("0.00") or dec > Decimal("100.00"):
        raise ValidationError("Nilai harus berada dalam rentang 0 hingga 100.")

    return dec.quantize(Decimal("0.01"))


def get_assistant_class_or_403(user: User, class_id: int) -> CourseClass:
    """Return CourseClass only if user is an assigned Asisten Dosen for it."""
    course_class = get_object_or_404(CourseClass, pk=class_id)
    if not course_class.is_assistant(user):
        raise PermissionDenied(
            "Anda hanya dapat mengelola kelas yang menjadi tanggung jawab Anda."
        )
    return course_class


def get_assistant_assessment_or_403(user: User, assessment_id: int) -> Assessment:
    """Return Assessment only if user is an assigned Asisten Dosen of its class."""
    assessment = get_object_or_404(
        Assessment.objects.select_related("course_class"),
        pk=assessment_id,
    )
    if not assessment.course_class.is_assistant(user):
        raise PermissionDenied(
            "Anda tidak memiliki hak akses untuk mengelola komponen penilaian di kelas ini."
        )
    return assessment


def get_assistant_grade_or_403(user: User, grade_id: int) -> Grade:
    """Return Grade only if user is an assigned Asisten Dosen of its class."""
    grade = get_object_or_404(
        Grade.objects.select_related("assessment__course_class", "student"),
        pk=grade_id,
    )
    if not grade.assessment.course_class.is_assistant(user):
        raise PermissionDenied(
            "Anda tidak memiliki hak akses untuk mengubah nilai pada kelas ini."
        )
    return grade


@transaction.atomic
def upsert_grade(
    *,
    assessment: Assessment,
    student: User,
    raw_score,
    actor: User,
    notes: str = "",
    source: str = GradeHistory.Source.MANUAL,
    reason: str = "",
) -> tuple[Grade, bool]:
    """
    Create or update a student's grade with strict validation (0-100 & enrollment check)
    and automatic GradeHistory audit trail logging.
    """
    if not assessment.course_class.is_assistant(actor):
        raise PermissionDenied(
            "Asisten dosen hanya dapat memasukkan nilai pada kelas yang menjadi tanggung jawabnya."
        )

    score = validate_score_value(raw_score)
    if not student.is_mahasiswa:
        raise ValidationError("Nilai hanya dapat diberikan kepada pengguna Mahasiswa.")

    if not assessment.course_class.students.filter(pk=student.pk).exists():
        raise ValidationError(
            f"Mahasiswa {student.display_name} ({student.npm or student.username}) "
            f"tidak terdaftar pada kelas {assessment.course_class.class_name}."
        )

    existing = Grade.objects.filter(assessment=assessment, student=student).first()
    if existing is None:
        grade = Grade(
            assessment=assessment,
            student=student,
            score=score,
            notes=notes.strip(),
            updated_by=actor,
        )
        grade.full_clean()
        grade.save()
        GradeHistory.objects.create(
            grade=grade,
            previous_score=None,
            new_score=score,
            changed_by=actor,
            source=source,
            reason=reason.strip() or "Input nilai awal",
        )
        return grade, True

    previous_score = existing.score
    cleaned_notes = notes.strip()
    changed = previous_score != score or existing.notes != cleaned_notes
    if changed:
        existing.score = score
        existing.notes = cleaned_notes
        existing.updated_by = actor
        existing.full_clean()
        existing.save()
        if previous_score != score:
            GradeHistory.objects.create(
                grade=existing,
                previous_score=previous_score,
                new_score=score,
                changed_by=actor,
                source=source,
                reason=reason.strip() or "Pembaruan nilai",
            )
    return existing, False
