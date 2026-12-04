from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    # Google OAuth 2.0 (+ local demo mode)
    path("google/login/", views.google_login_view, name="google_login"),
    path("google/callback/", views.google_callback_view, name="google_callback"),
    path("google/demo/", views.google_demo_view, name="google_demo"),
    # Optional SSO UI routes
    path("sso/login/", views.sso_login_view, name="sso_login"),
    path("sso/mock/", views.sso_mock_view, name="sso_mock"),
    path("sso/callback/", views.sso_callback_view, name="sso_callback"),
    path("profile/", views.profile_view, name="profile"),
]
