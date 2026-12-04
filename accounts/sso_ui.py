"""
Integrasi SSO Universitas Indonesia (CAS 2.0) untuk SiRekap.

Mendukung dua mode:
1. 'cas'  : Autentikasi langsung ke https://sso.ui.ac.id/cas2/ via CAS 2.0 serviceValidate XML.
2. 'mock' : Portal simulasi SSO UI lokal menggunakan Django TimestampSigner untuk demo & testing.

Sesuai desain sistem SiRekap, peran pengguna (mahasiswa / asisten_dosen) selalu ditentukan
berdasarkan data di database lokal agar tidak dapat dimanipulasi dari sisi klien.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

from django.conf import settings
from django.core import signing
from django.db import transaction
import requests

from .models import User

CAS_NS = {"cas": "http://www.yale.edu/tp/cas"}
MOCK_TICKET_PREFIX = "MOCK-ST-"
MOCK_TICKET_SALT = "sirekap.sso.ui.mock.ticket"
MOCK_TICKET_MAX_AGE = 300  # 5 minutes


class SSOUIError(Exception):
    """Raised when SSO UI authentication or ticket validation fails."""


@dataclass(frozen=True)
class SSOUIPayload:
    username: str
    nama: str = ""
    npm: str = ""
    kd_org: str = ""
    peran_user: str = "mahasiswa"


def build_cas_login_url(service_url: str) -> str:
    """Build redirect URL to SSO UI CAS 2.0 login endpoint."""
    base_url = settings.SSO_UI_CAS_URL.rstrip("/") + "/login"
    return f"{base_url}?{urlencode({'service': service_url})}"


def build_cas_logout_url(service_url: str) -> str:
    """Build redirect URL to SSO UI CAS 2.0 logout endpoint."""
    base_url = settings.SSO_UI_CAS_URL.rstrip("/") + "/logout"
    return f"{base_url}?{urlencode({'url': service_url})}"


def parse_cas2_xml(xml_text: str) -> SSOUIPayload:
    """
    Parse CAS 2.0 serviceValidate XML response securely.
    Rejects DOCTYPE/ENTITY declarations to guard against XML External Entity (XXE) attacks.
    """
    if not xml_text or not xml_text.strip():
        raise SSOUIError("Respons dari server SSO UI kosong.")

    upper = xml_text.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise SSOUIError("Respons XML SSO UI tidak valid atau tidak aman.")

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise SSOUIError("Gagal mem-parsing respons XML dari SSO UI.") from exc

    failure = root.find("cas:authenticationFailure", CAS_NS)
    if failure is not None:
        code = failure.attrib.get("code", "INVALID_TICKET")
        detail = (failure.text or "Tiket SSO UI tidak valid atau kedaluwarsa.").strip()
        raise SSOUIError(f"Autentikasi SSO UI ditolak ({code}): {detail}")

    success = root.find("cas:authenticationSuccess", CAS_NS)
    if success is None:
        raise SSOUIError("Respons SSO UI tidak memuat status autentikasi yang valid.")

    user_el = success.find("cas:user", CAS_NS)
    if user_el is None or not (user_el.text and user_el.text.strip()):
        raise SSOUIError("Username SSO UI tidak ditemukan pada respons CAS.")

    attrs = success.find("cas:attributes", CAS_NS)

    def _attr(tag: str, default: str = "") -> str:
        if attrs is None:
            return default
        el = attrs.find(f"cas:{tag}", CAS_NS)
        if el is None or el.text is None:
            return default
        return el.text.strip()

    return SSOUIPayload(
        username=user_el.text.strip().lower(),
        nama=_attr("nama"),
        npm=_attr("npm") or _attr("nip"),
        kd_org=_attr("kd_org"),
        peran_user=_attr("peran_user", "mahasiswa").lower(),
    )


def validate_cas_ticket(ticket: str, service_url: str) -> SSOUIPayload:
    """Validate a CAS 2.0 service ticket against sso.ui.ac.id/cas2/serviceValidate."""
    if not ticket:
        raise SSOUIError("Tiket CAS tidak ditemukan.")

    validate_url = settings.SSO_UI_CAS_URL.rstrip("/") + "/serviceValidate"
    try:
        response = requests.get(
            validate_url,
            params={"ticket": ticket, "service": service_url},
            timeout=getattr(settings, "SSO_UI_TIMEOUT", 10),
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise SSOUIError(
            "Tidak dapat terhubung ke server SSO Universitas Indonesia. Silakan coba lagi."
        ) from exc

    return parse_cas2_xml(response.text)


def create_mock_sso_ticket(sso_username: str) -> str:
    """Generate a signed short-lived CAS-like ticket for local/demo SSO UI simulation."""
    signer = signing.TimestampSigner(salt=MOCK_TICKET_SALT)
    signed = signer.sign(sso_username.strip().lower())
    return f"{MOCK_TICKET_PREFIX}{signed}"


def validate_mock_sso_ticket(ticket: str) -> SSOUIPayload:
    """Validate a signed mock SSO ticket and build an SSOUIPayload from local user records."""
    if not ticket or not ticket.startswith(MOCK_TICKET_PREFIX):
        raise SSOUIError("Format tiket simulasi SSO UI tidak valid.")

    raw_signed = ticket[len(MOCK_TICKET_PREFIX) :]
    signer = signing.TimestampSigner(salt=MOCK_TICKET_SALT)
    try:
        sso_username = signer.unsign(raw_signed, max_age=MOCK_TICKET_MAX_AGE)
    except signing.SignatureExpired as exc:
        raise SSOUIError("Tiket simulasi SSO UI telah kedaluwarsa. Silakan login ulang.") from exc
    except signing.BadSignature as exc:
        raise SSOUIError("Tiket simulasi SSO UI tidak sah.") from exc

    existing = (
        User.objects.filter(sso_username__iexact=sso_username).first()
        or User.objects.filter(username__iexact=sso_username).first()
    )
    if existing is None:
        raise SSOUIError(
            f"Akun SSO UI '{sso_username}' belum terdaftar di database lokal SiRekap."
        )

    return SSOUIPayload(
        username=existing.sso_username or existing.username,
        nama=existing.display_name,
        npm=existing.npm or "",
        peran_user=existing.role,
    )


def _split_full_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


@transaction.atomic
def sync_sso_user(payload: SSOUIPayload) -> User:
    """
    Find or provision a local User from validated SSO UI attributes.

    Security note:
    - Existing users keep their database-defined role (e.g. asisten_dosen or mahasiswa).
    - Newly provisioned SSO users always default to Role.MAHASISWA so external claims
      cannot self-elevate into Asisten Dosen without administrator assignment.
    """
    sso_uname = payload.username.strip().lower()
    user = User.objects.filter(sso_username__iexact=sso_uname).first()

    if user is None and payload.npm:
        user = User.objects.filter(npm=payload.npm).first()

    if user is None:
        user = User.objects.filter(username__iexact=sso_uname).first()

    if user is None:
        first_name, last_name = _split_full_name(payload.nama)
        user = User(
            username=sso_uname,
            sso_username=sso_uname,
            first_name=first_name,
            last_name=last_name,
            email=f"{sso_uname}@ui.ac.id",
            npm=payload.npm or None,
            role=User.Role.MAHASISWA,
            is_sso_linked=True,
        )
        user.set_unusable_password()
        user.save()
        return user

    updated_fields = []
    if not user.sso_username:
        user.sso_username = sso_uname
        updated_fields.append("sso_username")
    if not user.is_sso_linked:
        user.is_sso_linked = True
        updated_fields.append("is_sso_linked")
    if payload.nama and not user.get_full_name().strip():
        first_name, last_name = _split_full_name(payload.nama)
        user.first_name = first_name
        user.last_name = last_name
        updated_fields.extend(["first_name", "last_name"])
    if payload.npm and not user.npm:
        if not User.objects.exclude(pk=user.pk).filter(npm=payload.npm).exists():
            user.npm = payload.npm
            updated_fields.append("npm")

    if updated_fields:
        user.save(update_fields=updated_fields)

    return user
