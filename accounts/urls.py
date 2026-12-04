from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("join-class/", views.join_class_view, name="join_class"),
    path("leave-class/<int:class_id>/", views.leave_class_view, name="leave_class"),
    path("mode/<str:mode>/", views.switch_mode_view, name="switch_mode"),
    path("profile/", views.profile_view, name="profile"),
    # Lupa Kata Sandi (Cryptographic Password Reset)
    path("password-reset/", views.SiRekapPasswordResetView.as_view(), name="password_reset"),
    path("password-reset/sent/", views.SiRekapPasswordResetDoneView.as_view(), name="password_reset_done"),
    path(
        "password-reset/<uidb64>/<token>/",
        views.SiRekapPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        views.SiRekapPasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
]
