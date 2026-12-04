"""Forms for Login (NPM/Username/Email), Role-Verified Registration, Join Class, and Profile."""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import PasswordChangeForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator
from django.db import transaction

from grades.models import CourseClass

from .models import User, npm_validator

username_validator = RegexValidator(
    regex=r"^[a-zA-Z0-9._-]{3,40}$",
    message="Username hanya boleh berisi huruf, angka, titik (.), garis bawah (_), atau tanda hubung (-) (3–40 karakter).",
)


class LoginForm(forms.Form):
    """Login supporting NPM, Username, or Email + Password."""

    identifier = forms.CharField(
        label="NPM, Username, atau Email",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: 2606887784 atau gamalinggaa…",
                "autocomplete": "username",
                "spellcheck": "false",
            }
        ),
    )
    password = forms.CharField(
        label="Kata Sandi",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Masukkan kata sandi…",
                "autocomplete": "current-password",
            }
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.user_cache = None

    def clean(self):
        cleaned = super().clean()
        identifier = (cleaned.get("identifier") or "").strip()
        password = cleaned.get("password") or ""

        if identifier and password:
            username_to_auth = identifier
            if "@" in identifier:
                matched = User.objects.filter(email__iexact=identifier).first()
                if matched:
                    username_to_auth = matched.username
            elif identifier.isdigit():
                matched = User.objects.filter(npm=identifier).first()
                if matched:
                    username_to_auth = matched.username

            user = authenticate(self.request, username=username_to_auth, password=password)
            if user is None:
                raise forms.ValidationError(
                    "NPM/username/email atau kata sandi tidak cocok. Periksa kembali lalu coba lagi."
                )
            if not user.is_active:
                raise forms.ValidationError(
                    "Akun Anda sedang dinonaktifkan. Hubungi administrator."
                )
            self.user_cache = user

        return cleaned

    def get_user(self):
        return self.user_cache


class RegisterForm(forms.Form):
    """
    Registration supporting two verified tracks:
    - Mahasiswa: requires NPM, optional class join_code to auto-enroll.
    - Asisten Dosen: requires a valid secret CourseClass.assistant_invite_code
      managed by Admin so unauthorized students cannot self-register as assistants.
    """

    ACCOUNT_TYPE_CHOICES = [
        (User.Role.MAHASISWA, "Mahasiswa"),
        (User.Role.ASISTEN_DOSEN, "Asisten Dosen"),
    ]
    PROGRAM_CHOICES = [
        ("Ilmu Komputer", "Ilmu Komputer"),
        ("Sistem Informasi", "Sistem Informasi"),
        ("Ilmu Komputer (KKI)", "Ilmu Komputer (KKI)"),
    ]

    account_type = forms.ChoiceField(
        label="Daftar Sebagai",
        choices=ACCOUNT_TYPE_CHOICES,
        initial=User.Role.MAHASISWA,
        widget=forms.HiddenInput(),
    )
    full_name = forms.CharField(
        label="Nama Lengkap",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: Gama Lingga Mahardhika…",
                "autocomplete": "name",
            }
        ),
    )
    npm = forms.CharField(
        label="NPM / NIP",
        max_length=20,
        validators=[npm_validator],
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Contoh: 2606887784…",
                "inputmode": "numeric",
            }
        ),
    )
    username = forms.CharField(
        label="Username",
        max_length=40,
        validators=[username_validator],
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: gama.lingga…",
                "autocomplete": "username",
                "spellcheck": "false",
            }
        ),
    )
    email = forms.EmailField(
        label="Email UI / Aktif",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "nama@ui.ac.id…",
                "autocomplete": "email",
                "spellcheck": "false",
            }
        ),
    )
    program_studi = forms.ChoiceField(
        label="Program Studi",
        choices=PROGRAM_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    class_code = forms.CharField(
        label="Kode Kelas (Opsional)",
        max_length=32,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Contoh: DDP1A-2026 (bisa diisi nanti)…",
                "spellcheck": "false",
            }
        ),
    )
    invite_code = forms.CharField(
        label="Kode Verifikasi Asisten Dosen",
        max_length=32,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Masukkan kode undangan dari Admin/Dosen…",
                "spellcheck": "false",
            }
        ),
    )
    password1 = forms.CharField(
        label="Kata Sandi",
        min_length=8,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Minimal 8 karakter…",
                "autocomplete": "new-password",
            }
        ),
    )
    password2 = forms.CharField(
        label="Konfirmasi Kata Sandi",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ulangi kata sandi…",
                "autocomplete": "new-password",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.matched_student_class: CourseClass | None = None
        self.matched_assistant_class: CourseClass | None = None

    def clean_username(self):
        val = self.cleaned_data["username"].strip().lower()
        if User.objects.filter(username__iexact=val).exists():
            raise forms.ValidationError("Username ini sudah digunakan. Pilih username lain.")
        return val

    def clean_email(self):
        val = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=val).exists():
            raise forms.ValidationError("Email ini sudah terdaftar. Silakan masuk dengan akun Anda.")
        return val

    def clean_npm(self):
        val = self.cleaned_data["npm"].strip()
        if User.objects.filter(npm=val).exists():
            raise forms.ValidationError("NPM/NIP ini sudah terdaftar pada akun lain.")
        return val

    def clean(self):
        cleaned = super().clean()
        account_type = cleaned.get("account_type") or User.Role.MAHASISWA
        pw1 = cleaned.get("password1")
        pw2 = cleaned.get("password2")

        if pw1 and pw2 and pw1 != pw2:
            self.add_error("password2", "Konfirmasi kata sandi tidak sama.")
        elif pw1:
            validate_password(pw1)

        if account_type == User.Role.ASISTEN_DOSEN:
            code = (cleaned.get("invite_code") or "").strip().upper()
            if not code:
                self.add_error(
                    "invite_code",
                    "Kode verifikasi asisten dosen wajib diisi agar peran dapat diverifikasi.",
                )
            else:
                cls = CourseClass.objects.filter(assistant_invite_code__iexact=code).first()
                if cls is None:
                    self.add_error(
                        "invite_code",
                        "Kode verifikasi asisten tidak valid. Minta kode resmi dari Admin atau Dosen pengampu.",
                    )
                else:
                    self.matched_assistant_class = cls
        else:
            join_code = (cleaned.get("class_code") or "").strip().upper()
            if join_code:
                cls = CourseClass.objects.filter(join_code__iexact=join_code).first()
                if cls is None:
                    self.add_error(
                        "class_code",
                        "Kode kelas tidak ditemukan. Periksa kembali atau kosongkan untuk gabung nanti.",
                    )
                else:
                    self.matched_student_class = cls

        return cleaned

    @transaction.atomic
    def save(self) -> User:
        account_type = self.cleaned_data["account_type"]
        # Security invariant: Asisten Dosen role is ONLY granted if matched_assistant_class is verified
        assigned_role = (
            User.Role.ASISTEN_DOSEN
            if (account_type == User.Role.ASISTEN_DOSEN and self.matched_assistant_class is not None)
            else User.Role.MAHASISWA
        )

        parts = self.cleaned_data["full_name"].strip().split()
        first_name = parts[0]
        last_name = " ".join(parts[1:]) if len(parts) > 1 else ""

        user = User(
            username=self.cleaned_data["username"],
            email=self.cleaned_data["email"],
            first_name=first_name,
            last_name=last_name,
            npm=self.cleaned_data["npm"],
            program_studi=self.cleaned_data["program_studi"],
            fakultas="Fakultas Ilmu Komputer",
            role=assigned_role,
            is_staff=False,
            is_superuser=False,
        )
        user.set_password(self.cleaned_data["password1"])
        user.save()

        if assigned_role == User.Role.ASISTEN_DOSEN and self.matched_assistant_class is not None:
            self.matched_assistant_class.assistants.add(user)
        elif assigned_role == User.Role.MAHASISWA and self.matched_student_class is not None:
            self.matched_student_class.students.add(user)

        return user


class JoinClassForm(forms.Form):
    """Join a class by entering its student join_code or assistant_invite_code."""

    code = forms.CharField(
        label="Kode Kelas",
        max_length=32,
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Contoh: DDP1A-2026…",
                "spellcheck": "false",
            }
        ),
    )


class ProfileUpdateForm(forms.ModelForm):
    """
    User profile edit form with strict field allowlist.
    Role, NPM, and staff flags are immutable here to prevent mass-assignment escalation.
    """

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "program_studi", "bio"]
        labels = {
            "first_name": "Nama Depan",
            "last_name": "Nama Belakang",
            "email": "Email",
            "program_studi": "Program Studi",
            "bio": "Catatan Profil",
        }
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "spellcheck": "false"}),
            "program_studi": forms.TextInput(attrs={"class": "form-control"}),
            "bio": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Tulis informasi singkat (opsional)…",
                }
            ),
        }


class StyledPasswordChangeForm(PasswordChangeForm):
    """Password change form with Indonesian labels and CS UI styling."""

    old_password = forms.CharField(
        label="Kata Sandi Saat Ini",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "current-password",
                "placeholder": "Masukkan kata sandi saat ini…",
            }
        ),
    )
    new_password1 = forms.CharField(
        label="Kata Sandi Baru",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
                "placeholder": "Minimal 8 karakter…",
            }
        ),
    )
    new_password2 = forms.CharField(
        label="Konfirmasi Kata Sandi Baru",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
                "placeholder": "Ulangi kata sandi baru…",
            }
        ),
    )


class StyledPasswordResetForm(PasswordResetForm):
    """Forgot-password email request form with CS UI styling."""

    email = forms.EmailField(
        label="Alamat Email Terdaftar",
        max_length=254,
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "autocomplete": "email",
                "placeholder": "Contoh: gama.lingga@ui.ac.id…",
                "spellcheck": "false",
            }
        ),
    )


class StyledSetPasswordForm(SetPasswordForm):
    """New password confirmation form after clicking a valid reset link."""

    new_password1 = forms.CharField(
        label="Kata Sandi Baru",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
                "placeholder": "Minimal 8 karakter…",
            }
        ),
    )
    new_password2 = forms.CharField(
        label="Konfirmasi Kata Sandi Baru",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
                "placeholder": "Ulangi kata sandi baru…",
            }
        ),
    )
