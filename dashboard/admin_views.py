"""Integrated Admin Panel views inside SiRekap (replaces needing Django Admin)."""

from django.contrib import messages
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required
from accounts.models import User
from grades.models import Assessment, CourseClass, Grade, GradeHistory

from .admin_forms import AdminCourseClassForm, AdminUserCreateForm, AdminUserEditForm
from .excel_service import export_class_grades_xlsx


@admin_required
def admin_overview_view(request):
    """Unified system overview for SiRekap Administrators."""
    total_students = User.objects.filter(role=User.Role.MAHASISWA, is_staff=False).count()
    total_assistants = User.objects.filter(role=User.Role.ASISTEN_DOSEN, is_staff=False).count()
    total_admins = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).count()
    total_classes = CourseClass.objects.count()
    total_assessments = Assessment.objects.count()
    total_grades = Grade.objects.count()

    classes = (
        CourseClass.objects.all()
        .annotate(
            student_count=Count("students", distinct=True),
            assistant_count=Count("assistants", distinct=True),
            assessment_count=Count("assessments", distinct=True),
            avg_score=Avg("assessments__grades__score"),
        )
        .order_by("code", "class_name")
    )

    recent_history = GradeHistory.objects.select_related(
        "grade__student",
        "grade__assessment__course_class",
        "changed_by",
    ).order_by("-changed_at")[:12]

    return render(
        request,
        "dashboard/admin_overview.html",
        {
            "metrics": {
                "total_students": total_students,
                "total_assistants": total_assistants,
                "total_admins": total_admins,
                "total_users": User.objects.count(),
                "total_classes": total_classes,
                "total_assessments": total_assessments,
                "total_grades": total_grades,
            },
            "classes": classes,
            "recent_history": recent_history,
        },
    )


@admin_required
def admin_users_view(request):
    """List, search, and filter all users inside the SiRekap Admin Panel."""
    query = request.GET.get("q", "").strip()
    role_filter = request.GET.get("role", "").strip()
    status_filter = request.GET.get("status", "").strip()

    users_qs = User.objects.all().order_by("-is_staff", "role", "first_name", "username")

    if query:
        users_qs = users_qs.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(npm__icontains=query)
            | Q(sso_username__icontains=query)
            | Q(email__icontains=query)
        )

    if role_filter == "admin":
        users_qs = users_qs.filter(Q(is_staff=True) | Q(is_superuser=True))
    elif role_filter in {User.Role.MAHASISWA, User.Role.ASISTEN_DOSEN}:
        users_qs = users_qs.filter(role=role_filter, is_staff=False, is_superuser=False)

    if status_filter == "active":
        users_qs = users_qs.filter(is_active=True)
    elif status_filter == "inactive":
        users_qs = users_qs.filter(is_active=False)

    return render(
        request,
        "dashboard/admin_users.html",
        {
            "users_list": users_qs,
            "query": query,
            "role_filter": role_filter,
            "status_filter": status_filter,
        },
    )


@admin_required
def admin_user_create_view(request):
    """Create a new user account directly from the SiRekap Admin Panel."""
    form = AdminUserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        created_user = form.save()
        messages.success(
            request,
            f"Pengguna '{created_user.display_name}' ({created_user.role_label}) berhasil ditambahkan.",
        )
        return redirect("dashboard:admin_users")

    return render(
        request,
        "dashboard/admin_user_form.html",
        {"form": form, "is_edit": False},
    )


@admin_required
def admin_user_edit_view(request, user_id: int):
    """Edit user details, academic role, active state, or reset password."""
    target = get_object_or_404(User, pk=user_id)
    form = AdminUserEditForm(request.POST or None, instance=target)

    if request.method == "POST" and form.is_valid():
        # Guard against admin locking themselves out
        if target.pk == request.user.pk:
            if not form.cleaned_data.get("is_active", True):
                form.add_error("is_active", "Anda tidak dapat menonaktifkan akun Anda sendiri.")
            elif not form.cleaned_data.get("is_staff", True) and not target.is_superuser:
                form.add_error("is_staff", "Anda tidak dapat mencabut akses Panel Admin milik Anda sendiri.")

        if not form.errors:
            saved = form.save()
            messages.success(request, f"Data pengguna '{saved.display_name}' telah diperbarui.")
            return redirect("dashboard:admin_users")

    return render(
        request,
        "dashboard/admin_user_form.html",
        {"form": form, "target_user": target, "is_edit": True},
    )


@admin_required
@require_POST
def admin_user_delete_view(request, user_id: int):
    """Delete a user account (self-deletion strictly blocked)."""
    target = get_object_or_404(User, pk=user_id)
    if target.pk == request.user.pk:
        messages.error(request, "Akun yang sedang Anda gunakan tidak dapat dihapus.")
        return redirect("dashboard:admin_users")

    name = target.display_name
    target.delete()
    messages.warning(request, f"Pengguna '{name}' telah dihapus dari sistem.")
    return redirect("dashboard:admin_users")


@admin_required
def admin_classes_view(request):
    """List and search all course classes with assistant/student counts."""
    query = request.GET.get("q", "").strip()
    classes_qs = (
        CourseClass.objects.all()
        .prefetch_related("assistants")
        .annotate(
            student_count=Count("students", distinct=True),
            assessment_count=Count("assessments", distinct=True),
            avg_score=Avg("assessments__grades__score"),
        )
        .order_by("code", "class_name")
    )
    if query:
        classes_qs = classes_qs.filter(
            Q(code__icontains=query)
            | Q(name__icontains=query)
            | Q(class_name__icontains=query)
            | Q(lecturer__icontains=query)
        )

    return render(
        request,
        "dashboard/admin_classes.html",
        {"classes": classes_qs, "query": query},
    )


@admin_required
def admin_class_create_view(request):
    """Create a CourseClass and assign Asisten Dosen & Mahasiswa."""
    form = AdminCourseClassForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        cls = form.save()
        messages.success(
            request,
            f"Kelas '{cls.class_name} — {cls.name}' berhasil dibuat.",
        )
        return redirect("dashboard:admin_classes")

    return render(
        request,
        "dashboard/admin_class_form.html",
        {"form": form, "is_edit": False},
    )


@admin_required
def admin_class_edit_view(request, class_id: int):
    """Edit a CourseClass and update its assigned Asisten Dosen & Mahasiswa."""
    course_class = get_object_or_404(CourseClass, pk=class_id)
    form = AdminCourseClassForm(request.POST or None, instance=course_class)
    if request.method == "POST" and form.is_valid():
        cls = form.save()
        messages.success(
            request,
            f"Pengaturan kelas '{cls.class_name}' dan daftar peserta berhasil disimpan.",
        )
        return redirect("dashboard:admin_classes")

    return render(
        request,
        "dashboard/admin_class_form.html",
        {"form": form, "course_class": course_class, "is_edit": True},
    )


@admin_required
@require_POST
def admin_class_delete_view(request, class_id: int):
    """Delete a CourseClass along with its assessments and grades."""
    course_class = get_object_or_404(CourseClass, pk=class_id)
    label = course_class.full_label
    course_class.delete()
    messages.warning(request, f"Kelas '{label}' telah dihapus.")
    return redirect("dashboard:admin_classes")


@admin_required
def admin_grades_monitor_view(request):
    """Monitor all grades across all classes and audit trail inside SiRekap Admin Panel."""
    query = request.GET.get("q", "").strip()
    class_id = request.GET.get("course_class", "").strip()
    comp_type = request.GET.get("type", "").strip()

    grades_qs = Grade.objects.select_related(
        "student",
        "assessment__course_class",
        "updated_by",
    ).order_by("-updated_at")

    if query:
        grades_qs = grades_qs.filter(
            Q(student__first_name__icontains=query)
            | Q(student__last_name__icontains=query)
            | Q(student__npm__icontains=query)
            | Q(assessment__title__icontains=query)
        )
    if class_id.isdigit():
        grades_qs = grades_qs.filter(assessment__course_class_id=int(class_id))
    if comp_type in dict(Assessment.AssessmentType.choices):
        grades_qs = grades_qs.filter(assessment__assessment_type=comp_type)

    summary = grades_qs.aggregate(
        avg_score=Avg("score"),
        total_count=Count("id"),
    )

    return render(
        request,
        "dashboard/admin_grades.html",
        {
            "grades": grades_qs[:150],
            "all_classes": CourseClass.objects.all().order_by("code", "class_name"),
            "assessment_types": Assessment.AssessmentType.choices,
            "query": query,
            "selected_class_id": class_id,
            "selected_type": comp_type,
            "summary": summary,
        },
    )


@admin_required
def admin_export_class_excel_view(request, class_id: int):
    """Allow Admin to export any class recap to Excel directly from Admin Panel."""
    course_class = get_object_or_404(CourseClass, pk=class_id)
    buffer = export_class_grades_xlsx(course_class)
    filename = f"SiRekap_Rekap_{slugify(course_class.class_name)}.xlsx"
    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
