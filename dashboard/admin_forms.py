"""Forms for the integrated SiRekap Admin Panel (Users, Roles, Classes & Assignments)."""

from django import forms
from django.contrib.auth.password_validation import validate_password

from accounts.models import User
from grades.models import CourseClass


class AdminUserCreateForm(forms.ModelForm):
    """Create a new Mahasiswa, Asisten Dosen, or Admin account from inside SiRekap."""

    password = forms.CharField(
        label="Kata Sandi Awal",
        min_length=6,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Minimal 6 karakter…",
                "autocomplete": "new-password",
            }
        ),
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "npm",
            "sso_username",
            "role",
            "is_staff",
            "is_sso_linked",
            "is_active",
            "fakultas",
            "program_studi",
            "angkatan",
        ]
        labels = {
            "username": "Username Login",
            "first_name": "Nama Depan",
            "last_name": "Nama Belakang",
            "email": "Email UI",
            "npm": "NPM / NIP",
            "sso_username": "Username SSO UI",
            "role": "Peran Akademik",
            "is_staff": "Berikan Akses Panel Admin",
            "is_sso_linked": "Tandai Terhubung SSO UI",
            "is_active": "Akun Aktif",
            "fakultas": "Fakultas",
            "program_studi": "Program Studi",
            "angkatan": "Angkatan",
        }
        widgets = {
            "username": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: dewi.kartika…", "spellcheck": "false"}
            ),
            "first_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Nama depan…"}),
            "last_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Nama belakang…"}),
            "email": forms.EmailInput(
                attrs={"class": "form-control", "placeholder": "nama@ui.ac.id…", "spellcheck": "false"}
            ),
            "npm": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: 2606887784…", "inputmode": "numeric"}
            ),
            "sso_username": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: dewi.kartika…", "spellcheck": "false"}
            ),
            "role": forms.Select(attrs={"class": "form-select"}),
            "is_staff": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_sso_linked": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "fakultas": forms.TextInput(attrs={"class": "form-control"}),
            "program_studi": forms.TextInput(attrs={"class": "form-control"}),
            "angkatan": forms.NumberInput(attrs={"class": "form-control", "placeholder": "2026"}),
        }

    def clean_npm(self):
        val = (self.cleaned_data.get("npm") or "").strip()
        return val or None

    def clean_sso_username(self):
        val = (self.cleaned_data.get("sso_username") or "").strip().lower()
        return val or None

    def clean_password(self):
        pw = self.cleaned_data["password"]
        validate_password(pw)
        return pw

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class AdminUserEditForm(forms.ModelForm):
    """Edit existing user metadata, role, status, and optional password reset."""

    new_password = forms.CharField(
        label="Reset Kata Sandi (Opsional)",
        required=False,
        min_length=6,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Biarkan kosong jika tidak ingin mengubah kata sandi…",
                "autocomplete": "new-password",
            }
        ),
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "npm",
            "sso_username",
            "role",
            "is_staff",
            "is_sso_linked",
            "is_active",
            "fakultas",
            "program_studi",
            "angkatan",
        ]
        labels = AdminUserCreateForm.Meta.labels
        widgets = AdminUserCreateForm.Meta.widgets

    def clean_npm(self):
        val = (self.cleaned_data.get("npm") or "").strip()
        return val or None

    def clean_sso_username(self):
        val = (self.cleaned_data.get("sso_username") or "").strip().lower()
        return val or None

    def clean_new_password(self):
        pw = (self.cleaned_data.get("new_password") or "").strip()
        if pw:
            validate_password(pw, user=self.instance)
        return pw

    def save(self, commit=True):
        user = super().save(commit=False)
        pw = self.cleaned_data.get("new_password")
        if pw:
            user.set_password(pw)
        if commit:
            user.save()
        return user


class AdminCourseClassForm(forms.ModelForm):
    """Create or edit a CourseClass and assign Asisten Dosen & enrolled Mahasiswa."""

    assistants = forms.ModelMultipleChoiceField(
        label="Asisten Dosen Pengampu",
        queryset=User.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
    )
    students = forms.ModelMultipleChoiceField(
        label="Mahasiswa Terdaftar",
        queryset=User.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
    )

    class Meta:
        model = CourseClass
        fields = [
            "code",
            "name",
            "class_name",
            "semester",
            "lecturer",
            "join_code",
            "assistant_invite_code",
            "description",
            "assistants",
            "students",
        ]
        labels = {
            "code": "Kode Mata Kuliah",
            "name": "Nama Mata Kuliah",
            "class_name": "Nama Kelas",
            "semester": "Semester",
            "lecturer": "Dosen Pengampu",
            "join_code": "Kode Gabung Mahasiswa",
            "assistant_invite_code": "Kode Undangan Asisten Dosen",
            "description": "Deskripsi Singkat",
        }
        widgets = {
            "code": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: CSGE601020…", "spellcheck": "false"}
            ),
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: Dasar-Dasar Pemrograman 1…"}
            ),
            "class_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: DDP1 A…"}
            ),
            "semester": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: Gasal 2026/2027…"}
            ),
            "lecturer": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Contoh: Dr. Rahmat Hidayat, M.Kom.…"}
            ),
            "join_code": forms.TextInput(
                attrs={"class": "form-control sr-mono", "placeholder": "Kosongkan untuk generate otomatis…", "spellcheck": "false"}
            ),
            "assistant_invite_code": forms.TextInput(
                attrs={"class": "form-control sr-mono", "placeholder": "Kosongkan untuk generate otomatis…", "spellcheck": "false"}
            ),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 3, "placeholder": "Ringkasan materi kelas (opsional)…"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assistants"].queryset = User.objects.filter(
            role=User.Role.ASISTEN_DOSEN,
            is_active=True,
        ).order_by("first_name", "username")
        self.fields["students"].queryset = User.objects.filter(
            is_active=True,
            is_superuser=False,
        ).order_by("npm", "first_name", "username")

    def clean(self):
        cleaned = super().clean()
        assistants = set(cleaned.get("assistants") or [])
        students = set(cleaned.get("students") or [])
        overlap = assistants & students
        if overlap:
            names = ", ".join(u.display_name for u in overlap)
            raise forms.ValidationError(
                f"Pengguna tidak boleh menjadi Asisten Dosen sekaligus Mahasiswa pada kelas yang sama ({names})."
            )
        return cleaned
