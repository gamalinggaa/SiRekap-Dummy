from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "username",
        "display_name",
        "npm",
        "angkatan",
        "role",
        "is_active",
    )
    list_filter = ("role", "angkatan", "is_active", "fakultas")
    search_fields = ("username", "first_name", "last_name", "npm", "email")
    ordering = ("role", "first_name", "username")

    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Informasi Akademik Fasilkom UI",
            {
                "fields": (
                    "role",
                    "npm",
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
            "Informasi Akademik Fasilkom UI",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "npm",
                    "angkatan",
                )
            },
        ),
    )
