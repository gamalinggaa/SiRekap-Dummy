from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "username",
        "display_name",
        "npm",
        "role",
        "sso_username",
        "is_sso_linked",
        "is_active",
    )
    list_filter = ("role", "is_sso_linked", "is_active", "fakultas")
    search_fields = ("username", "first_name", "last_name", "npm", "sso_username", "email")
    ordering = ("role", "first_name", "username")

    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Informasi Akademik & SSO UI",
            {
                "fields": (
                    "role",
                    "npm",
                    "sso_username",
                    "is_sso_linked",
                    "fakultas",
                    "program_studi",
                    "angkatan",
                    "bio",
                )
            },
        ),
    )

    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (
            "Informasi Akademik & SSO UI",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "npm",
                    "sso_username",
                    "is_sso_linked",
                )
            },
        ),
    )
