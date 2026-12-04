"""Role-based Dashboards, Statistics, Target Grade Planner, and Excel Import/Export views."""

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils.text import slugify

from accounts.decorators import asisten_required, mahasiswa_required
from grades.models import CourseClass
from grades.services import (
    get_assistant_assessment_or_403,
    get_assistant_class_or_403,
)

from .excel_service import (
    export_class_grades_xlsx,
    export_student_grades_xlsx,
    generate_import_template_xlsx,
    import_grades_from_xlsx,
)
from .forms import ExcelImportForm, TargetPlannerForm
from .services import (
    calculate_target_grade_plan,
    compute_assistant_dashboard_data,
    compute_student_dashboard_data,
)


@login_required
def home_redirect_view(request):
    """Automatically direct authenticated users to their role-specific (or active mode) dashboard."""
    if request.user.is_admin_panel:
        return redirect("dashboard:admin_overview")
    if request.user.is_dual_role:
        if request.session.get("active_mode") == "student":
            return redirect("dashboard:student")
        return redirect("dashboard:assistant")
    if request.user.is_asisten_dosen:
        return redirect("dashboard:assistant")
    return redirect("dashboard:student")


@mahasiswa_required
def student_dashboard_view(request):
    """Student dashboard with KPI cards, Chart.js stats, semester filter, recent grades & quick tools."""
    selected_semester = request.GET.get("semester", "").strip() or None
    selected_class_raw = request.GET.get("course_class", "").strip()
    selected_class_id = int(selected_class_raw) if selected_class_raw.isdigit() else None

    # Validate selected_class_id belongs to student's enrolled classes
    if selected_class_id and not request.user.enrolled_classes.filter(pk=selected_class_id).exists():
        selected_class_id = None

    if request.user.is_dual_role:
        request.session["active_mode"] = "student"

    data = compute_student_dashboard_data(
        request.user,
        selected_class_id=selected_class_id,
        selected_semester=selected_semester,
    )
    return render(request, "dashboard/student_dashboard.html", data)


@asisten_required
def assistant_dashboard_view(request):
    """Asisten Dosen dashboard with class stats, semester filter, Chart.js analytics & management actions."""
    selected_semester = request.GET.get("semester", "").strip() or None
    selected_class_raw = request.GET.get("course_class", "").strip()
    selected_class_id = int(selected_class_raw) if selected_class_raw.isdigit() else None

    if selected_class_id and not request.user.assisted_classes.filter(pk=selected_class_id).exists():
        selected_class_id = None

    if request.user.is_dual_role:
        request.session["active_mode"] = "assistant"

    data = compute_assistant_dashboard_data(
        request.user,
        selected_class_id=selected_class_id,
        selected_semester=selected_semester,
    )
    return render(request, "dashboard/assistant_dashboard.html", data)


@mahasiswa_required
def target_planner_view(request):
    """Perencanaan dan Target Nilai untuk mahasiswa."""
    student = request.user
    enrolled_classes = student.enrolled_classes.all().order_by("code", "class_name")
    form = TargetPlannerForm(request.GET or None, student=student)

    plan = None
    if enrolled_classes.exists():
        if form.is_bound and form.is_valid():
            plan = calculate_target_grade_plan(
                student=student,
                course_class=form.cleaned_data["course_class"],
                target_score=form.cleaned_data["target_score"],
                upcoming_count=form.cleaned_data["upcoming_count"],
                calculation_mode=form.cleaned_data["calculation_mode"],
                component_scope=form.cleaned_data["component_scope"],
            )
        elif not form.is_bound:
            plan = calculate_target_grade_plan(
                student=student,
                course_class=enrolled_classes.first(),
                target_score=Decimal("85.00"),
                upcoming_count=2,
                calculation_mode="average",
                component_scope="ALL",
            )

    return render(
        request,
        "dashboard/target_planner.html",
        {
            "form": form,
            "plan": plan,
            "has_classes": enrolled_classes.exists(),
        },
    )


@mahasiswa_required
def export_student_excel_view(request):
    """Download personal Excel (.xlsx) grade recap strictly for request.user, honoring semester & class filters."""
    class_id_raw = request.GET.get("course_class", "").strip()
    semester_raw = request.GET.get("semester", "").strip() or None
    course_class = None
    if class_id_raw.isdigit():
        course_class = CourseClass.objects.filter(
            pk=int(class_id_raw),
            students=request.user,
        ).first()
    if semester_raw and not request.user.enrolled_classes.filter(semester=semester_raw).exists():
        semester_raw = None

    buffer = export_student_grades_xlsx(
        request.user,
        course_class=course_class,
        semester=semester_raw,
    )
    identifier = slugify(request.user.npm or request.user.username)
    parts = [identifier]
    if semester_raw:
        parts.append(slugify(semester_raw))
    if course_class:
        parts.append(slugify(course_class.class_name))
    filename = f"SiRekap_Nilai_{'_'.join(parts)}.xlsx"

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@asisten_required
def export_class_excel_view(request, class_id: int):
    """Download complete class grade matrix (.xlsx) for an assigned Asisten Dosen."""
    course_class = get_assistant_class_or_403(request.user, class_id)
    buffer = export_class_grades_xlsx(course_class)
    filename = f"SiRekap_Rekap_{slugify(course_class.class_name)}.xlsx"

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@asisten_required
def download_import_template_view(request, class_id: int):
    """Download pre-populated .xlsx grade import template for an assigned class."""
    course_class = get_assistant_class_or_403(request.user, class_id)
    assessment = None
    assessment_id_raw = request.GET.get("assessment", "").strip()
    if assessment_id_raw.isdigit():
        assessment = course_class.assessments.filter(pk=int(assessment_id_raw)).first()

    buffer = generate_import_template_xlsx(course_class, assessment=assessment)
    filename = f"Template_Nilai_{slugify(course_class.class_name)}.xlsx"

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@asisten_required
def import_grades_excel_view(request):
    """Upload and import student grades from an Excel (.xlsx) workbook."""
    initial = {}
    preselected_assessment = request.GET.get("assessment", "").strip()
    if preselected_assessment.isdigit():
        initial["assessment"] = int(preselected_assessment)

    form = ExcelImportForm(
        request.POST or None,
        request.FILES or None,
        assistant=request.user,
        initial=initial,
    )
    import_result = None
    target_assessment = None

    if request.method == "POST" and form.is_valid():
        chosen = form.cleaned_data["assessment"]
        # Re-verify strict class ownership server-side
        target_assessment = get_assistant_assessment_or_403(request.user, chosen.id)
        try:
            import_result = import_grades_from_xlsx(
                uploaded_file=form.cleaned_data["excel_file"],
                assessment=target_assessment,
                actor=request.user,
            )
            if import_result.errors:
                messages.warning(
                    request,
                    f"Impor selesai dengan peringatan: {import_result.success_total} berhasil, "
                    f"{import_result.skipped_count} dilewati, {len(import_result.errors)} gagal.",
                )
            else:
                pending_part = (
                    f", serta {import_result.pending_count} nilai pra-registrasi (roster SATU UI / SLCM)"
                    if import_result.pending_count
                    else ""
                )
                messages.success(
                    request,
                    f"Impor nilai berhasil! {import_result.created_count} nilai baru ditambahkan, "
                    f"{import_result.updated_count} nilai diperbarui{pending_part} untuk '{target_assessment.title}'.",
                )
        except ValidationError as exc:
            msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
            form.add_error("excel_file", msg)

    assigned_classes = request.user.assisted_classes.all().order_by("code", "class_name")

    return render(
        request,
        "dashboard/excel_import.html",
        {
            "form": form,
            "import_result": import_result,
            "target_assessment": target_assessment,
            "assigned_classes": assigned_classes,
        },
    )
