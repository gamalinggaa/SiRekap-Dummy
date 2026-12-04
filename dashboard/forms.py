"""Forms for Target Grade Planner and Excel Grade Import."""

from decimal import Decimal

from django import forms

from grades.models import Assessment, CourseClass


class TargetPlannerForm(forms.Form):
    """Student target grade planning form."""

    MODE_CHOICES = [
        ("average", "Berdasarkan Rata-Rata Komponen"),
        ("weighted", "Berdasarkan Bobot Nilai Akhir (%)"),
    ]
    SCOPE_CHOICES = [
        ("ALL", "Semua Komponen (Kuis, UTS, UAS, Tugas)"),
        (Assessment.AssessmentType.KUIS, "Khusus Nilai Kuis"),
    ]

    course_class = forms.ModelChoiceField(
        label="Mata Kuliah & Kelas",
        queryset=CourseClass.objects.none(),
        widget=forms.Select(attrs={"class": "form-select", "data-auto-submit": "true"}),
    )
    target_score = forms.DecimalField(
        label="Target Nilai Akhir (0–100)",
        initial=Decimal("85.00"),
        min_value=Decimal("0.00"),
        max_value=Decimal("100.00"),
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control sr-num fw-semibold",
                "min": "0",
                "max": "100",
                "step": "0.5",
            }
        ),
    )
    upcoming_count = forms.IntegerField(
        label="Komponen Tersisa",
        initial=2,
        min_value=1,
        max_value=20,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control sr-num text-center fw-semibold",
                "min": "1",
                "max": "20",
            }
        ),
    )
    calculation_mode = forms.ChoiceField(
        label="Metode Perhitungan",
        choices=MODE_CHOICES,
        initial="average",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    component_scope = forms.ChoiceField(
        label="Cakupan Nilai",
        choices=SCOPE_CHOICES,
        initial="ALL",
        widget=forms.Select(attrs={"class": "form-select", "data-auto-submit": "true"}),
    )

    def __init__(self, *args, student=None, **kwargs):
        super().__init__(*args, **kwargs)
        if student is not None:
            qs = student.enrolled_classes.all().order_by("code", "class_name")
            self.fields["course_class"].queryset = qs
            if qs.exists() and not self.is_bound:
                self.fields["course_class"].initial = qs.first()


class ExcelImportForm(forms.Form):
    """Asisten Dosen form for uploading student grades via .xlsx file."""

    assessment = forms.ModelChoiceField(
        label="Pilih Kuis / Komponen Penilaian Tujuan",
        queryset=Assessment.objects.none(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    excel_file = forms.FileField(
        label="File Excel (.xlsx)",
        help_text="Maksimal 5 MB. Gunakan template resmi SiRekap (kolom wajib: NPM dan Nilai).",
        widget=forms.ClearableFileInput(
            attrs={
                "class": "form-control",
                "accept": ".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            }
        ),
    )

    def __init__(self, *args, assistant=None, **kwargs):
        super().__init__(*args, **kwargs)
        if assistant is not None:
            self.fields["assessment"].queryset = (
                Assessment.objects.filter(course_class__assistants=assistant)
                .select_related("course_class")
                .order_by("course_class__class_name", "date", "title")
            )

    def clean_excel_file(self):
        uploaded = self.cleaned_data["excel_file"]
        if not uploaded.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Hanya file berformat .xlsx yang diperbolehkan.")
        if uploaded.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Ukuran file melebihi batas maksimum 5 MB.")
        return uploaded
