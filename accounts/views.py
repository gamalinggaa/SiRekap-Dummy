"""Authentication views: Login (NPM/Username/Email), Role-Verified Register, Join Class, Profile."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import (
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.encoding import force_bytes
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from grades.models import ClassRoster, CourseClass
from grades.services import sync_user_enrollments_and_pending_grades

from .forms import (
    JoinClassForm,
    LoginForm,
    ProfileUpdateForm,
    RegisterForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)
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
        sync_info = sync_user_enrollments_and_pending_grades(user)
        added_n = len(sync_info["classes_added"])
        claimed_n = sync_info["grades_claimed"]
        if added_n or claimed_n:
            messages.success(
                request,
                f"Selamat datang, {user.display_name}! {added_n} kelas baru dan {claimed_n} nilai pra-registrasi untuk NPM Anda otomatis terhubung.",
            )
        else:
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
            sync_info = sync_user_enrollments_and_pending_grades(user)
            added_n = len(sync_info["classes_added"])
            claimed_n = sync_info["grades_claimed"]

            if user.is_asisten_dosen and form.matched_assistant_class:
                extra = (
                    f" Selain itu, {added_n} kelas mahasiswa dan {claimed_n} nilai untuk NPM Anda otomatis terhubung."
                    if (added_n or claimed_n)
                    else ""
                )
                messages.success(
                    request,
                    f"Akun Asisten Dosen berhasil diverifikasi untuk kelas {form.matched_assistant_class.class_name}.{extra}",
                )
            elif added_n or claimed_n:
                messages.success(
                    request,
                    f"Akun berhasil dibuat! Sistem otomatis mendeteksi {added_n} kelas dari roster SATU UI / SLCM dan menghubungkan {claimed_n} nilai untuk NPM {user.npm}.",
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
    demo_roster_npm = None
    if settings.DEBUG:
        demo_codes = list(
            CourseClass.objects.all().order_by("code", "class_name").values(
                "class_name", "join_code", "assistant_invite_code"
            )[:5]
        )
        unclaimed = ClassRoster.objects.filter(claimed_user__isnull=True).order_by("npm").first()
        if unclaimed:
            demo_roster_npm = unclaimed.npm

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
            "active_tab": requested_tab,
            "demo_codes": demo_codes,
            "demo_roster_npm": demo_roster_npm,
        },
    )


@require_POST
def logout_view(request):
    """CSRF-protected POST logout."""
    logout(request)
    messages.info(request, "Anda telah keluar dari SiRekap.")
    return redirect("accounts:login")


@login_required
def join_class_view(request):
    """Dedicated Gabung Kelas page (GET) and code enrollment handler (POST)."""
    if request.user.is_admin_panel:
        messages.info(request, "Administrator mengelola seluruh kelas langsung dari Panel Admin.")
        return redirect("dashboard:admin_classes")

    if request.method == "POST":
        form = JoinClassForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Masukkan kode kelas yang valid.")
            return redirect("accounts:join_class")

        raw_code = form.cleaned_data["code"].strip().upper()

        # 1. Assistant invite code — strictly restricted to Asisten Dosen accounts
        if request.user.is_asisten_dosen:
            asst_cls = CourseClass.objects.filter(assistant_invite_code__iexact=raw_code).first()
            if asst_cls is not None:
                if asst_cls.students.filter(pk=request.user.pk).exists():
                    messages.error(
                        request,
                        f"Anda sudah terdaftar sebagai mahasiswa di kelas {asst_cls.class_name}, sehingga tidak dapat menjadi asisten pada kelas yang sama.",
                    )
                    return redirect("accounts:join_class")
                if asst_cls.assistants.filter(pk=request.user.pk).exists():
                    messages.info(
                        request,
                        f"Anda sudah terdaftar sebagai asisten pada kelas {asst_cls.class_name}.",
                    )
                else:
                    asst_cls.assistants.add(request.user)
                    messages.success(
                        request,
                        f"Berhasil bergabung mengampu kelas {asst_cls.class_name} ({asst_cls.name}).",
                    )
                return redirect("grades:class_detail", class_id=asst_cls.id)

        # 2. Student join_code — allowed for Mahasiswa AND kating Asisten Dosen taking other courses
        cls = CourseClass.objects.filter(join_code__iexact=raw_code).first()
        if cls is None:
            if request.user.is_asisten_dosen:
                messages.error(
                    request,
                    f"Kode '{raw_code}' tidak ditemukan. Gunakan kode asisten untuk mengampu kelas, atau kode kelas mahasiswa untuk mengambil mata kuliah lain.",
                )
            else:
                messages.error(
                    request,
                    f"Kode kelas '{raw_code}' tidak ditemukan. Periksa kembali kode dari asisten dosen Anda.",
                )
            return redirect("accounts:join_class")

        if cls.assistants.filter(pk=request.user.pk).exists():
            messages.error(
                request,
                f"Anda adalah asisten dosen di kelas {cls.class_name} sehingga tidak dapat bergabung sebagai mahasiswa di kelas yang sama.",
            )
            return redirect("accounts:join_class")

        if cls.students.filter(pk=request.user.pk).exists():
            messages.info(request, f"Anda sudah terdaftar pada kelas {cls.class_name}.")
        else:
            cls.students.add(request.user)
            sync_user_enrollments_and_pending_grades(request.user)
            messages.success(request, f"Berhasil bergabung ke kelas {cls.class_name} ({cls.name}).")
            if request.user.is_dual_role:
                request.session["active_mode"] = "student"
        return redirect("dashboard:student")

    # GET: Display dedicated Gabung Kelas page with searchable Fasilkom class directory
    query = request.GET.get("q", "").strip()
    classes_qs = CourseClass.objects.all().annotate(
        student_count=Count("students", distinct=True)
    ).order_by("-semester", "code", "class_name")
    if query:
        classes_qs = classes_qs.filter(
            Q(code__icontains=query)
            | Q(name__icontains=query)
            | Q(class_name__icontains=query)
            | Q(lecturer__icontains=query)
            | Q(semester__icontains=query)
        )

    enrolled_ids = set(request.user.enrolled_classes.values_list("id", flat=True))
    assisted_ids = set(request.user.assisted_classes.values_list("id", flat=True))

    catalog_rows = []
    for cls in classes_qs:
        if cls.id in assisted_ids:
            relation = "assistant"
        elif cls.id in enrolled_ids:
            relation = "student"
        else:
            relation = "available"
        catalog_rows.append({"course_class": cls, "relation": relation})

    demo_codes = []
    if settings.DEBUG:
        demo_codes = list(
            CourseClass.objects.all()
            .order_by("code", "class_name")
            .values("class_name", "join_code", "assistant_invite_code")[:5]
        )

    return render(
        request,
        "accounts/join_class.html",
        {
            "form": JoinClassForm(),
            "catalog_rows": catalog_rows,
            "query": query,
            "demo_codes": demo_codes,
        },
    )


@login_required
@require_POST
def leave_class_view(request, class_id: int):
    """Allow an enrolled student (or dual-role kating) to leave a class safely via confirmed POST."""
    course_class = get_object_or_404(CourseClass, pk=class_id)
    next_target = request.POST.get("next", "join_class")
    redirect_name = "accounts:profile" if next_target == "profile" else "accounts:join_class"

    if not course_class.students.filter(pk=request.user.pk).exists():
        messages.warning(request, f"Anda tidak terdaftar sebagai peserta pada kelas {course_class.class_name}.")
        return redirect(redirect_name)

    course_class.students.remove(request.user)
    if request.user.is_asisten_dosen and not request.user.has_student_access:
        request.session["active_mode"] = "assistant"

    messages.info(
        request,
        f"Anda telah keluar dari kelas {course_class.class_name} ({course_class.name}). "
        "Anda dapat bergabung kembali kapan saja menggunakan kode kelas.",
    )
    return redirect(redirect_name)


@login_required
def switch_mode_view(request, mode: str):
    """Switch active workspace view for dual-role kating (Asisten Dosen who also take courses)."""
    if mode == "student" and request.user.has_student_access:
        request.session["active_mode"] = "student"
        return redirect("dashboard:student")
    if mode == "assistant" and request.user.has_assistant_access:
        request.session["active_mode"] = "assistant"
        return redirect("dashboard:assistant")
    return redirect("dashboard:home")


@login_required
def profile_view(request):
    """Display and safely update authenticated user's profile and password."""
    user = request.user
    action = request.POST.get("action", "update_profile") if request.method == "POST" else ""

    if request.method == "POST" and action == "change_password":
        form = ProfileUpdateForm(instance=user)
        password_form = StyledPasswordChangeForm(user=user, data=request.POST)
        if password_form.is_valid():
            updated_user = password_form.save()
            update_session_auth_hash(request, updated_user)
            messages.success(request, "Kata sandi Anda berhasil diperbarui.")
            return redirect("accounts:profile")
    else:
        form = ProfileUpdateForm(request.POST or None, instance=user)
        password_form = StyledPasswordChangeForm(user=user)
        if request.method == "POST" and form.is_valid():
            form.save()
            messages.success(request, "Profil Anda berhasil diperbarui.")
            return redirect("accounts:profile")

    assisted_classes = (
        user.assisted_classes.all().order_by("semester", "code", "class_name")
        if user.has_assistant_access
        else []
    )
    enrolled_classes = (
        user.enrolled_classes.all().order_by("semester", "code", "class_name")
        if user.has_student_access
        else []
    )

    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "password_form": password_form,
            "assisted_classes": assisted_classes,
            "enrolled_classes": enrolled_classes,
            "related_classes": assisted_classes if user.is_asisten_dosen else enrolled_classes,
            "join_class_form": JoinClassForm(),
        },
    )


class SiRekapPasswordResetView(PasswordResetView):
    """Cryptographic forgot-password request view with optional local DEBUG preview link."""

    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/password_reset_email.txt"
    subject_template_name = "accounts/password_reset_subject.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("accounts:password_reset_done")

    def form_valid(self, form):
        response = super().form_valid(form)
        # In local DEBUG mode without SMTP, expose the generated reset URL via session for demo convenience
        if settings.DEBUG and settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend":
            email = (form.cleaned_data.get("email") or "").strip()
            matched_user = User.objects.filter(email__iexact=email, is_active=True).first()
            if matched_user is not None:
                uid = urlsafe_base64_encode(force_bytes(matched_user.pk))
                token = default_token_generator.make_token(matched_user)
                self.request.session["dev_password_reset_url"] = reverse(
                    "accounts:password_reset_confirm",
                    kwargs={"uidb64": uid, "token": token},
                )
            else:
                self.request.session.pop("dev_password_reset_url", None)
        return response


class SiRekapPasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["dev_reset_url"] = (
            self.request.session.pop("dev_password_reset_url", None) if settings.DEBUG else None
        )
        return ctx


class SiRekapPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")


class SiRekapPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"
