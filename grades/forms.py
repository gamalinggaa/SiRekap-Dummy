"""Forms for managing assessments (Quiz/UTS/UAS), editing grades, and searching records."""

from decimal import Decimal

from django import forms

from .models import Assessment, CourseClass, Grade
from .services import normalize_npm


class AssessmentForm(forms.ModelForm):
    """Create or edit a Quiz / UTS / UAS / Tugas component."""

    class Meta:
        model = Assessment
        fields = [
            "title",
            "assessment_type",
            "date",
            "weight",
            "is_published",
            "description",
        ]
        labels = {
            "title": "Judul Kuis / Ujian",
            "assessment_type": "Jenis Komponen Penilaian",
            "date": "Tanggal Pelaksanaan",
            "weight": "Bobot Penilaian (%)",
            "is_published": "Tampilkan nilai ke mahasiswa",
            "description": "Topik / Keterangan",
        }
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Contoh: Kuis 3 — Perulangan & Fungsi",
                }
            ),
            "assessment_type": forms.Select(attrs={"class": "form-select"}),
            "date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"},
                format="%Y-%m-%d",
            ),
            "weight": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0",
                    "max": "100",
                    "step": "0.5",
                }
            ),
            "is_published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Materi yang diujikan atau catatan tambahan (opsional)",
                }
            ),
        }

    def __init__(self, *args, course_class: CourseClass | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.course_class = course_class or getattr(self.instance, "course_class", None)

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if self.course_class:
            qs = Assessment.objects.filter(
                course_class=self.course_class,
                title__iexact=title,
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    f"Komponen dengan judul '{title}' sudah ada pada kelas ini."
                )
        return title


class GradeEditForm(forms.ModelForm):
    """Edit an individual grade with strict 0-100 validation and audit reason."""

    reason = forms.CharField(
        label="Alasan Pembaruan (opsional)",
        max_length=255,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: Koreksi ulang soal nomor 3",
            }
        ),
    )

    class Meta:
        model = Grade
        fields = ["score", "notes"]
        labels = {
            "score": "Nilai (0 - 100)",
            "notes": "Catatan untuk Mahasiswa",
        }
        widgets = {
            "score": forms.NumberInput(
                attrs={
                    "class": "form-control form-control-lg",
                    "min": "0",
                    "max": "100",
                    "step": "0.01",
                }
            ),
            "notes": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Catatan umpan balik singkat (opsional)",
                }
            ),
        }

    def clean_score(self):
        score = self.cleaned_data.get("score")
        if score is None:
            raise forms.ValidationError("Nilai wajib diisi.")
        if score < Decimal("0.00") or score > Decimal("100.00"):
            raise forms.ValidationError("Nilai harus berada dalam rentang 0 hingga 100.")
        return score.quantize(Decimal("0.01"))


class GradeSearchForm(forms.Form):
    """Search and filter grades for Asisten Dosen across their assigned classes."""

    q = forms.CharField(
        label="Cari Mahasiswa / NPM / Kuis",
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Nama, NPM, atau judul kuis...",
            }
        ),
    )
    course_class = forms.ModelChoiceField(
        label="Kelas",
        queryset=CourseClass.objects.none(),
        required=False,
        empty_label="Semua Kelas Saya",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    assessment_type = forms.ChoiceField(
        label="Jenis Komponen",
        choices=[("", "Semua Komponen")] + list(Assessment.AssessmentType.choices),
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, assistant=None, **kwargs):
        super().__init__(*args, **kwargs)
        if assistant is not None:
            self.fields["course_class"].queryset = assistant.assisted_classes.all().order_by(
                "code", "class_name"
            )


class RosterUploadForm(forms.Form):
    """Upload SATU UI / SLCM student list (.xlsx) to pre-enroll NPMs into a class."""

    excel_file = forms.FileField(
        label="File Excel Daftar Peserta (.xlsx)",
        help_text="Wajib memiliki kolom 'NPM' (kolom 'Nama' opsional). Maksimal 5 MB.",
        widget=forms.ClearableFileInput(
            attrs={
                "class": "form-control",
                "accept": ".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            }
        ),
    )

    def clean_excel_file(self):
        uploaded = self.cleaned_data["excel_file"]
        if not uploaded.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Hanya file berformat .xlsx yang diterima.")
        if uploaded.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Ukuran file maksimal 5 MB.")
        return uploaded


class RosterSingleAddForm(forms.Form):
    """Add a single student or kating NPM to a class pre-enrollment roster."""

    npm = forms.CharField(
        label="NPM Mahasiswa / Kating",
        max_length=20,
        widget=forms.TextInput(
            attrs={
                "class": "form-control sr-mono",
                "placeholder": "Contoh: 2406556677",
                "inputmode": "numeric",
            }
        ),
    )
    student_name = forms.CharField(
        label="Nama Lengkap (Opsional)",
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Nama sesuai SATU UI / SLCM",
            }
        ),
    )

    def clean_npm(self):
        return normalize_npm(self.cleaned_data.get("npm"))
