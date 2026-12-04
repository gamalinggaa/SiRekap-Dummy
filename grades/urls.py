from django.urls import path

from . import views

app_name = "grades"

urlpatterns = [
    # Mahasiswa
    path("my-grades/", views.student_grades_view, name="student_grades"),
    # Asisten Dosen — Kelas, Roster SATU UI / SLCM & Komponen Penilaian (Kuis, UTS, UAS, Tugas)
    path("classes/", views.assistant_class_list_view, name="assistant_classes"),
    path("classes/<int:class_id>/", views.class_detail_view, name="class_detail"),
    path("classes/<int:class_id>/roster/", views.class_roster_view, name="class_roster"),
    path(
        "classes/<int:class_id>/roster/template/",
        views.class_roster_template_view,
        name="class_roster_template",
    ),
    path(
        "classes/<int:class_id>/roster/<int:roster_id>/delete/",
        views.class_roster_delete_view,
        name="class_roster_delete",
    ),
    path(
        "classes/<int:class_id>/assessments/create/",
        views.assessment_create_view,
        name="assessment_create",
    ),
    path(
        "assessments/<int:assessment_id>/edit/",
        views.assessment_edit_view,
        name="assessment_edit",
    ),
    path(
        "assessments/<int:assessment_id>/delete/",
        views.assessment_delete_view,
        name="assessment_delete",
    ),
    path(
        "assessments/<int:assessment_id>/grades/",
        views.grade_batch_input_view,
        name="grade_batch_input",
    ),
    # Asisten Dosen — Daftar, Pencarian, Edit & Hapus Nilai
    path("manage/", views.grade_list_view, name="grade_list"),
    path("manage/<int:grade_id>/edit/", views.grade_edit_view, name="grade_edit"),
    path("manage/<int:grade_id>/delete/", views.grade_delete_view, name="grade_delete"),
    # Riwayat Perubahan Nilai (Role-scoped) & Notifikasi Ringan
    path("history/", views.grade_history_view, name="grade_history"),
    path(
        "notifications/<int:notification_id>/open/",
        views.notification_open_view,
        name="notification_open",
    ),
    path(
        "notifications/read-all/",
        views.notifications_mark_all_read_view,
        name="notifications_read_all",
    ),
]
