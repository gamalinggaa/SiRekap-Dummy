from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("sso/login/", views.sso_login_view, name="sso_login"),
    path("sso/mock/", views.sso_mock_view, name="sso_mock"),
    path("sso/callback/", views.sso_callback_view, name="sso_callback"),
    path("profile/", views.profile_view, name="profile"),
]
