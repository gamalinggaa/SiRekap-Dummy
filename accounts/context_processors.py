"""Global template context processor for SiRekap metadata."""

from django.conf import settings


def sirekap_context(request):
    return {
        "SSO_UI_MODE": getattr(settings, "SSO_UI_MODE", "mock"),
        "GOOGLE_OAUTH_ENABLED": getattr(settings, "GOOGLE_OAUTH_ENABLED", False),
        "SIREKAP_TEAM": "OKTO_Kelompok5 — DDP1 A",
    }
