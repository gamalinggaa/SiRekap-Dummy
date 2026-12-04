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
    """Restrict view exclusively to Mahasiswa accounts."""
    return role_required(User.Role.MAHASISWA)(view_func)


def asisten_required(view_func):
    """Restrict view exclusively to Asisten Dosen accounts."""
    return role_required(User.Role.ASISTEN_DOSEN)(view_func)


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

