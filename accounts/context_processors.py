"""Global template context processor for SiRekap metadata."""

from django.conf import settings


def sirekap_context(request):
    active_mode = "student"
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

    return {
        "ACTIVE_MODE": active_mode,
        "SIREKAP_TEAM": "OKTO_Kelompok5 — DDP1 A",
    }
