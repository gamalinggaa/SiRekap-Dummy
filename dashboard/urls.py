from django.urls import path

from . import admin_views, views

app_name = "dashboard"

urlpatterns = [
    path("", views.home_redirect_view, name="home"),
    path("dashboard/student/", views.student_dashboard_view, name="student"),
    path("dashboard/assistant/", views.assistant_dashboard_view, name="assistant"),
    path("planner/", views.target_planner_view, name="target_planner"),
    path("excel/export/personal/", views.export_student_excel_view, name="export_student_excel"),
    path(
        "excel/export/class/<int:class_id>/",
        views.export_class_excel_view,
        name="export_class_excel",
    ),
    path(
        "excel/template/<int:class_id>/",
        views.download_import_template_view,
        name="download_import_template",
    ),
    path("excel/import/", views.import_grades_excel_view, name="import_grades_excel"),
    # Integrated SiRekap Admin Panel (no separate Django Admin needed)
    path("panel-admin/", admin_views.admin_overview_view, name="admin_overview"),
    path("panel-admin/users/", admin_views.admin_users_view, name="admin_users"),
    path("panel-admin/users/create/", admin_views.admin_user_create_view, name="admin_user_create"),
    path(
        "panel-admin/users/<int:user_id>/edit/",
        admin_views.admin_user_edit_view,
        name="admin_user_edit",
    ),
    path(
        "panel-admin/users/<int:user_id>/delete/",
        admin_views.admin_user_delete_view,
        name="admin_user_delete",
    ),
    path("panel-admin/classes/", admin_views.admin_classes_view, name="admin_classes"),
    path(
        "panel-admin/classes/create/",
        admin_views.admin_class_create_view,
        name="admin_class_create",
    ),
    path(
        "panel-admin/classes/<int:class_id>/edit/",
        admin_views.admin_class_edit_view,
        name="admin_class_edit",
    ),
    path(
        "panel-admin/classes/<int:class_id>/delete/",
        admin_views.admin_class_delete_view,
        name="admin_class_delete",
    ),
    path(
        "panel-admin/classes/<int:class_id>/export/",
        admin_views.admin_export_class_excel_view,
        name="admin_export_class_excel",
    ),
    path("panel-admin/grades/", admin_views.admin_grades_monitor_view, name="admin_grades"),
]

