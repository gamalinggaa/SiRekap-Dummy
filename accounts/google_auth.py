"""
Google OAuth 2.0 (OpenID Connect) integration for SiRekap.

- Live mode (when GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET are set in .env):
  Redirects to Google's official OAuth 2.0 consent screen, verifies CSRF state, exchanges
  the authorization code for tokens, and fetches verified OpenID userinfo.
- Local demo mode (when credentials are not configured yet):
  Provides a quick local Google account picker so testers can experience Google Sign-In
  immediately without setting up Google Cloud Console credentials first.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from urllib.parse import urlencode

from django.conf import settings
from django.db import transaction
import requests

from .models import User

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"


class GoogleAuthError(Exception):
    """Raised when Google OAuth authentication fails."""


@dataclass(frozen=True)
class GoogleUserPayload:
    sub: str
    email: str
    first_name: str = ""
    last_name: str = ""
    email_verified: bool = True


def build_google_auth_url(redirect_uri: str, state: str) -> str:
    """Build Google OAuth 2.0 authorization URL with CSRF state token."""
    params = {
        "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}"


def exchange_google_code(code: str, redirect_uri: str) -> GoogleUserPayload:
    """Exchange Google authorization code for access token and fetch verified userinfo."""
    if not code:
        raise GoogleAuthError("Kode otorisasi Google tidak ditemukan.")

    try:
        token_resp = requests.post(
            GOOGLE_TOKEN_ENDPOINT,
            data={
                "code": code,
                "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
                "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        token_resp.raise_for_status()
        access_token = token_resp.json().get("access_token")
        if not access_token:
            raise GoogleAuthError("Token akses Google tidak diterima.")

        info_resp = requests.get(
            GOOGLE_USERINFO_ENDPOINT,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        info_resp.raise_for_status()
        data = info_resp.json()
    except requests.RequestException as exc:
        raise GoogleAuthError(
            "Gagal terhubung ke layanan Google Sign-In. Silakan coba lagi."
        ) from exc

    sub = str(data.get("sub", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    email_verified = bool(data.get("email_verified", False))
    if not sub or not email:
        raise GoogleAuthError("Profil akun Google tidak lengkap (email tidak tersedia).")
    if not email_verified:
        raise GoogleAuthError("Email Google Anda belum terverifikasi.")

    given = str(data.get("given_name", "")).strip()
    family = str(data.get("family_name", "")).strip()
    if not given and data.get("name"):
        parts = str(data["name"]).strip().split()
        given = parts[0]
        family = " ".join(parts[1:]) if len(parts) > 1 else ""

    return GoogleUserPayload(
        sub=sub,
        email=email,
        first_name=given,
        last_name=family,
        email_verified=True,
    )


def _generate_unique_username(email: str) -> str:
    prefix = email.split("@")[0].lower()
    base = re.sub(r"[^a-z0-9._-]", "", prefix)[:28] or "mahasiswa"
    candidate = base
    suffix = 1
    while User.objects.filter(username__iexact=candidate).exists():
        candidate = f"{base}{suffix}"
        suffix += 1
    return candidate


@transaction.atomic
def sync_google_user(payload: GoogleUserPayload) -> User:
    """
    Match or provision a local User from verified Google OAuth claims.
    Security guarantee: newly created accounts always default to Role.MAHASISWA
    and never self-elevate to Asisten Dosen or Admin.
    """
    email = payload.email.strip().lower()
    user = User.objects.filter(google_sub=payload.sub).first()

    if user is None:
        user = User.objects.filter(email__iexact=email).first()

    if user is None:
        username = _generate_unique_username(email)
        user = User(
            username=username,
            email=email,
            first_name=payload.first_name or username,
            last_name=payload.last_name,
            google_sub=payload.sub,
            is_google_linked=True,
            role=User.Role.MAHASISWA,
            fakultas="Fakultas Ilmu Komputer",
            program_studi="Ilmu Komputer",
        )
        user.set_unusable_password()
        user.save()
        return user

    changed_fields = []
    if not user.google_sub:
        user.google_sub = payload.sub
        changed_fields.append("google_sub")
    if not user.is_google_linked:
        user.is_google_linked = True
        changed_fields.append("is_google_linked")
    if payload.first_name and not user.first_name:
        user.first_name = payload.first_name
        changed_fields.append("first_name")
    if payload.last_name and not user.last_name:
        user.last_name = payload.last_name
        changed_fields.append("last_name")

    if changed_fields:
        user.save(update_fields=changed_fields)
    return user
