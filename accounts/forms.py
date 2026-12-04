"""Forms for login (username/email), registration, Google demo login, and safe profile edits."""

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator

from .models import User, npm_validator

username_validator = RegexValidator(
    regex=r"^[a-zA-Z0-9._-]{3,40}$",
    message="Username hanya boleh berisi huruf, angka, titik (.), garis bawah (_), atau tanda hubung (-) (3–40 karakter).",
)


class LoginForm(forms.Form):
    """Clean login form supporting either username or email."""

    identifier = forms.CharField(
        label="Username atau Email",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "nama@ui.ac.id atau username…",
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

            user = authenticate(self.request, username=username_to_auth, password=password)
            if user is None:
                raise forms.ValidationError(
                    "Username/email atau kata sandi tidak cocok. Periksa kembali lalu coba lagi."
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
    """Self-registration form for Mahasiswa accounts (server strictly enforces Role.MAHASISWA)."""

    PROGRAM_CHOICES = [
        ("Ilmu Komputer", "Ilmu Komputer"),
        ("Sistem Informasi", "Sistem Informasi"),
        ("Ilmu Komputer (KKI)", "Ilmu Komputer (KKI)"),
    ]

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
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "nama@ui.ac.id atau gmail.com…",
                "autocomplete": "email",
                "spellcheck": "false",
            }
        ),
    )
    npm = forms.CharField(
        label="NPM (Opsional)",
        max_length=20,
        required=False,
        validators=[npm_validator],
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: 2606887784…",
                "inputmode": "numeric",
            }
        ),
    )
    program_studi = forms.ChoiceField(
        label="Program Studi",
        choices=PROGRAM_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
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
        val = (self.cleaned_data.get("npm") or "").strip()
        if not val:
            return None
        if User.objects.filter(npm=val).exists():
            raise forms.ValidationError("NPM ini sudah terdaftar pada akun lain.")
        return val

    def clean(self):
        cleaned = super().clean()
        pw1 = cleaned.get("password1")
        pw2 = cleaned.get("password2")
        if pw1 and pw2 and pw1 != pw2:
            self.add_error("password2", "Konfirmasi kata sandi tidak sama.")
        elif pw1:
            validate_password(pw1)
        return cleaned

    def save(self) -> User:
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
            role=User.Role.MAHASISWA,
            is_staff=False,
            is_superuser=False,
        )
        user.set_password(self.cleaned_data["password1"])
        user.save()
        return user


class GoogleDemoLoginForm(forms.Form):
    """Local Google Sign-In demo form (active only when Google OAuth keys are unset)."""

    email = forms.EmailField(
        label="Email Akun Google",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "nama@gmail.com atau nama@ui.ac.id…",
                "autocomplete": "email",
                "spellcheck": "false",
            }
        ),
    )
    full_name = forms.CharField(
        label="Nama Lengkap (untuk akun baru)",
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Opsional jika email sudah terdaftar…",
            }
        ),
    )


class MockSSOLoginForm(forms.Form):
    """Retained for optional SSO UI compatibility."""

    sso_username = forms.CharField(
        label="Username SSO UI",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: gama.lingga…",
                "autocomplete": "username",
                "spellcheck": "false",
            }
        ),
    )


class ProfileUpdateForm(forms.ModelForm):
    """
    User profile edit form with strict field allowlist.
    Role, NPM, SSO/Google ID, and staff flags are immutable here to prevent
    mass-assignment privilege escalation.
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
