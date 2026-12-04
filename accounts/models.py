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
