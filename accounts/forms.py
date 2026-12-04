"""Forms for authentication, SSO UI simulation, and safe user profile updates."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import User


class LoginForm(AuthenticationForm):
    """Bootstrap-styled standard Django login form."""

    username = forms.CharField(
        label="Username / Akun SiRekap",
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": "Masukkan username (mis. gamalinggaa)",
                "autocomplete": "username",
            }
        ),
    )
    password = forms.CharField(
        label="Kata Sandi",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": "Masukkan kata sandi",
                "autocomplete": "current-password",
            }
        ),
    )


class MockSSOLoginForm(forms.Form):
    """Form for local/demo SSO UI CAS simulation portal."""

    sso_username = forms.CharField(
        label="Username SSO UI",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-lg",
                "placeholder": "Contoh: gama.lingga atau asdos.ddp1a",
                "autocomplete": "username",
            }
        ),
    )


class ProfileUpdateForm(forms.ModelForm):
    """
    User profile edit form with strict field allowlist.
    Role, NPM, SSO username, and staff flags are intentionally immutable here
    to prevent mass-assignment privilege escalation.
    """

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "program_studi", "bio"]
        labels = {
            "first_name": "Nama Depan",
            "last_name": "Nama Belakang",
            "email": "Email UI",
            "program_studi": "Program Studi",
            "bio": "Catatan Profil",
        }
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "program_studi": forms.TextInput(attrs={"class": "form-control"}),
            "bio": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Tulis informasi singkat (opsional)",
                }
            ),
        }
