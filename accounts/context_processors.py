"""Global template context processor for SiRekap metadata and lightweight notifications."""

from grades.models import Notification


def sirekap_context(request):
    active_mode = "student"
    unread_notif_count = 0
    recent_notifications = []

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
        "UNREAD_NOTIFICATION_COUNT": unread_notif_count,
        "RECENT_NOTIFICATIONS": recent_notifications,
        "SIREKAP_TEAM": "OKTO_Kelompok5 — DDP1 A",
    }
