"""Views for Quiz/Exam management, Grade input/update, Search, and Audit History."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Avg, Count, Max, Min, Q
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import asisten_required, mahasiswa_required

from .forms import AssessmentForm, GradeEditForm, GradeSearchForm
from .models import Assessment, CourseClass, Grade, GradeHistory
from .services import (
    get_assistant_assessment_or_403,
    get_assistant_class_or_403,
    get_assistant_grade_or_403,
    upsert_grade,
)


@mahasiswa_required
def student_grades_view(request):
    """Display personal quiz & exam grade recap and history exclusively for request.user."""
    student = request.user
    enrolled_classes = student.enrolled_classes.all().order_by("code", "class_name")

    grades_qs = (
        Grade.objects.filter(
            student=student,
            assessment__is_published=True,
            assessment__course_class__in=enrolled_classes,
        )
        .select_related("assessment__course_class", "updated_by")
        .prefetch_related("history")
        .order_by("-assessment__date", "assessment__title")
    )

    selected_class_id = request.GET.get("course_class", "").strip()
    selected_type = request.GET.get("type", "").strip()
    query = request.GET.get("q", "").strip()

    if selected_class_id.isdigit():
        grades_qs = grades_qs.filter(assessment__course_class_id=int(selected_class_id))
    if selected_type in dict(Assessment.AssessmentType.choices):
        grades_qs = grades_qs.filter(assessment__assessment_type=selected_type)
    if query:
        grades_qs = grades_qs.filter(
            Q(assessment__title__icontains=query)
            | Q(assessment__course_class__name__icontains=query)
            | Q(assessment__course_class__class_name__icontains=query)
            | Q(notes__icontains=query)
        )

    summary = grades_qs.aggregate(
        avg_score=Avg("score"),
        max_score=Max("score"),
        min_score=Min("score"),
        total_count=Count("id"),
    )

    return render(
        request,
        "grades/student_grades.html",
        {
            "grades": grades_qs,
            "enrolled_classes": enrolled_classes,
            "assessment_types": Assessment.AssessmentType.choices,
            "selected_class_id": selected_class_id,
            "selected_type": selected_type,
            "query": query,
            "summary": summary,
        },
    )


@asisten_required
def assistant_class_list_view(request):
    """List only classes assigned to the logged-in Asisten Dosen."""
    classes = (
        request.user.assisted_classes.all()
        .annotate(
            student_count=Count("students", distinct=True),
            assessment_count=Count("assessments", distinct=True),
            avg_score=Avg("assessments__grades__score"),
        )
        .order_by("code", "class_name")
    )
    return render(request, "grades/assistant_classes.html", {"classes": classes})


@asisten_required
def class_detail_view(request, class_id: int):
    """Manage assessments and inspect student recaps inside one assigned class."""
    course_class = get_assistant_class_or_403(request.user, class_id)

    assessments = (
        course_class.assessments.all()
        .annotate(
            graded_count=Count("grades", distinct=True),
            avg_score=Avg("grades__score"),
            max_score=Max("grades__score"),
            min_score=Min("grades__score"),
        )
        .order_by("date", "id")
    )

    students = (
        course_class.students.all()
        .annotate(
            graded_count=Count(
                "grades",
                filter=Q(grades__assessment__course_class=course_class),
                distinct=True,
            ),
            avg_score=Avg(
                "grades__score",
                filter=Q(grades__assessment__course_class=course_class),
            ),
        )
        .order_by("npm", "first_name")
    )

    total_students = students.count()
    class_summary = Grade.objects.filter(assessment__course_class=course_class).aggregate(
        avg_score=Avg("score"),
        max_score=Max("score"),
        min_score=Min("score"),
        total_grades=Count("id"),
    )

    return render(
        request,
        "grades/class_detail.html",
        {
            "course_class": course_class,
            "assessments": assessments,
            "students": students,
            "total_students": total_students,
            "class_summary": class_summary,
        },
    )


@asisten_required
def assessment_create_view(request, class_id: int):
    """Create a new Quiz / UTS / UAS / Tugas inside an assigned class."""
    course_class = get_assistant_class_or_403(request.user, class_id)
    form = AssessmentForm(request.POST or None, course_class=course_class)
    if request.method == "POST" and form.is_valid():
        assessment = form.save(commit=False)
        assessment.course_class = course_class
        assessment.created_by = request.user
        assessment.save()
        messages.success(
            request,
            f"Komponen '{assessment.title}' berhasil ditambahkan ke kelas {course_class.class_name}.",
        )
        return redirect("grades:class_detail", class_id=course_class.id)

    return render(
        request,
        "grades/assessment_form.html",
        {
            "form": form,
            "course_class": course_class,
            "is_edit": False,
        },
    )


@asisten_required
def assessment_edit_view(request, assessment_id: int):
    """Update an existing Quiz / UTS / UAS / Tugas inside an assigned class."""
    assessment = get_assistant_assessment_or_403(request.user, assessment_id)
    form = AssessmentForm(
        request.POST or None,
        instance=assessment,
        course_class=assessment.course_class,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Komponen '{assessment.title}' berhasil diperbarui.")
        return redirect("grades:class_detail", class_id=assessment.course_class_id)

    return render(
        request,
        "grades/assessment_form.html",
        {
            "form": form,
            "course_class": assessment.course_class,
            "assessment": assessment,
            "is_edit": True,
        },
    )


@asisten_required
def assessment_delete_view(request, assessment_id: int):
    """Confirm and delete an assessment inside an assigned class."""
    assessment = get_assistant_assessment_or_403(request.user, assessment_id)
    class_id = assessment.course_class_id
    if request.method == "POST":
        title = assessment.title
        assessment.delete()
        messages.warning(request, f"Komponen '{title}' beserta nilainya telah dihapus.")
        return redirect("grades:class_detail", class_id=class_id)

    return render(
        request,
        "grades/assessment_confirm_delete.html",
        {
            "assessment": assessment,
            "course_class": assessment.course_class,
            "grade_count": assessment.grades.count(),
        },
    )


@asisten_required
def grade_batch_input_view(request, assessment_id: int):
    """Input or update scores (0-100) for all enrolled students in one assessment."""
    assessment = get_assistant_assessment_or_403(request.user, assessment_id)
    course_class = assessment.course_class
    students = list(course_class.students.all().order_by("npm", "first_name"))
    existing_grades = {
        g.student_id: g for g in Grade.objects.filter(assessment=assessment).select_related("student")
    }

    row_errors: dict[int, str] = {}
    submitted_scores: dict[int, str] = {}
    submitted_notes: dict[int, str] = {}

    if request.method == "POST":
        saved_count = 0
        for student in students:
            raw_score = request.POST.get(f"score_{student.id}", "").strip()
            raw_notes = request.POST.get(f"notes_{student.id}", "").strip()
            submitted_scores[student.id] = raw_score
            submitted_notes[student.id] = raw_notes

            if raw_score == "":
                continue

            try:
                upsert_grade(
                    assessment=assessment,
                    student=student,
                    raw_score=raw_score,
                    actor=request.user,
                    notes=raw_notes,
                    source=GradeHistory.Source.BATCH,
                    reason=f"Input nilai {assessment.title}",
                )
                saved_count += 1
            except ValidationError as exc:
                msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
                row_errors[student.id] = msg

        if row_errors:
            messages.error(
                request,
                f"{saved_count} nilai disimpan, namun terdapat {len(row_errors)} input yang gagal validasi (rentang 0–100).",
            )
            existing_grades = {
                g.student_id: g
                for g in Grade.objects.filter(assessment=assessment).select_related("student")
            }
        else:
            messages.success(
                request,
                f"Berhasil menyimpan {saved_count} data nilai untuk '{assessment.title}'.",
            )
            return redirect("grades:grade_batch_input", assessment_id=assessment.id)

    student_rows = []
    for student in students:
        grade = existing_grades.get(student.id)
        if student.id in submitted_scores:
            score_val = submitted_scores[student.id]
            notes_val = submitted_notes[student.id]
        else:
            score_val = f"{grade.score}" if grade else ""
            notes_val = grade.notes if grade else ""

        student_rows.append(
            {
                "student": student,
                "grade": grade,
                "score_val": score_val,
                "notes_val": notes_val,
                "error": row_errors.get(student.id, ""),
            }
        )

    stats = assessment.grades.aggregate(
        avg_score=Avg("score"),
        max_score=Max("score"),
        min_score=Min("score"),
        graded_count=Count("id"),
    )

    return render(
        request,
        "grades/grade_batch_input.html",
        {
            "assessment": assessment,
            "course_class": course_class,
            "student_rows": student_rows,
            "stats": stats,
            "total_students": len(students),
        },
    )


@asisten_required
def grade_list_view(request):
    """Search and filter student grades strictly within the assistant's assigned classes."""
    assigned_classes = request.user.assisted_classes.all()
    form = GradeSearchForm(request.GET or None, assistant=request.user)

    grades_qs = (
        Grade.objects.filter(assessment__course_class__in=assigned_classes)
        .select_related("student", "assessment__course_class", "updated_by")
        .order_by("-updated_at", "student__npm")
    )

    if form.is_valid():
        q = form.cleaned_data.get("q", "").strip()
        selected_class = form.cleaned_data.get("course_class")
        selected_type = form.cleaned_data.get("assessment_type")

        if q:
            grades_qs = grades_qs.filter(
                Q(student__first_name__icontains=q)
                | Q(student__last_name__icontains=q)
                | Q(student__username__icontains=q)
                | Q(student__npm__icontains=q)
                | Q(assessment__title__icontains=q)
            )
        if selected_class:
            grades_qs = grades_qs.filter(assessment__course_class=selected_class)
        if selected_type:
            grades_qs = grades_qs.filter(assessment__assessment_type=selected_type)

    summary = grades_qs.aggregate(
        avg_score=Avg("score"),
        max_score=Max("score"),
        min_score=Min("score"),
        total_count=Count("id"),
    )

    return render(
        request,
        "grades/grade_list.html",
        {
            "form": form,
            "grades": grades_qs,
            "summary": summary,
        },
    )


@asisten_required
def grade_edit_view(request, grade_id: int):
    """Edit an individual student grade and inspect its audit history."""
    grade = get_assistant_grade_or_403(request.user, grade_id)
    form = GradeEditForm(request.POST or None, instance=grade)

    if request.method == "POST" and form.is_valid():
        try:
            upsert_grade(
                assessment=grade.assessment,
                student=grade.student,
                raw_score=form.cleaned_data["score"],
                actor=request.user,
                notes=form.cleaned_data.get("notes", ""),
                source=GradeHistory.Source.MANUAL,
                reason=form.cleaned_data.get("reason", ""),
            )
            messages.success(
                request,
                f"Nilai {grade.student.display_name} pada '{grade.assessment.title}' berhasil diperbarui.",
            )
            return redirect("grades:grade_list")
        except ValidationError as exc:
            form.add_error("score", exc)

    history = grade.history.select_related("changed_by").all()

    return render(
        request,
        "grades/grade_edit.html",
        {
            "grade": grade,
            "form": form,
            "history": history,
        },
    )


@asisten_required
@require_POST
def grade_delete_view(request, grade_id: int):
    """Delete an individual grade inside an assigned class (POST-only)."""
    grade = get_assistant_grade_or_403(request.user, grade_id)
    student_name = grade.student.display_name
    title = grade.assessment.title
    assessment_id = grade.assessment_id
    grade.delete()
    messages.warning(request, f"Nilai {student_name} pada '{title}' telah dihapus.")
    next_target = request.POST.get("next", "")
    if next_target == "batch":
        return redirect("grades:grade_batch_input", assessment_id=assessment_id)
    return redirect("grades:grade_list")


@login_required
def grade_history_view(request):
    """Show grade revision audit history scoped strictly by user role and ownership."""
    if request.user.is_admin_panel:
        history_qs = GradeHistory.objects.select_related(
            "grade__student",
            "grade__assessment__course_class",
            "changed_by",
        )
    elif request.user.is_asisten_dosen:
        history_qs = GradeHistory.objects.filter(
            grade__assessment__course_class__assistants=request.user
        ).select_related(
            "grade__student",
            "grade__assessment__course_class",
            "changed_by",
        )
    else:
        history_qs = GradeHistory.objects.filter(
            grade__student=request.user,
            grade__assessment__is_published=True,
        ).select_related(
            "grade__student",
            "grade__assessment__course_class",
            "changed_by",
        )

    return render(
        request,
        "grades/grade_history.html",
        {
            "history_records": history_qs[:100],
        },
    )
