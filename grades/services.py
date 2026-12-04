"""Domain services for class-scoped authorization, grade upserts, and NPM Roster auto-sync."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.models import User

from .models import (
    Assessment,
    ClassRoster,
    CourseClass,
    Grade,
    GradeHistory,
    Notification,
    PendingGrade,
)

NPM_REGEX = re.compile(r"^[0-9]{8,20}$")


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


def normalize_npm(raw_npm) -> str:
    """Normalize and validate an 8-20 digit numeric NPM."""
    if raw_npm is None:
        raise ValidationError("NPM tidak boleh kosong.")
    if isinstance(raw_npm, float) and raw_npm.is_integer():
        npm_str = str(int(raw_npm))
    else:
        npm_str = str(raw_npm).strip()
    if not NPM_REGEX.match(npm_str):
        raise ValidationError(f"NPM '{npm_str}' tidak valid (harus 8–20 digit angka).")
    return npm_str


def get_assistant_class_or_403(user: User, class_id: int) -> CourseClass:
    """Return CourseClass if user is an assigned Asisten Dosen or Admin."""
    course_class = get_object_or_404(CourseClass, pk=class_id)
    if user.is_admin_panel:
        return course_class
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
    notify: bool = True,
) -> tuple[Grade, bool]:
    """
    Create or update a student's grade with strict validation (0-100, enrollment check,
    anti-self-grading invariant), GradeHistory audit trail logging, and lightweight notification.
    """
    if not assessment.course_class.is_assistant(actor):
        raise PermissionDenied(
            "Asisten dosen hanya dapat memasukkan nilai pada kelas yang menjadi tanggung jawabnya."
        )

    score = validate_score_value(raw_score)
    if assessment.course_class.assistants.filter(pk=student.pk).exists():
        raise ValidationError(
            f"{student.display_name} adalah asisten dosen di kelas {assessment.course_class.class_name} "
            "sehingga tidak dapat diberi nilai pada kelas yang sama."
        )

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
        if notify and assessment.is_published:
            Notification.objects.create(
                recipient=student,
                category=Notification.Category.GRADE_NEW,
                title=f"Nilai baru: {assessment.title}",
                message=f"{assessment.course_class.class_name} · Nilai {score} ({grade.letter_grade})",
                target_url=f"/grades/my-grades/?course_class={assessment.course_class_id}",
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
            if notify and assessment.is_published:
                Notification.objects.create(
                    recipient=student,
                    category=Notification.Category.GRADE_UPDATED,
                    title=f"Nilai diperbarui: {assessment.title}",
                    message=f"{assessment.course_class.class_name} · {previous_score} → {score} ({existing.letter_grade})",
                    target_url=f"/grades/my-grades/?course_class={assessment.course_class_id}",
                )
    return existing, False


@transaction.atomic
def upsert_pending_grade(
    *,
    assessment: Assessment,
    npm: str,
    raw_score,
    actor: User,
    notes: str = "",
) -> tuple[PendingGrade, bool]:
    """Store a pre-registration grade for a rostered NPM whose account does not exist yet."""
    if not assessment.course_class.is_assistant(actor):
        raise PermissionDenied(
            "Asisten dosen hanya dapat memasukkan nilai pada kelas yang menjadi tanggung jawabnya."
        )

    cleaned_npm = normalize_npm(npm)
    score = validate_score_value(raw_score)
    if not ClassRoster.objects.filter(course_class=assessment.course_class, npm=cleaned_npm).exists():
        raise ValidationError(
            f"NPM '{cleaned_npm}' tidak terdaftar pada roster kelas {assessment.course_class.class_name}."
        )

    pending, created = PendingGrade.objects.update_or_create(
        assessment=assessment,
        npm=cleaned_npm,
        defaults={
            "score": score,
            "notes": notes.strip(),
            "updated_by": actor,
        },
    )
    return pending, created


@transaction.atomic
def add_roster_entry(
    *,
    course_class: CourseClass,
    raw_npm,
    student_name: str = "",
) -> tuple[ClassRoster, bool, bool]:
    """
    Add or update a student NPM in a class's pre-enrollment roster (from SATU UI / SLCM).
    If a User with that NPM already exists (and is not an assistant of this class),
    immediately enrolls them and claims any pending grades.
    Returns (roster_entry, created, linked_to_existing_user).
    """
    npm = normalize_npm(raw_npm)
    cleaned_name = (student_name or "").strip()

    entry, created = ClassRoster.objects.get_or_create(
        course_class=course_class,
        npm=npm,
        defaults={"student_name": cleaned_name},
    )
    if not created and cleaned_name and entry.student_name != cleaned_name:
        entry.student_name = cleaned_name
        entry.save(update_fields=["student_name"])

    linked_now = False
    existing_user = User.objects.filter(npm=npm, is_active=True).first()
    if existing_user and not course_class.assistants.filter(pk=existing_user.pk).exists():
        if not course_class.students.filter(pk=existing_user.pk).exists():
            course_class.students.add(existing_user)
        if entry.claimed_user_id != existing_user.pk:
            entry.claimed_user = existing_user
            entry.claimed_at = timezone.now()
            entry.save(update_fields=["claimed_user", "claimed_at"])
            linked_now = True
        sync_user_enrollments_and_pending_grades(existing_user)

    return entry, created, linked_now


@transaction.atomic
def sync_user_enrollments_and_pending_grades(user: User) -> dict:
    """
    Automatically match a user's NPM against all ClassRoster and PendingGrade records
    across the entire faculty (maba & kating). Runs on Register, Login, and Roster Import.
    """
    if not user or not user.pk or not user.npm:
        return {"classes_added": [], "grades_claimed": 0}

    npm = user.npm.strip()

    # Auto-infer UI cohort year (angkatan) from NPM prefix if missing
    if not user.angkatan:
        inferred = User.infer_angkatan_from_npm(npm)
        if inferred:
            user.angkatan = inferred
            user.save(update_fields=["angkatan"])

    classes_added: list[CourseClass] = []
    now = timezone.now()

    roster_entries = ClassRoster.objects.filter(
        npm=npm, claimed_user__isnull=True
    ).select_related("course_class")
    for entry in roster_entries:
        cls = entry.course_class
        # Never auto-enroll an assistant into a class they themselves teach
        if cls.assistants.filter(pk=user.pk).exists():
            continue

        if not cls.students.filter(pk=user.pk).exists():
            cls.students.add(user)
            classes_added.append(cls)

        if entry.claimed_user_id != user.pk:
            entry.claimed_user = user
            entry.claimed_at = now
            entry.save(update_fields=["claimed_user", "claimed_at"])

    grades_claimed = 0
    pending_list = PendingGrade.objects.filter(npm=npm).select_related(
        "assessment__course_class", "updated_by"
    )
    for pending in pending_list:
        cls = pending.assessment.course_class
        if cls.assistants.filter(pk=user.pk).exists():
            continue

        if not cls.students.filter(pk=user.pk).exists():
            cls.students.add(user)
            if cls not in classes_added:
                classes_added.append(cls)

        existing = Grade.objects.filter(assessment=pending.assessment, student=user).first()
        if existing is None:
            grade = Grade(
                assessment=pending.assessment,
                student=user,
                score=pending.score,
                notes=pending.notes,
                updated_by=pending.updated_by,
            )
            grade.full_clean()
            grade.save()
            GradeHistory.objects.create(
                grade=grade,
                previous_score=None,
                new_score=pending.score,
                changed_by=pending.updated_by,
                source=GradeHistory.Source.EXCEL,
                reason="Otomatis terhubung dari nilai pra-registrasi (NPM)",
            )
            grades_claimed += 1
        pending.delete()

    if classes_added or grades_claimed:
        cls_names = ", ".join(c.class_name for c in classes_added[:3])
        if len(classes_added) > 3:
            cls_names += f" (+{len(classes_added) - 3} lainnya)"
        summary_parts = []
        if classes_added:
            summary_parts.append(f"Kelas: {cls_names}")
        if grades_claimed:
            summary_parts.append(f"{grades_claimed} nilai pra-registrasi terhubung")
        Notification.objects.create(
            recipient=user,
            category=Notification.Category.CLASS_ENROLLED,
            title="Sinkronisasi Roster SATU UI / SLCM",
            message=" · ".join(summary_parts),
            target_url="/grades/my-grades/",
        )

    return {"classes_added": classes_added, "grades_claimed": grades_claimed}
