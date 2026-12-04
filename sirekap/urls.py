"""URL configuration for SiRekap project."""

from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "SiRekap — Administrasi Sistem"
admin.site.site_title = "SiRekap Admin"
admin.site.index_title = "Pengelolaan Pengguna, Kelas, dan Nilai"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("grades/", include("grades.urls")),
    path("", include("dashboard.urls")),
]
