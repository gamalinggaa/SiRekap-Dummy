"""Statistics, Chart.js dataset builders, and Target Grade Planner logic."""

from __future__ import annotations

from decimal import Decimal
import re
from statistics import median

from django.db.models import Avg, Count, Max, Min

from accounts.models import User
from grades.models import Assessment, CourseClass, Grade


def _semester_sort_key(semester_label: str) -> tuple[int, int, str]:
    """Sort academic semesters newest-first (e.g. Gasal 2026/2027 > Genap 2025/2026 > Gasal 2025/2026)."""
    match = re.search(r"(20\d{2})", semester_label or "")
    start_year = int(match.group(1)) if match else 0
    lower = (semester_label or "").lower()
    term_rank = 2 if "pendek" in lower else (1 if "genap" in lower else 0)
    return (start_year, term_rank, lower)


def _letter_from_score(score: float | None) -> str:
    if score is None:
        return "—"
    if score >= 85:
        return "A"
    if score >= 80:
        return "A-"
    if score >= 75:
        return "B+"
    if score >= 70:
        return "B"
    if score >= 65:
        return "B-"
    if score >= 60:
        return "C+"
    if score >= 55:
        return "C"
    if score >= 40:
        return "D"
    return "E"


def _score_tag_class(score: float | None) -> str:
    if score is None:
        return "sr-tag-neutral"
    if score >= 85:
        return "sr-tag-green"
    if score >= 75:
        return "sr-tag-blue"
    if score >= 60:
        return "sr-tag-amber"
    return "sr-tag-red"


def _score_bucket_counts(scores: list[float]) -> list[int]:
    """Return distribution counts across 5 academic score intervals."""
    buckets = [0, 0, 0, 0, 0]  # <55, 55-64.99, 65-74.99, 75-84.99, 85-100
    for s in scores:
        if s < 55:
            buckets[0] += 1
        elif s < 65:
            buckets[1] += 1
        elif s < 75:
            buckets[2] += 1
        elif s < 85:
            buckets[3] += 1
        else:
            buckets[4] += 1
    return buckets


def compute_student_dashboard_data(
    student: User,
    selected_class_id: int | None = None,
    selected_semester: str | None = None,
) -> dict:
    """Compute personal grade KPIs and Chart.js datasets strictly for one student."""
    all_enrolled_classes = list(student.enrolled_classes.all().order_by("code", "class_name"))
    available_semesters = sorted(
        {c.semester for c in all_enrolled_classes if c.semester},
        key=_semester_sort_key,
        reverse=True,
    )
    if selected_semester and selected_semester not in available_semesters:
        selected_semester = None

    enrolled_classes = (
        [c for c in all_enrolled_classes if c.semester == selected_semester]
        if selected_semester
        else all_enrolled_classes
    )
    if selected_class_id and not any(c.id == selected_class_id for c in enrolled_classes):
        selected_class_id = None

    grades_qs = (
        Grade.objects.filter(
            student=student,
            assessment__is_published=True,
            assessment__course_class__in=enrolled_classes,
        )
        .select_related("assessment__course_class")
        .order_by("assessment__date", "assessment__id")
    )

    if selected_class_id:
        grades_qs = grades_qs.filter(assessment__course_class_id=selected_class_id)

    grades = list(grades_qs)
    scores = [float(g.score) for g in grades]
    quiz_scores = [float(g.score) for g in grades if g.assessment.assessment_type == Assessment.AssessmentType.KUIS]
    exam_scores = [
        float(g.score)
        for g in grades
        if g.assessment.assessment_type in {Assessment.AssessmentType.UTS, Assessment.AssessmentType.UAS}
    ]

    if scores:
        avg_score = round(sum(scores) / len(scores), 2)
        median_score = round(float(median(scores)), 2)
        highest_grade = max(grades, key=lambda g: g.score)
        lowest_grade = min(grades, key=lambda g: g.score)
    else:
        avg_score = None
        median_score = None
        highest_grade = None
        lowest_grade = None

    # Per-course summary across ALL enrolled classes
    all_published_grades = list(
        Grade.objects.filter(
            student=student,
            assessment__is_published=True,
            assessment__course_class__in=enrolled_classes,
        ).select_related("assessment__course_class")
    )
    by_class: dict[int, list[float]] = {c.id: [] for c in enrolled_classes}
    for g in all_published_grades:
        by_class.setdefault(g.assessment.course_class_id, []).append(float(g.score))

    course_summaries = []
    course_chart_labels = []
    course_chart_values = []
    for c in enrolled_classes:
        c_scores = by_class.get(c.id, [])
        c_avg = round(sum(c_scores) / len(c_scores), 2) if c_scores else 0.0
        c_avg_or_none = c_avg if c_scores else None
        course_summaries.append(
            {
                "course_class": c,
                "count": len(c_scores),
                "avg": c_avg_or_none,
                "letter_grade": _letter_from_score(c_avg_or_none),
                "badge_class": _score_tag_class(c_avg_or_none),
                "highest": max(c_scores) if c_scores else None,
                "lowest": min(c_scores) if c_scores else None,
            }
        )
        course_chart_labels.append(c.class_name)
        course_chart_values.append(c_avg)

    trend_labels = [g.assessment.title for g in grades]
    trend_class_names = [g.assessment.course_class.class_name for g in grades]
    trend_scores = scores

    # Class average comparison for each assessment the student took
    assessment_ids = [g.assessment_id for g in grades]
    class_avg_map = {
        row["assessment_id"]: round(float(row["avg_val"]), 2)
        for row in Grade.objects.filter(assessment_id__in=assessment_ids)
        .values("assessment_id")
        .annotate(avg_val=Avg("score"))
    }
    trend_class_avgs = [class_avg_map.get(g.assessment_id, 0.0) for g in grades]
    overall_class_avg = (
        round(sum(trend_class_avgs) / len(trend_class_avgs), 2)
        if trend_class_avgs
        else None
    )
    delta_vs_class = (
        round(avg_score - overall_class_avg, 2)
        if (avg_score is not None and overall_class_avg is not None)
        else None
    )

    chart_payload = {
        "trend": {
            "labels": trend_labels,
            "classNames": trend_class_names,
            "studentScores": trend_scores,
            "classAverages": trend_class_avgs,
        },
        "courses": {
            "labels": course_chart_labels,
            "averages": course_chart_values,
        },
        "distribution": {
            "labels": ["< 55 (D/E)", "55–64 (C/C+)", "65–74 (B-/B)", "75–84 (B+/A-)", "85–100 (A)"],
            "counts": _score_bucket_counts(scores),
        },
    }

    recent_grades = sorted(
        grades,
        key=lambda g: (g.assessment.date, g.updated_at),
        reverse=True,
    )[:8]

    quiz_avg = round(sum(quiz_scores) / len(quiz_scores), 2) if quiz_scores else None
    exam_avg = round(sum(exam_scores) / len(exam_scores), 2) if exam_scores else None

    return {
        "enrolled_classes": enrolled_classes,
        "available_semesters": available_semesters,
        "selected_semester": selected_semester or "",
        "selected_class_id": selected_class_id,
        "grades": grades,
        "recent_grades": recent_grades,
        "course_summaries": course_summaries,
        "stats": {
            "avg_score": avg_score,
            "letter_grade": _letter_from_score(avg_score),
            "median_score": median_score,
            "quiz_avg": quiz_avg,
            "quiz_letter": _letter_from_score(quiz_avg),
            "quiz_badge_class": _score_tag_class(quiz_avg),
            "quiz_count": len(quiz_scores),
            "exam_avg": exam_avg,
            "exam_letter": _letter_from_score(exam_avg),
            "exam_badge_class": _score_tag_class(exam_avg),
            "exam_count": len(exam_scores),
            "highest_grade": highest_grade,
            "lowest_grade": lowest_grade,
            "total_grades": len(grades),
            "total_classes": len(enrolled_classes),
            "overall_class_avg": overall_class_avg,
            "delta_vs_class": delta_vs_class,
        },
        "chart_payload": chart_payload,
    }


def compute_assistant_dashboard_data(
    assistant: User,
    selected_class_id: int | None = None,
    selected_semester: str | None = None,
) -> dict:
    """Compute class & grading analytics strictly scoped to classes assigned to assistant."""
    all_assigned_classes = list(
        assistant.assisted_classes.all()
        .annotate(
            student_count=Count("students", distinct=True),
            assessment_count=Count("assessments", distinct=True),
            avg_score=Avg("assessments__grades__score"),
        )
        .order_by("code", "class_name")
    )
    for cls in all_assigned_classes:
        avg_float = round(float(cls.avg_score), 2) if cls.avg_score is not None else None
        cls.letter_grade = _letter_from_score(avg_float)
        cls.score_badge_class = _score_tag_class(avg_float)
    available_semesters = sorted(
        {c.semester for c in all_assigned_classes if c.semester},
        key=_semester_sort_key,
        reverse=True,
    )
    if selected_semester and selected_semester not in available_semesters:
        selected_semester = None

    assigned_classes = (
        [c for c in all_assigned_classes if c.semester == selected_semester]
        if selected_semester
        else all_assigned_classes
    )

    scoped_classes = assigned_classes
    if selected_class_id:
        matching = [c for c in assigned_classes if c.id == selected_class_id]
        if matching:
            scoped_classes = matching
        else:
            selected_class_id = None

    assessments_qs = (
        Assessment.objects.filter(course_class__in=scoped_classes)
        .select_related("course_class")
        .annotate(
            avg_score=Avg("grades__score"),
            min_score=Min("grades__score"),
            max_score=Max("grades__score"),
            graded_count=Count("grades", distinct=True),
        )
        .order_by("course_class__class_name", "date", "id")
    )
    assessments = list(assessments_qs)

    grades_qs = Grade.objects.filter(assessment__course_class__in=scoped_classes).select_related(
        "student", "assessment__course_class"
    )
    all_scores = [float(val) for val in grades_qs.values_list("score", flat=True)]

    unique_student_ids = set(
        User.objects.filter(enrolled_classes__in=scoped_classes).values_list("id", flat=True)
    )

    avg_score = round(sum(all_scores) / len(all_scores), 2) if all_scores else None
    max_score = round(max(all_scores), 2) if all_scores else None
    min_score = round(min(all_scores), 2) if all_scores else None
    median_score = round(float(median(all_scores)), 2) if all_scores else None

    chart_payload = {
        "assessments": {
            "labels": [a.title for a in assessments],
            "classNames": [a.course_class.class_name for a in assessments],
            "averages": [round(float(a.avg_score), 2) if a.avg_score is not None else 0.0 for a in assessments],
            "gradedCounts": [a.graded_count for a in assessments],
        },
        "distribution": {
            "labels": ["< 55 (D/E)", "55–64 (C/C+)", "65–74 (B-/B)", "75–84 (B+/A-)", "85–100 (A)"],
            "counts": _score_bucket_counts(all_scores),
        },
    }

    recent_grades = list(grades_qs.order_by("-updated_at")[:10])

    spread_groups, pending_total, most_pending = _build_component_spread(assessments, scoped_classes)
    grade_bands = _build_grade_bands(all_scores)
    graded_rows = [r for g in spread_groups for r in g["rows"] if r["avg"] is not None]
    component_extremes = (
        {
            "best": max(graded_rows, key=lambda r: r["avg"]),
            "worst": min(graded_rows, key=lambda r: r["avg"]),
        }
        if len(graded_rows) >= 2
        else None
    )

    return {
        "assigned_classes": assigned_classes,
        "available_semesters": available_semesters,
        "selected_semester": selected_semester or "",
        "selected_class_id": selected_class_id,
        "assessments": assessments,
        "recent_grades": recent_grades,
        "spread_groups": spread_groups,
        "grade_bands": grade_bands,
        "component_extremes": component_extremes,
        "most_pending": most_pending,
        "stats": {
            "total_classes": len(assigned_classes),
            "total_students": len(unique_student_ids),
            "total_assessments": len(assessments),
            "total_grades": len(all_scores),
            "avg_score": avg_score,
            "letter_grade": _letter_from_score(avg_score),
            "median_score": median_score,
            "max_score": max_score,
            "min_score": min_score,
            "pending_total": pending_total,
        },
        "chart_payload": chart_payload,
    }


# Range plot runs from 40 to 100 so typical score spreads stay readable.
SPREAD_FLOOR = 40.0


def _spread_pct(score: float | None) -> float:
    if score is None:
        return 0.0
    pct = (float(score) - SPREAD_FLOOR) / (100.0 - SPREAD_FLOOR) * 100.0
    return round(max(0.0, min(100.0, pct)), 1)


def _build_component_spread(assessments, scoped_classes):
    """Group assessments per class with min/avg/max positions and grading completeness."""
    expected_by_class = {c.id: getattr(c, "student_count", 0) or 0 for c in scoped_classes}
    groups: dict[int, dict] = {}
    pending_total = 0
    most_pending = None

    for a in assessments:
        expected = expected_by_class.get(a.course_class_id, 0)
        missing = max(0, expected - a.graded_count)
        pending_total += missing
        if missing and (most_pending is None or missing > most_pending["missing"]):
            most_pending = {"assessment": a, "missing": missing}

        avg = float(a.avg_score) if a.avg_score is not None else None
        lo = float(a.min_score) if a.min_score is not None else None
        hi = float(a.max_score) if a.max_score is not None else None
        row = {
            "assessment": a,
            "avg": round(avg, 2) if avg is not None else None,
            "min": lo,
            "max": hi,
            "letter": _letter_from_score(avg),
            "graded": a.graded_count,
            "expected": expected,
            "missing": missing,
            "avg_pct": _spread_pct(avg),
            "min_pct": _spread_pct(lo),
            "range_pct": round(max(0.0, _spread_pct(hi) - _spread_pct(lo)), 1),
            "above_a": avg is not None and avg >= 85,
        }
        group = groups.setdefault(
            a.course_class_id,
            {"course_class": a.course_class, "rows": []},
        )
        group["rows"].append(row)

    return list(groups.values()), pending_total, most_pending


def _build_grade_bands(scores: list[float]) -> dict:
    """UI letter-grade bands (best first) with counts and share of all entries."""
    counts = _score_bucket_counts(scores)  # <55, 55-64, 65-74, 75-84, 85-100
    total = sum(counts)
    spec = [
        (4, "A", "85–100", "band-a"),
        (3, "A- / B+", "75–84", "band-b-plus"),
        (2, "B / B-", "65–74", "band-b"),
        (1, "C+ / C", "55–64", "band-c"),
        (0, "D / E", "< 55", "band-d"),
    ]
    bands = []
    for idx, label, range_text, css in spec:
        count = counts[idx]
        pct = round(count * 100.0 / total, 1) if total else 0.0
        bands.append({"label": label, "range": range_text, "css": css, "count": count, "pct": pct})
    a_share = bands[0]["pct"] if total else None
    return {"total": total, "bands": bands, "a_share": a_share}


def _evaluate_plan_status(required_score: float) -> tuple[str, str, str]:
    """Return (status_code, badge_class, Indonesian guidance text)."""
    if required_score <= 0:
        return (
            "already_achieved",
            "sr-tag-green",
            "Target sudah terlampaui dari nilai saat ini. Pertahankan konsistensi belajar Anda.",
        )
    if required_score <= 75:
        return (
            "achievable",
            "sr-tag-green",
            "Target realistis untuk dicapai dengan ritme belajar yang konsisten.",
        )
    if required_score <= 90:
        return (
            "moderate",
            "sr-tag-blue",
            "Target dapat dicapai. Perbanyak latihan soal untuk menjaga performa di atas rata-rata.",
        )
    if required_score <= 100:
        return (
            "challenging",
            "sr-tag-amber",
            "Target cukup menantang — dibutuhkan performa mendekati sempurna pada komponen berikutnya.",
        )
    return (
        "impossible",
        "sr-tag-red",
        "Target melebihi batas maksimum 100 untuk sisa komponen yang dipilih. Sesuaikan target atau jumlah komponen tersisa.",
    )


def calculate_target_grade_plan(
    *,
    student: User,
    course_class: CourseClass,
    target_score: Decimal,
    upcoming_count: int = 2,
    calculation_mode: str = "average",
    component_scope: str = "ALL",
) -> dict:
    """
    Calculate the minimum score required on upcoming assessments to hit target_score.

    Supports:
    - 'average': unweighted average across current + upcoming_count assessments.
    - 'weighted': weighted final score using Assessment.weight (out of 100%).
    """
    grades_qs = Grade.objects.filter(
        student=student,
        assessment__course_class=course_class,
        assessment__is_published=True,
    ).select_related("assessment")

    if component_scope == Assessment.AssessmentType.KUIS:
        grades_qs = grades_qs.filter(assessment__assessment_type=Assessment.AssessmentType.KUIS)

    grades = list(grades_qs.order_by("assessment__date"))
    current_count = len(grades)
    current_sum = sum(float(g.score) for g in grades)
    current_avg = round(current_sum / current_count, 2) if current_count else 0.0
    target_val = float(target_score)

    used_weight = round(sum(float(g.assessment.weight) for g in grades), 2)
    weighted_earned = round(
        sum(float(g.score) * float(g.assessment.weight) / 100.0 for g in grades),
        2,
    )
    remaining_weight = round(max(0.0, 100.0 - used_weight), 2)

    if calculation_mode == "weighted" and remaining_weight > 0:
        required_score = round((target_val - weighted_earned) * 100.0 / remaining_weight, 2)
        formula_note = (
            f"Berdasarkan total bobot terisi {used_weight:.1f}% "
            f"(poin terkumpul {weighted_earned:.2f}) dan sisa bobot {remaining_weight:.1f}%."
        )
    else:
        total_slots = current_count + upcoming_count
        required_score = round((target_val * total_slots - current_sum) / upcoming_count, 2)
        formula_note = (
            f"Berdasarkan {current_count} komponen bernilai (rata-rata {current_avg:.2f}) "
            f"dan {upcoming_count} komponen mendatang."
        )

    status, badge_class, guidance = _evaluate_plan_status(required_score)

    # Milestones for standard UI letter grades (A, A-, B+, B)
    milestones = []
    for letter, threshold in [("A", 85.0), ("A-", 80.0), ("B+", 75.0), ("B", 70.0)]:
        if calculation_mode == "weighted" and remaining_weight > 0:
            req = round((threshold - weighted_earned) * 100.0 / remaining_weight, 2)
        else:
            req = round((threshold * (current_count + upcoming_count) - current_sum) / upcoming_count, 2)
        m_status, m_badge, _ = _evaluate_plan_status(req)
        milestones.append(
            {
                "letter": letter,
                "threshold": threshold,
                "required": max(0.0, req),
                "raw_required": req,
                "possible": req <= 100.0,
                "status": m_status,
                "badge_class": m_badge,
            }
        )

    return {
        "course_class": course_class,
        "grades": grades,
        "current_count": current_count,
        "current_sum": round(current_sum, 2),
        "current_avg": current_avg,
        "current_letter": _letter_from_score(current_avg if current_count else None),
        "target_letter": _letter_from_score(target_val),
        "used_weight": used_weight,
        "weighted_earned": weighted_earned,
        "remaining_weight": remaining_weight,
        "target_score": target_val,
        "upcoming_count": upcoming_count,
        "calculation_mode": calculation_mode,
        "component_scope": component_scope,
        "required_score": required_score,
        "display_required": max(0.0, required_score),
        "status": status,
        "badge_class": badge_class,
        "guidance": guidance,
        "formula_note": formula_note,
        "milestones": milestones,
    }
