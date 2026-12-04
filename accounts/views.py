"""Authentication views: Login, Register, Google OAuth 2.0 (+ demo mode), and Profile."""

import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (
    GoogleDemoLoginForm,
    LoginForm,
    MockSSOLoginForm,
    ProfileUpdateForm,
    RegisterForm,
)
from .google_auth import (
    GoogleAuthError,
    GoogleUserPayload,
    build_google_auth_url,
    exchange_google_code,
    sync_google_user,
)
from .models import User
from .sso_ui import (
    SSOUIError,
    SSOUIPayload,
    build_cas_login_url,
    build_cas_logout_url,
    create_mock_sso_ticket,
    sync_sso_user,
    validate_cas_ticket,
    validate_mock_sso_ticket,
)


def _get_safe_redirect_url(request, fallback_name: str = "dashboard:home") -> str:
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return reverse(fallback_name)


def _get_google_redirect_uri(request) -> str:
    configured = getattr(settings, "GOOGLE_OAUTH_REDIRECT_URI", "")
    if configured:
        return configured
    return request.build_absolute_uri(reverse("accounts:google_callback"))


def _get_service_url(request) -> str:
    configured = getattr(settings, "SSO_UI_SERVICE_URL", "")
    if settings.SSO_UI_MODE == "cas" and configured:
        return configured
    return request.build_absolute_uri(reverse("accounts:sso_callback"))


def login_view(request):
    """Simple, focused login with Google Sign-In and local credentials."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        request.session["auth_method"] = "local"
        messages.success(request, f"Selamat datang, {user.display_name}.")
        return redirect(_get_safe_redirect_url(request))

    demo_accounts = []
    if settings.DEBUG:
        demo_accounts = list(
            User.objects.filter(is_active=True)
            .order_by("-is_superuser", "role", "first_name")[:6]
        )

    return render(
        request,
        "accounts/login.html",
        {
            "form": form,
            "next": request.GET.get("next", ""),
            "demo_accounts": demo_accounts,
        },
    )


def register_view(request):
    """Self-registration for new Mahasiswa accounts."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["auth_method"] = "local"
        messages.success(
            request,
            f"Akun berhasil dibuat. Selamat datang di SiRekap, {user.display_name}!",
        )
        return redirect("dashboard:home")

    return render(request, "accounts/register.html", {"form": form})


@require_POST
def logout_view(request):
    """CSRF-protected POST logout."""
    auth_method = request.session.get("auth_method", "local")
    logout(request)
    messages.info(request, "Anda telah keluar dari SiRekap.")

    if auth_method == "sso_ui_cas" and settings.SSO_UI_MODE == "cas":
        login_abs_url = request.build_absolute_uri(reverse("accounts:login"))
        return redirect(build_cas_logout_url(login_abs_url))
    return redirect("accounts:login")


def google_login_view(request):
    """Start Google OAuth 2.0 flow (or open local demo chooser if keys not set yet)."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    next_url = request.GET.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        request.session["oauth_next"] = next_url

    if getattr(settings, "GOOGLE_OAUTH_ENABLED", False):
        state = secrets.token_urlsafe(32)
        request.session["google_oauth_state"] = state
        redirect_uri = _get_google_redirect_uri(request)
        return redirect(build_google_auth_url(redirect_uri, state))

    return redirect("accounts:google_demo")


def google_callback_view(request):
    """Handle Google OAuth 2.0 callback with strict CSRF state validation."""
    if not getattr(settings, "GOOGLE_OAUTH_ENABLED", False):
        raise Http404("Google OAuth belum dikonfigurasi.")

    error = request.GET.get("error")
    if error:
        messages.error(request, "Masuk dengan Google dibatalkan.")
        return redirect("accounts:login")

    expected_state = request.session.pop("google_oauth_state", None)
    received_state = request.GET.get("state", "")
    if not expected_state or not secrets.compare_digest(expected_state, received_state):
        messages.error(request, "Sesi Google OAuth tidak valid atau kedaluwarsa. Coba lagi.")
        return redirect("accounts:login")

    code = request.GET.get("code", "").strip()
    try:
        payload = exchange_google_code(code, _get_google_redirect_uri(request))
        user = sync_google_user(payload)
        if not user.is_active:
            messages.error(request, "Akun Anda sedang dinonaktifkan. Hubungi administrator.")
            return redirect("accounts:login")

        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["auth_method"] = "google"
        messages.success(request, f"Berhasil masuk dengan Google sebagai {user.display_name}.")
        next_url = request.session.pop("oauth_next", "")
        if next_url and url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect("dashboard:home")
    except GoogleAuthError as exc:
        messages.error(request, str(exc))
        return redirect("accounts:login")


def google_demo_view(request):
    """Local Google account chooser when GOOGLE_OAUTH_CLIENT_ID is not yet configured."""
    if getattr(settings, "GOOGLE_OAUTH_ENABLED", False):
        raise Http404("Gunakan Google OAuth live.")

    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = GoogleDemoLoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        full_name = form.cleaned_data.get("full_name", "").strip()
        parts = full_name.split() if full_name else []
        first_name = parts[0] if parts else ""
        last_name = " ".join(parts[1:]) if len(parts) > 1 else ""

        payload = GoogleUserPayload(
            sub=f"demo-google-{email}",
            email=email,
            first_name=first_name,
            last_name=last_name,
            email_verified=True,
        )
        user = sync_google_user(payload)
        if not user.is_active:
            messages.error(request, "Akun Anda sedang dinonaktifkan.")
            return redirect("accounts:login")

        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["auth_method"] = "google_demo"
        messages.success(request, f"Masuk dengan Google sebagai {user.display_name}.")
        return redirect("dashboard:home")

    quick_accounts = User.objects.filter(is_active=True).exclude(email="").order_by(
        "-is_superuser", "role", "first_name"
    )
    return render(
        request,
        "accounts/google_demo.html",
        {"form": form, "quick_accounts": quick_accounts},
    )


# Optional SSO UI endpoints retained for backward compatibility
def sso_login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    if settings.SSO_UI_MODE == "cas":
        return redirect(build_cas_login_url(_get_service_url(request)))
    return redirect("accounts:sso_mock")


def sso_mock_view(request):
    if settings.SSO_UI_MODE != "mock":
        raise Http404("Mode simulasi SSO UI tidak aktif.")
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = MockSSOLoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        sso_username = form.cleaned_data["sso_username"].strip().lower()
        exists = (
            User.objects.filter(is_active=True, sso_username__iexact=sso_username).exists()
            or User.objects.filter(is_active=True, username__iexact=sso_username).exists()
        )
        if not exists:
            form.add_error("sso_username", f"Akun '{sso_username}' tidak ditemukan.")
        else:
            ticket = create_mock_sso_ticket(sso_username)
            return redirect(f"{reverse('accounts:sso_callback')}?ticket={ticket}")

    available_accounts = User.objects.filter(is_active=True).order_by(
        "-is_superuser", "role", "first_name"
    )
    return render(
        request,
        "accounts/sso_mock.html",
        {"form": form, "available_accounts": available_accounts},
    )


def sso_callback_view(request):
    ticket = request.GET.get("ticket", "").strip()
    if not ticket:
        messages.error(request, "Autentikasi SSO UI dibatalkan.")
        return redirect("accounts:login")
    try:
        if settings.SSO_UI_MODE == "cas":
            payload: SSOUIPayload = validate_cas_ticket(ticket, _get_service_url(request))
            auth_method = "sso_ui_cas"
        else:
            payload = validate_mock_sso_ticket(ticket)
            auth_method = "sso_ui_mock"

        user = sync_sso_user(payload)
        if not user.is_active:
            messages.error(request, "Akun Anda sedang dinonaktifkan.")
            return redirect("accounts:login")
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["auth_method"] = auth_method
        return redirect("dashboard:home")
    except SSOUIError as exc:
        messages.error(request, str(exc))
        return redirect("accounts:login")


@login_required
def profile_view(request):
    """Display and safely update authenticated user's profile."""
    user = request.user
    form = ProfileUpdateForm(request.POST or None, instance=user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profil Anda berhasil diperbarui.")
        return redirect("accounts:profile")

    if user.is_asisten_dosen:
        related_classes = user.assisted_classes.all().order_by("code", "class_name")
    else:
        related_classes = user.enrolled_classes.all().order_by("code", "class_name")

    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "related_classes": related_classes,
            "auth_method": request.session.get("auth_method", "local"),
        },
    )
