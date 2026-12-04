from django.urls import path

from . import views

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
]
