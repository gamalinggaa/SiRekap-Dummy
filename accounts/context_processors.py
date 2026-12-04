"""Global template context processor for SiRekap metadata, exact nav state, and notifications."""

from grades.models import Notification

_NAV_SECTION_BY_URL = {
    # Overview / Dashboard
    "admin_overview": "overview",
    "assistant": "overview",
    "student": "overview",
    # Admin Users
    "admin_users": "users",
    "admin_user_create": "users",
    "admin_user_edit": "users",
    # Classes, Roster & Assessments
    "admin_classes": "classes",
    "admin_class_create": "classes",
    "admin_class_edit": "classes",
    "assistant_classes": "classes",
    "class_detail": "classes",
    "class_roster": "classes",
    "assessment_create": "classes",
    "assessment_edit": "classes",
    "assessment_delete": "classes",
    "grade_batch_input": "classes",
    # Grades List & Recap
    "admin_grades": "grades",
    "grade_list": "grades",
    "grade_edit": "grades",
    "student_grades": "grades",
    # Import Excel, Planner & Join Class
    "import_grades_excel": "import",
    "target_planner": "planner",
    "join_class": "join_class",
    # History / Audit
    "grade_history": "history",
}


def sirekap_context(request):
    active_mode = "student"
    unread_notif_count = 0
    recent_notifications = []

    resolver_match = getattr(request, "resolver_match", None)
    url_name = resolver_match.url_name if resolver_match else ""
    nav_section = _NAV_SECTION_BY_URL.get(url_name, "")

    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        if user.is_admin_panel:
            active_mode = "admin"
        elif user.is_dual_role:
            active_mode = request.session.get("active_mode", "assistant")
        elif user.is_asisten_dosen:
            active_mode = "assistant"
        else:
            active_mode = "student"

        if user.has_student_access and not user.is_admin_panel:
            notif_qs = Notification.objects.filter(recipient=user)
            unread_notif_count = notif_qs.filter(is_read=False).count()
            recent_notifications = list(notif_qs[:6])

    return {
        "ACTIVE_MODE": active_mode,
        "NAV_SECTION": nav_section,
        "UNREAD_NOTIFICATION_COUNT": unread_notif_count,
        "RECENT_NOTIFICATIONS": recent_notifications,
        "SIREKAP_TEAM": "OKTO_Kelompok5 — DDP1 A",
    }
