"""Authentication, SSO UI CAS 2.0, and user profile views."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, MockSSOLoginForm, ProfileUpdateForm
from .models import User
from .sso_ui import (
    SSOUIPayload,
    SSOUIError,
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


def _get_service_url(request) -> str:
    configured = getattr(settings, "SSO_UI_SERVICE_URL", "")
    if settings.SSO_UI_MODE == "cas" and configured:
        return configured
    return request.build_absolute_uri(reverse("accounts:sso_callback"))


def login_view(request):
    """Handle standard Django login and display SSO UI entry point."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        request.session["auth_method"] = "django"
        messages.success(
            request,
            f"Selamat datang kembali, {user.display_name} ({user.role_label})!",
        )
        return redirect(_get_safe_redirect_url(request))

    demo_accounts = []
    if settings.SSO_UI_MODE == "mock":
        demo_accounts = list(
            User.objects.filter(is_active=True, is_superuser=False)
            .order_by("role", "first_name")[:6]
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


@require_POST
def logout_view(request):
    """CSRF-protected POST logout supporting optional CAS logout redirect."""
    auth_method = request.session.get("auth_method", "django")
    logout(request)
    messages.info(request, "Anda telah berhasil keluar dari SiRekap.")

    if auth_method == "sso_ui_cas" and settings.SSO_UI_MODE == "cas":
        login_abs_url = request.build_absolute_uri(reverse("accounts:login"))
        return redirect(build_cas_logout_url(login_abs_url))
    return redirect("accounts:login")


def sso_login_view(request):
    """Initiate SSO Universitas Indonesia login flow (live CAS 2.0 or local simulation)."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    next_url = request.GET.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        request.session["sso_next"] = next_url

    if settings.SSO_UI_MODE == "cas":
        service_url = _get_service_url(request)
        return redirect(build_cas_login_url(service_url))

    return redirect("accounts:sso_mock")


def sso_mock_view(request):
    """Local/demo SSO UI simulation portal (disabled automatically in live CAS mode)."""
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
            form.add_error(
                "sso_username",
                f"Akun SSO UI '{sso_username}' tidak ditemukan. Pilih salah satu akun demo di bawah.",
            )
        else:
            ticket = create_mock_sso_ticket(sso_username)
            callback_url = f"{reverse('accounts:sso_callback')}?ticket={ticket}"
            return redirect(callback_url)

    available_accounts = User.objects.filter(
        is_active=True, is_superuser=False
    ).order_by("role", "first_name")

    return render(
        request,
        "accounts/sso_mock.html",
        {
            "form": form,
            "available_accounts": available_accounts,
        },
    )


def sso_callback_view(request):
    """Receive and validate CAS 2.0 ticket (or signed mock ticket) from SSO UI."""
    ticket = request.GET.get("ticket", "").strip()
    if not ticket:
        messages.error(request, "Autentikasi SSO UI dibatalkan atau tiket tidak ditemukan.")
        return redirect("accounts:login")

    try:
        if settings.SSO_UI_MODE == "cas":
            service_url = _get_service_url(request)
            payload: SSOUIPayload = validate_cas_ticket(ticket, service_url)
            auth_method = "sso_ui_cas"
        else:
            payload = validate_mock_sso_ticket(ticket)
            auth_method = "sso_ui_mock"

        user = sync_sso_user(payload)
        if not user.is_active:
            messages.error(request, "Akun Anda sedang dinonaktifkan. Hubungi administrator.")
            return redirect("accounts:login")

        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["auth_method"] = auth_method
        request.session["sso_attributes"] = {
            "username": payload.username,
            "nama": payload.nama,
            "npm": payload.npm,
            "kd_org": payload.kd_org,
            "peran_user": payload.peran_user,
        }
        messages.success(
            request,
            f"Berhasil masuk melalui SSO UI sebagai {user.display_name} ({user.role_label}).",
        )
        next_url = request.session.pop("sso_next", "")
        if next_url and url_has_allowed_host_and_scheme(
            url=next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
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
            "auth_method": request.session.get("auth_method", "django"),
        },
    )
