"""Server-side RBAC decorators for SiRekap (OWASP A01 defense)."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import User


def role_required(*allowed_roles):
    """Ensure the authenticated user holds one of the allowed database roles."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if request.user.role not in allowed_roles:
                raise PermissionDenied(
                    "Anda tidak memiliki hak akses untuk membuka halaman ini."
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


def mahasiswa_required(view_func):
    """Allow Mahasiswa accounts and dual-role kating (Asisten Dosen enrolled in student courses)."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.has_student_access:
            raise PermissionDenied(
                "Anda tidak memiliki hak akses untuk membuka halaman mahasiswa ini."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def asisten_required(view_func):
    """Restrict view exclusively to Asisten Dosen accounts."""
    return role_required(User.Role.ASISTEN_DOSEN)(view_func)


def asisten_or_admin_required(view_func):
    """Allow Asisten Dosen or SiRekap Administrator accounts (further scoped per class in view)."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (request.user.is_asisten_dosen or request.user.is_admin_panel):
            raise PermissionDenied(
                "Halaman ini khusus untuk Asisten Dosen atau Administrator SiRekap."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def admin_required(view_func):
    """Restrict view exclusively to SiRekap Administrator accounts (is_staff/is_superuser)."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied(
                "Halaman ini khusus untuk Administrator SiRekap."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped

