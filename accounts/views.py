"""Authentication views: Login (NPM/Username/Email), Role-Verified Register, Join Class, Profile."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from grades.models import CourseClass

from .forms import JoinClassForm, LoginForm, ProfileUpdateForm, RegisterForm
from .models import User


def _get_safe_redirect_url(request, fallback_name: str = "dashboard:home") -> str:
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return reverse(fallback_name)


def login_view(request):
    """Focused login using NPM, Username, or Email + Password."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        messages.success(request, f"Selamat datang kembali, {user.display_name}.")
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
    """Register as Mahasiswa (with NPM) or Asisten Dosen (with verified class invite code)."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    requested_tab = request.POST.get("account_type") or request.GET.get("role") or User.Role.MAHASISWA
    if requested_tab not in {User.Role.MAHASISWA, User.Role.ASISTEN_DOSEN}:
        requested_tab = User.Role.MAHASISWA

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            if user.is_asisten_dosen and form.matched_assistant_class:
                messages.success(
                    request,
                    f"Akun Asisten Dosen berhasil diverifikasi dan terhubung ke kelas {form.matched_assistant_class.class_name}.",
                )
            elif form.matched_student_class:
                messages.success(
                    request,
                    f"Akun Mahasiswa berhasil dibuat dan bergabung ke kelas {form.matched_student_class.class_name}.",
                )
            else:
                messages.success(
                    request,
                    f"Akun berhasil dibuat. Selamat datang di SiRekap, {user.display_name}!",
                )
            return redirect("dashboard:home")
    else:
        form = RegisterForm(initial={"account_type": requested_tab})

    demo_codes = []
    if settings.DEBUG:
        demo_codes = list(
            CourseClass.objects.all().order_by("code", "class_name").values(
                "class_name", "join_code", "assistant_invite_code"
            )[:3]
        )

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
            "active_tab": requested_tab,
            "demo_codes": demo_codes,
        },
    )


@require_POST
def logout_view(request):
    """CSRF-protected POST logout."""
    logout(request)
    messages.info(request, "Anda telah keluar dari SiRekap.")
    return redirect("accounts:login")


@login_required
@require_POST
def join_class_view(request):
    """Allow logged-in Mahasiswa (via join_code) or Asisten Dosen (via assistant_invite_code) to join a class."""
    form = JoinClassForm(request.POST)
    fallback = "grades:assistant_classes" if request.user.is_asisten_dosen else "dashboard:student"
    if not form.is_valid():
        messages.error(request, "Masukkan kode kelas yang valid.")
        return redirect(fallback)

    raw_code = form.cleaned_data["code"].strip().upper()

    if request.user.is_asisten_dosen:
        cls = CourseClass.objects.filter(assistant_invite_code__iexact=raw_code).first()
        if cls is None:
            messages.error(
                request,
                f"Kode undangan asisten '{raw_code}' tidak ditemukan. Pastikan Anda memakai kode asisten resmi.",
            )
            return redirect(fallback)
        if cls.assistants.filter(pk=request.user.pk).exists():
            messages.info(request, f"Anda sudah terdaftar sebagai asisten pada kelas {cls.class_name}.")
        else:
            cls.assistants.add(request.user)
            messages.success(request, f"Berhasil bergabung mengampu kelas {cls.class_name} ({cls.name}).")
        return redirect("grades:class_detail", class_id=cls.id)

    # Mahasiswa path: only matches CourseClass.join_code (never grants assistant access)
    cls = CourseClass.objects.filter(join_code__iexact=raw_code).first()
    if cls is None:
        messages.error(
            request,
            f"Kode kelas '{raw_code}' tidak ditemukan. Periksa kembali kode dari asisten dosen Anda.",
        )
        return redirect(fallback)

    if cls.students.filter(pk=request.user.pk).exists():
        messages.info(request, f"Anda sudah terdaftar pada kelas {cls.class_name}.")
    else:
        cls.students.add(request.user)
        messages.success(request, f"Berhasil bergabung ke kelas {cls.class_name} ({cls.name}).")
    return redirect("dashboard:student")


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
            "join_class_form": JoinClassForm(),
        },
    )
