"""Security middleware for SiRekap (hardened HTTP headers & private cache control)."""

from django.conf import settings


class SecurityHeadersMiddleware:
    """Attach browser security headers (CSP, Permissions-Policy, Cache-Control)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Restrict powerful browser features that SiRekap does not need
        response.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
        )

        # Strict CSP without unsafe-inline / unsafe-eval for scripts
        # Note: Django admin uses inline styles/scripts, so apply strict CSP to app routes
        if not request.path.startswith("/admin/"):
            cas_origin = getattr(settings, "SSO_UI_CAS_ORIGIN", "https://sso.ui.ac.id")
            csp_directives = [
                "default-src 'self'",
                "script-src 'self' https://cdn.jsdelivr.net",
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com",
                "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com data:",
                "img-src 'self' data:",
                "connect-src 'self'",
                "object-src 'none'",
                "base-uri 'self'",
                f"form-action 'self' https://accounts.google.com {cas_origin}",
                "frame-ancestors 'none'",
            ]
            response.setdefault("Content-Security-Policy", "; ".join(csp_directives))

        # Prevent shared/browser caching of authenticated grade pages
        if getattr(request, "user", None) and request.user.is_authenticated:
            if not response.has_header("Cache-Control"):
                response["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
                response["Pragma"] = "no-cache"

        return response
