"""Database models for Course Classes, Assessments (Quiz/UTS/UAS), Grades, and History."""

from decimal import Decimal
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from accounts.models import User


def _generate_code(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(3).upper()}"


class CourseClass(models.Model):
    """Represents a course class (e.g., DDP1 A) with assigned assistants and enrolled students."""

    code = models.CharField(max_length=30, verbose_name="Kode Mata Kuliah")
    name = models.CharField(max_length=150, verbose_name="Nama Mata Kuliah")
    class_name = models.CharField(max_length=50, verbose_name="Nama Kelas")
    semester = models.CharField(
        max_length=50,
        default="Gasal 2026/2027",
        verbose_name="Semester",
    )
    lecturer = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Dosen Pengampu",
    )
    description = models.TextField(blank=True, verbose_name="Deskripsi Kelas")
    join_code = models.CharField(
        max_length=32,
        unique=True,
        blank=True,
        null=True,
        verbose_name="Kode Gabung Mahasiswa",
        help_text="Dibagikan ke mahasiswa agar bisa gabung kelas saat daftar atau dari dashboard.",
    )
    assistant_invite_code = models.CharField(
        max_length=32,
        unique=True,
        blank=True,
        null=True,
        verbose_name="Kode Undangan Asisten Dosen",
        help_text="Kode rahasia untuk verifikasi pendaftaran Asisten Dosen pada kelas ini.",
    )
    assistants = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="assisted_classes",
        limit_choices_to={"role": User.Role.ASISTEN_DOSEN},
        blank=True,
        verbose_name="Asisten Dosen",
    )
    students = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="enrolled_classes",
        blank=True,
        verbose_name="Mahasiswa Terdaftar",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Kelas Mata Kuliah"
        verbose_name_plural = "Kelas Mata Kuliah"
        ordering = ["code", "class_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["code", "class_name", "semester"],
                name="unique_course_class_semester",
            )
        ]

    def save(self, *args, **kwargs):
        if not self.join_code:
            self.join_code = _generate_code("KLS")
        if not self.assistant_invite_code:
            self.assistant_invite_code = _generate_code("ASDOS")
        self.join_code = self.join_code.strip().upper()
        self.assistant_invite_code = self.assistant_invite_code.strip().upper()
        super().save(*args, **kwargs)

    @property
    def full_label(self) -> str:
        return f"{self.class_name} — {self.name}"

    def is_assistant(self, user: User) -> bool:
        if not user or not user.is_authenticated or not user.is_asisten_dosen:
            return False
        return self.assistants.filter(pk=user.pk).exists()

    def is_student(self, user: User) -> bool:
        if not user or not user.is_authenticated:
            return False
        return self.students.filter(pk=user.pk).exists()

    def __str__(self) -> str:
        return f"{self.code} ({self.class_name}) - {self.semester}"


class Assessment(models.Model):
    """Quiz, Midterm (UTS), Final Exam (UAS), or Assignment within a CourseClass."""

    class AssessmentType(models.TextChoices):
        KUIS = "KUIS", "Kuis"
        UTS = "UTS", "Ujian Tengah Semester (UTS)"
        UAS = "UAS", "Ujian Akhir Semester (UAS)"
        TUGAS = "TUGAS", "Tugas / Lab"

    course_class = models.ForeignKey(
        CourseClass,
        on_delete=models.CASCADE,
        related_name="assessments",
        verbose_name="Kelas",
    )
    title = models.CharField(max_length=150, verbose_name="Judul Penilaian")
    assessment_type = models.CharField(
        max_length=10,
        choices=AssessmentType.choices,
        default=AssessmentType.KUIS,
        db_index=True,
        verbose_name="Jenis Komponen",
    )
    date = models.DateField(verbose_name="Tanggal Pelaksanaan")
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("10.00"),
        validators=[
            MinValueValidator(Decimal("0.00")),
            MaxValueValidator(Decimal("100.00")),
        ],
        verbose_name="Bobot (%)",
    )
    is_published = models.BooleanField(
        default=True,
        verbose_name="Publikasikan ke Mahasiswa",
    )
    description = models.TextField(blank=True, verbose_name="Keterangan / Topik")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_assessments",
        verbose_name="Dibuat Oleh",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Komponen Penilaian"
        verbose_name_plural = "Komponen Penilaian"
        ordering = ["date", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["course_class", "title"],
                name="unique_assessment_per_class",
            ),
            models.CheckConstraint(
                condition=Q(weight__gte=Decimal("0.00")) & Q(weight__lte=Decimal("100.00")),
                name="assessment_weight_between_0_and_100",
            ),
        ]

    @property
    def type_badge_class(self) -> str:
        mapping = {
            self.AssessmentType.KUIS: "sr-tag-blue",
            self.AssessmentType.UTS: "sr-tag-amber",
            self.AssessmentType.UAS: "sr-tag-red",
            self.AssessmentType.TUGAS: "sr-tag-neutral",
        }
        return mapping.get(self.assessment_type, "sr-tag-neutral")

    @property
    def short_type_label(self) -> str:
        """Compact label for tags in tables (Kuis, UTS, UAS, Tugas)."""
        mapping = {
            self.AssessmentType.KUIS: "Kuis",
            self.AssessmentType.UTS: "UTS",
            self.AssessmentType.UAS: "UAS",
            self.AssessmentType.TUGAS: "Tugas",
        }
        return mapping.get(self.assessment_type, self.get_assessment_type_display())

    def __str__(self) -> str:
        return f"{self.title} [{self.course_class.class_name}]"


class Grade(models.Model):
    """Individual student grade for an Assessment, strictly validated between 0 and 100."""

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name="grades",
        verbose_name="Komponen Penilaian",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="grades",
        verbose_name="Mahasiswa",
    )
    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(
                Decimal("0.00"),
                message="Nilai tidak boleh kurang dari 0.",
            ),
            MaxValueValidator(
                Decimal("100.00"),
                message="Nilai tidak boleh lebih dari 100.",
            ),
        ],
        verbose_name="Nilai (0-100)",
    )
    notes = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Catatan Asisten",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="graded_records",
        verbose_name="Terakhir Diperbarui Oleh",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Nilai Mahasiswa"
        verbose_name_plural = "Nilai Mahasiswa"
        ordering = ["-assessment__date", "assessment__title", "student__first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "student"],
                name="unique_grade_per_student_assessment",
            ),
            models.CheckConstraint(
                condition=Q(score__gte=Decimal("0.00")) & Q(score__lte=Decimal("100.00")),
                name="grade_score_between_0_and_100",
            ),
        ]

    def clean(self):
        super().clean()
        if self.score is not None:
            if self.score < Decimal("0.00") or self.score > Decimal("100.00"):
                raise ValidationError(
                    {"score": "Nilai harus berada dalam rentang 0 hingga 100."}
                )
        if self.assessment_id and self.student_id:
            course_class = self.assessment.course_class
            if course_class.assistants.filter(pk=self.student_id).exists():
                raise ValidationError(
                    {
                        "student": (
                            f"{self.student.display_name} adalah asisten dosen di kelas "
                            f"{course_class.class_name} sehingga tidak dapat diberi nilai pada kelas yang sama."
                        )
                    }
                )
            if not course_class.students.filter(pk=self.student_id).exists():
                raise ValidationError(
                    {
                        "student": (
                            f"Mahasiswa {self.student.display_name} tidak terdaftar pada kelas "
                            f"{course_class.class_name}."
                        )
                    }
                )

    @property
    def letter_grade(self) -> str:
        """Convert numerical score (0-100) to Universitas Indonesia letter grade scale."""
        val = float(self.score)
        if val >= 85:
            return "A"
        if val >= 80:
            return "A-"
        if val >= 75:
            return "B+"
        if val >= 70:
            return "B"
        if val >= 65:
            return "B-"
        if val >= 60:
            return "C+"
        if val >= 55:
            return "C"
        if val >= 40:
            return "D"
        return "E"

    @property
    def score_badge_class(self) -> str:
        val = float(self.score)
        if val >= 80:
            return "sr-tag-green"
        if val >= 65:
            return "sr-tag-blue"
        if val >= 55:
            return "sr-tag-amber"
        return "sr-tag-red"

    def __str__(self) -> str:
        return f"{self.student.display_name} — {self.assessment.title}: {self.score}"


class GradeHistory(models.Model):
    """Audit trail recording every grade creation and score update."""

    class Source(models.TextChoices):
        MANUAL = "manual", "Input Manual"
        BATCH = "batch", "Input Massal"
        EXCEL = "excel", "Impor Excel"

    grade = models.ForeignKey(
        Grade,
        on_delete=models.CASCADE,
        related_name="history",
        verbose_name="Data Nilai",
    )
    previous_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Nilai Sebelumnya",
    )
    new_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        verbose_name="Nilai Baru",
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="grade_changes",
        verbose_name="Diubah Oleh",
    )
    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.MANUAL,
        verbose_name="Sumber Perubahan",
    )
    reason = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Alasan / Keterangan",
    )
    changed_at = models.DateTimeField(auto_now_add=True, verbose_name="Waktu Perubahan")

    class Meta:
        verbose_name = "Riwayat Perubahan Nilai"
        verbose_name_plural = "Riwayat Perubahan Nilai"
        ordering = ["-changed_at", "-id"]

    @property
    def is_revision(self) -> bool:
        return self.previous_score is not None

    @property
    def delta(self) -> Decimal | None:
        if self.previous_score is None:
            return None
        return (self.new_score - self.previous_score).quantize(Decimal("0.01"))

    @property
    def source_badge_class(self) -> str:
        if self.source == self.Source.EXCEL:
            return "sr-tag-blue"
        return "sr-tag-neutral"

    def __str__(self) -> str:
        prev = "-" if self.previous_score is None else f"{self.previous_score}"
        return f"{self.grade.student.display_name} ({self.grade.assessment.title}): {prev} → {self.new_score}"


class ClassRoster(models.Model):
    """
    Pre-enrollment student roster per class (typically imported from SATU UI / SLCM Excel).
    Enables automatic class enrollment ('auto-catch') the moment a student or kating
    registers or logs in with a matching NPM.
    """

    course_class = models.ForeignKey(
        CourseClass,
        on_delete=models.CASCADE,
        related_name="roster_entries",
        verbose_name="Kelas",
    )
    npm = models.CharField(
        max_length=20,
        db_index=True,
        verbose_name="NPM Mahasiswa",
    )
    student_name = models.CharField(
        max_length=150,
        blank=True,
        verbose_name="Nama Sesuai SATU UI / SLCM",
    )
    claimed_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="roster_claims",
        verbose_name="Akun Terhubung",
    )
    claimed_at = models.DateTimeField(null=True, blank=True, verbose_name="Waktu Terhubung")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Roster Peserta Kelas"
        verbose_name_plural = "Roster Peserta Kelas"
        ordering = ["npm"]
        constraints = [
            models.UniqueConstraint(
                fields=["course_class", "npm"],
                name="unique_roster_npm_per_class",
            )
        ]

    @property
    def is_claimed(self) -> bool:
        return self.claimed_user_id is not None

    def __str__(self) -> str:
        return f"{self.npm} — {self.student_name or '-'} [{self.course_class.class_name}]"


class PendingGrade(models.Model):
    """
    Grades recorded by Asisten Dosen for a rostered NPM whose student has not yet
    registered an account. Automatically converted into real Grade records upon sign-up/login.
    """

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name="pending_grades",
        verbose_name="Komponen Penilaian",
    )
    npm = models.CharField(max_length=20, db_index=True, verbose_name="NPM Mahasiswa")
    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.00"), message="Nilai tidak boleh kurang dari 0."),
            MaxValueValidator(Decimal("100.00"), message="Nilai tidak boleh lebih dari 100."),
        ],
        verbose_name="Nilai (0-100)",
    )
    notes = models.CharField(max_length=255, blank=True, verbose_name="Catatan Asisten")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pending_graded_records",
        verbose_name="Diinput Oleh",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Nilai Pra-Registrasi"
        verbose_name_plural = "Nilai Pra-Registrasi"
        ordering = ["npm"]
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "npm"],
                name="unique_pending_grade_per_assessment_npm",
            ),
            models.CheckConstraint(
                condition=Q(score__gte=Decimal("0.00")) & Q(score__lte=Decimal("100.00")),
                name="pending_grade_score_between_0_and_100",
            ),
        ]

    def __str__(self) -> str:
        return f"Pending {self.npm} — {self.assessment.title}: {self.score}"


class Notification(models.Model):
    """Lightweight in-app notification for published/updated grades and auto-caught classes."""

    class Category(models.TextChoices):
        GRADE_NEW = "grade_new", "Nilai Baru"
        GRADE_UPDATED = "grade_updated", "Nilai Diperbarui"
        CLASS_ENROLLED = "class_enrolled", "Kelas Terhubung"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Penerima",
    )
    category = models.CharField(
        max_length=24,
        choices=Category.choices,
        default=Category.GRADE_NEW,
        verbose_name="Kategori",
    )
    title = models.CharField(max_length=160, verbose_name="Judul")
    message = models.CharField(max_length=255, blank=True, verbose_name="Ringkasan")
    target_url = models.CharField(max_length=255, blank=True, verbose_name="Tautan Tujuan")
    is_read = models.BooleanField(default=False, db_index=True, verbose_name="Sudah Dibaca")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Notifikasi"
        verbose_name_plural = "Notifikasi"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"], name="notif_recip_read_idx"),
        ]

    def __str__(self) -> str:
        return f"[{self.get_category_display()}] {self.recipient.username}: {self.title}"

