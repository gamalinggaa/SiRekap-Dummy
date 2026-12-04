"""User model with database-backed Role-Based Access Control (RBAC) for SiRekap."""

from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models


npm_validator = RegexValidator(
    regex=r"^[0-9]{8,20}$",
    message="NPM/NIP harus terdiri dari 8 hingga 20 digit angka.",
)


class User(AbstractUser):
    """Custom user supporting Mahasiswa and Asisten Dosen roles + SSO UI identity."""

    class Role(models.TextChoices):
        MAHASISWA = "mahasiswa", "Mahasiswa"
        ASISTEN_DOSEN = "asisten_dosen", "Asisten Dosen"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.MAHASISWA,
        db_index=True,
        verbose_name="Peran Pengguna",
    )
    npm = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        validators=[npm_validator],
        verbose_name="NPM / NIP",
    )
    sso_username = models.CharField(
        max_length=150,
        unique=True,
        null=True,
        blank=True,
        verbose_name="Username SSO UI",
    )
    is_sso_linked = models.BooleanField(
        default=False,
        verbose_name="Terhubung SSO UI",
    )
    google_sub = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
        verbose_name="Google Account ID",
    )
    is_google_linked = models.BooleanField(
        default=False,
        verbose_name="Terhubung Google",
    )
    fakultas = models.CharField(
        max_length=120,
        blank=True,
        default="Fakultas Ilmu Komputer",
        verbose_name="Fakultas",
    )
    program_studi = models.CharField(
        max_length=120,
        blank=True,
        default="Ilmu Komputer",
        verbose_name="Program Studi",
    )
    angkatan = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="Angkatan",
    )
    bio = models.TextField(
        max_length=300,
        blank=True,
        verbose_name="Catatan Profil",
    )

    class Meta:
        verbose_name = "Pengguna"
        verbose_name_plural = "Pengguna"
        ordering = ["role", "first_name", "username"]

    @property
    def is_mahasiswa(self) -> bool:
        return self.role == self.Role.MAHASISWA

    @property
    def is_asisten_dosen(self) -> bool:
        return self.role == self.Role.ASISTEN_DOSEN

    @property
    def is_admin_panel(self) -> bool:
        return bool(self.is_staff or self.is_superuser)

    @property
    def has_student_access(self) -> bool:
        """True for Mahasiswa OR kating Asisten Dosen who are also enrolled in courses as students."""
        if self.is_mahasiswa:
            return True
        if self.pk:
            return self.enrolled_classes.exists()
        return False

    @property
    def has_assistant_access(self) -> bool:
        return self.is_asisten_dosen

    @property
    def is_dual_role(self) -> bool:
        """True for kating who both assist courses AND take courses as students."""
        return self.has_assistant_access and self.has_student_access and not self.is_admin_panel

    @staticmethod
    def infer_angkatan_from_npm(npm: str | None) -> int | None:
        """Infer Universitas Indonesia cohort year from the first 2 digits of NPM (e.g. 2406... -> 2024)."""
        if not npm:
            return None
        cleaned = str(npm).strip()
        if len(cleaned) >= 8 and cleaned[:2].isdigit():
            year = 2000 + int(cleaned[:2])
            if 2010 <= year <= 2035:
                return year
        return None

    def save(self, *args, **kwargs):
        if not self.angkatan and self.npm:
            self.angkatan = self.infer_angkatan_from_npm(self.npm)
        super().save(*args, **kwargs)

    @property
    def display_name(self) -> str:
        full = self.get_full_name().strip()
        return full if full else self.username

    @property
    def role_label(self) -> str:
        if self.is_admin_panel:
            return "Admin"
        return self.get_role_display()

    def __str__(self) -> str:
        npm_part = f" ({self.npm})" if self.npm else ""
        return f"{self.display_name}{npm_part} [{self.get_role_display()}]"
