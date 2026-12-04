"""Views for Quiz/Exam management, Grade input/update, Roster SATU UI / SLCM, Search, and Audit History."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Avg, Count, Max, Min, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from accounts.decorators import asisten_or_admin_required, asisten_required, mahasiswa_required
from accounts.models import User
from dashboard.excel_service import generate_roster_template_xlsx, import_roster_from_xlsx
from dashboard.services import _semester_sort_key

from .forms import (
    AssessmentForm,
    GradeEditForm,
    GradeSearchForm,
    RosterSingleAddForm,
    RosterUploadForm,
)
from .models import (
    Assessment,
    ClassRoster,
    CourseClass,
    Grade,
    GradeHistory,
    Notification,
    PendingGrade,
)
from .services import (
    add_roster_entry,
    get_assistant_assessment_or_403,
    get_assistant_class_or_403,
    get_assistant_grade_or_403,
    upsert_grade,
    upsert_pending_grade,
)


@mahasiswa_required
def student_grades_view(request):
    """Display personal quiz & exam grade recap and history exclusively for request.user."""
    student = request.user
    all_enrolled_classes = list(student.enrolled_classes.all().order_by("code", "class_name"))
    available_semesters = sorted(
        {c.semester for c in all_enrolled_classes if c.semester},
        key=_semester_sort_key,
        reverse=True,
    )

    selected_semester = request.GET.get("semester", "").strip()
    if selected_semester and selected_semester not in available_semesters:
        selected_semester = ""

    enrolled_classes = (
        [c for c in all_enrolled_classes if c.semester == selected_semester]
        if selected_semester
        else all_enrolled_classes
    )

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
            "available_semesters": available_semesters,
            "selected_semester": selected_semester,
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
    enrolled_npms = {s.npm for s in students if s.npm}
    roster_total = course_class.roster_entries.count()
    roster_unclaimed_count = course_class.roster_entries.exclude(npm__in=enrolled_npms).count()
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
            "roster_total": roster_total,
            "roster_unclaimed_count": roster_unclaimed_count,
            "class_summary": class_summary,
        },
    )


@asisten_or_admin_required
def class_roster_view(request, class_id: int):
    """Manage pre-enrollment SATU UI / SLCM NPM roster for auto-catching students & kating on register/login."""
    course_class = get_assistant_class_or_403(request.user, class_id)
    upload_form = RosterUploadForm()
    single_form = RosterSingleAddForm()
    import_result = None

    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "upload_xlsx":
            upload_form = RosterUploadForm(request.POST, request.FILES)
            if upload_form.is_valid():
                try:
                    import_result = import_roster_from_xlsx(
                        uploaded_file=upload_form.cleaned_data["excel_file"],
                        course_class=course_class,
                    )
                    if import_result.errors:
                        messages.warning(
                            request,
                            f"Impor roster selesai dengan peringatan: {import_result.total_processed} NPM diproses "
                            f"({import_result.auto_linked_count} langsung terhubung), {len(import_result.errors)} baris ditolak.",
                        )
                    else:
                        messages.success(
                            request,
                            f"Roster SATU UI / SLCM berhasil diimpor! {import_result.added_count} NPM baru ditambahkan, "
                            f"{import_result.updated_count} diperbarui, dan {import_result.auto_linked_count} akun aktif langsung masuk ke kelas.",
                        )
                except ValidationError as exc:
                    msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
                    upload_form.add_error("excel_file", msg)
        elif action == "add_single":
            single_form = RosterSingleAddForm(request.POST)
            if single_form.is_valid():
                entry, created, linked = add_roster_entry(
                    course_class=course_class,
                    raw_npm=single_form.cleaned_data["npm"],
                    student_name=single_form.cleaned_data.get("student_name", ""),
                )
                if linked:
                    messages.success(
                        request,
                        f"NPM {entry.npm} ditambahkan ke roster dan langsung terhubung ke akun mahasiswa yang sudah terdaftar.",
                    )
                elif created:
                    messages.success(
                        request,
                        f"NPM {entry.npm} berhasil ditambahkan ke roster {course_class.class_name}. "
                        "Mahasiswa akan otomatis masuk ke kelas saat mendaftar atau login.",
                    )
                else:
                    messages.info(
                        request,
                        f"NPM {entry.npm} sudah ada di roster {course_class.class_name} dan informasinya diperbarui.",
                    )
                return redirect("grades:class_roster", class_id=course_class.id)

    enrolled_users_by_npm = {
        s.npm: s for s in course_class.students.all() if s.npm
    }
    pending_counts = {
        row["npm"]: row["total"]
        for row in PendingGrade.objects.filter(assessment__course_class=course_class)
        .values("npm")
        .annotate(total=Count("id"))
    }

    roster_rows = []
    claimed_count = 0
    unclaimed_count = 0
    for entry in course_class.roster_entries.select_related("claimed_user").order_by("npm"):
        linked_user = entry.claimed_user or enrolled_users_by_npm.get(entry.npm)
        is_claimed = linked_user is not None
        if is_claimed:
            claimed_count += 1
        else:
            unclaimed_count += 1
        roster_rows.append(
            {
                "entry": entry,
                "linked_user": linked_user,
                "is_claimed": is_claimed,
                "angkatan": User.infer_angkatan_from_npm(entry.npm),
                "pending_count": pending_counts.get(entry.npm, 0),
            }
        )

    return render(
        request,
        "grades/class_roster.html",
        {
            "course_class": course_class,
            "upload_form": upload_form,
            "single_form": single_form,
            "import_result": import_result,
            "roster_rows": roster_rows,
            "roster_summary": {
                "total": len(roster_rows),
                "claimed": claimed_count,
                "unclaimed": unclaimed_count,
                "pending_grades": sum(pending_counts.values()),
            },
        },
    )


@asisten_or_admin_required
def class_roster_template_view(request, class_id: int):
    """Download a SATU UI / SLCM-compatible .xlsx roster template for a class."""
    course_class = get_assistant_class_or_403(request.user, class_id)
    buffer = generate_roster_template_xlsx(course_class)
    filename = f"Template_Roster_{slugify(course_class.class_name)}.xlsx"

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@asisten_or_admin_required
@require_POST
def class_roster_delete_view(request, class_id: int, roster_id: int):
    """Remove an NPM entry from a class's pre-enrollment roster (POST-only)."""
    course_class = get_assistant_class_or_403(request.user, class_id)
    entry = get_object_or_404(ClassRoster, pk=roster_id, course_class=course_class)
    npm = entry.npm
    entry.delete()
    messages.warning(
        request,
        f"NPM {npm} dihapus dari daftar roster pra-registrasi {course_class.class_name}.",
    )
    return redirect("grades:class_roster", class_id=course_class.id)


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
    """Input or update scores (0-100) for all enrolled students and unclaimed rostered NPMs."""
    assessment = get_assistant_assessment_or_403(request.user, assessment_id)
    course_class = assessment.course_class
    students = list(course_class.students.all().order_by("npm", "first_name"))
    enrolled_npms = {s.npm for s in students if s.npm}
    unclaimed_rosters = list(
        course_class.roster_entries.exclude(npm__in=enrolled_npms).order_by("npm")
    )

    existing_grades = {
        g.student_id: g for g in Grade.objects.filter(assessment=assessment).select_related("student")
    }
    existing_pending = {
        p.npm: p for p in PendingGrade.objects.filter(assessment=assessment)
    }

    row_errors: dict[int, str] = {}
    submitted_scores: dict[int, str] = {}
    submitted_notes: dict[int, str] = {}

    pending_errors: dict[int, str] = {}
    submitted_pending_scores: dict[int, str] = {}
    submitted_pending_notes: dict[int, str] = {}

    if request.method == "POST":
        saved_count = 0
        pending_saved_count = 0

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

        for roster in unclaimed_rosters:
            raw_score = request.POST.get(f"pending_score_{roster.id}", "").strip()
            raw_notes = request.POST.get(f"pending_notes_{roster.id}", "").strip()
            submitted_pending_scores[roster.id] = raw_score
            submitted_pending_notes[roster.id] = raw_notes

            if raw_score == "":
                continue

            try:
                upsert_pending_grade(
                    assessment=assessment,
                    npm=roster.npm,
                    raw_score=raw_score,
                    actor=request.user,
                    notes=raw_notes,
                )
                pending_saved_count += 1
            except ValidationError as exc:
                msg = "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
                pending_errors[roster.id] = msg

        total_errors = len(row_errors) + len(pending_errors)
        if total_errors:
            messages.error(
                request,
                f"{saved_count + pending_saved_count} nilai disimpan, namun terdapat {total_errors} input yang gagal validasi (rentang 0–100).",
            )
            existing_grades = {
                g.student_id: g
                for g in Grade.objects.filter(assessment=assessment).select_related("student")
            }
            existing_pending = {
                p.npm: p for p in PendingGrade.objects.filter(assessment=assessment)
            }
        else:
            extra = (
                f" (termasuk {pending_saved_count} nilai pra-registrasi roster)"
                if pending_saved_count
                else ""
            )
            messages.success(
                request,
                f"Berhasil menyimpan {saved_count + pending_saved_count} data nilai untuk '{assessment.title}'{extra}.",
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

    pending_rows = []
    for roster in unclaimed_rosters:
        pending = existing_pending.get(roster.npm)
        if roster.id in submitted_pending_scores:
            score_val = submitted_pending_scores[roster.id]
            notes_val = submitted_pending_notes[roster.id]
        else:
            score_val = f"{pending.score}" if pending else ""
            notes_val = pending.notes if pending else ""

        pending_rows.append(
            {
                "roster": roster,
                "pending": pending,
                "score_val": score_val,
                "notes_val": notes_val,
                "error": pending_errors.get(roster.id, ""),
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
            "pending_rows": pending_rows,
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
    """Show grade revision audit history scoped strictly by user role, active mode, and ownership."""
    if request.user.is_admin_panel:
        available_classes = CourseClass.objects.all().order_by("code", "class_name")
        history_qs = GradeHistory.objects.select_related(
            "grade__student",
            "grade__assessment__course_class",
            "changed_by",
        )
    elif request.user.is_asisten_dosen and not (
        request.user.is_dual_role and request.session.get("active_mode") == "student"
    ):
        available_classes = request.user.assisted_classes.all().order_by("code", "class_name")
        history_qs = GradeHistory.objects.filter(
            grade__assessment__course_class__assistants=request.user
        ).select_related(
            "grade__student",
            "grade__assessment__course_class",
            "changed_by",
        )
    else:
        available_classes = request.user.enrolled_classes.all().order_by("code", "class_name")
        history_qs = GradeHistory.objects.filter(
            grade__student=request.user,
            grade__assessment__is_published=True,
        ).select_related(
            "grade__student",
            "grade__assessment__course_class",
            "changed_by",
        )

    query = request.GET.get("q", "").strip()
    selected_class_id = request.GET.get("course_class", "").strip()
    selected_change_type = request.GET.get("change_type", "").strip()
    selected_source = request.GET.get("source", "").strip()

    if selected_class_id.isdigit() and available_classes.filter(pk=int(selected_class_id)).exists():
        history_qs = history_qs.filter(grade__assessment__course_class_id=int(selected_class_id))
    else:
        selected_class_id = ""

    if selected_change_type == "revision":
        history_qs = history_qs.filter(previous_score__isnull=False)
    elif selected_change_type == "initial":
        history_qs = history_qs.filter(previous_score__isnull=True)
    else:
        selected_change_type = ""

    if selected_source in dict(GradeHistory.Source.choices):
        history_qs = history_qs.filter(source=selected_source)
    else:
        selected_source = ""

    if query:
        history_qs = history_qs.filter(
            Q(grade__assessment__title__icontains=query)
            | Q(grade__assessment__course_class__class_name__icontains=query)
            | Q(grade__assessment__course_class__name__icontains=query)
            | Q(grade__student__first_name__icontains=query)
            | Q(grade__student__last_name__icontains=query)
            | Q(grade__student__npm__icontains=query)
            | Q(reason__icontains=query)
        )

    total_count = history_qs.count()
    revision_count = history_qs.filter(previous_score__isnull=False).count()
    initial_count = total_count - revision_count

    return render(
        request,
        "grades/grade_history.html",
        {
            "history_records": history_qs[:100],
            "available_classes": available_classes,
            "sources": GradeHistory.Source.choices,
            "query": query,
            "selected_class_id": selected_class_id,
            "selected_change_type": selected_change_type,
            "selected_source": selected_source,
            "summary": {
                "total_count": total_count,
                "initial_count": initial_count,
                "revision_count": revision_count,
            },
        },
    )


@login_required
def notification_open_view(request, notification_id: int):
    """Mark one personal notification as read and safely redirect to its internal target."""
    notif = get_object_or_404(Notification, pk=notification_id, recipient=request.user)
    if not notif.is_read:
        notif.is_read = True
        notif.save(update_fields=["is_read"])

    if request.user.is_dual_role:
        request.session["active_mode"] = "student"

    target = (notif.target_url or "").strip()
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect("grades:student_grades")


@login_required
@require_POST
def notifications_mark_all_read_view(request):
    """Mark all unread notifications of request.user as read (POST-only)."""
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    referer = request.META.get("HTTP_REFERER", "")
    if referer and url_has_allowed_host_and_scheme(
        url=referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(referer)
    return redirect("dashboard:home")
