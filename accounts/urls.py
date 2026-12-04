from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("join-class/", views.join_class_view, name="join_class"),
    path("mode/<str:mode>/", views.switch_mode_view, name="switch_mode"),
    path("profile/", views.profile_view, name="profile"),
]
