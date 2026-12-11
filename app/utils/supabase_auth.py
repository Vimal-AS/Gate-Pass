from typing import Any
from flask import current_app
import requests


def is_supabase_enabled() -> bool:
    """Return True when Supabase Auth credentials are configured and active."""
    provider = (current_app.config.get("AUTH_PROVIDER") or "auto").strip().lower()
    if provider == "local":
        return False
    url = (current_app.config.get("SUPABASE_URL") or "").strip()
    anon_key = (current_app.config.get("SUPABASE_ANON_KEY") or "").strip()
    return bool(url and anon_key)


def _base_headers(token: str | None = None, use_service_role: bool = False) -> dict[str, str]:
    api_key = (
        current_app.config.get("SUPABASE_SERVICE_ROLE_KEY")
        if use_service_role
        else current_app.config.get("SUPABASE_ANON_KEY")
    ) or ""
    headers = {
        "apikey": api_key.strip(),
        "Content-Type": "application/json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    elif use_service_role and api_key:
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    return headers


def _endpoint(path: str) -> str:
    base = (current_app.config.get("SUPABASE_URL") or "").strip().rstrip("/")
    return f"{base}/auth/v1{path}"


def _extract_error(resp: requests.Response, fallback: str) -> str:
    try:
        data = resp.json()
    except ValueError:
        return fallback
    raw = (
        data.get("msg")
        or data.get("error_description")
        or data.get("message")
        or data.get("error")
        or fallback
    )
    lowered = str(raw).lower()
    if "invalid login credentials" in lowered:
        return "Invalid email or password."
    if "email not confirmed" in lowered:
        return "Please verify your email inbox before signing in."
    if "user already registered" in lowered or "already exists" in lowered:
        return "An account with this email already exists."
    return str(raw)


def supabase_signup(email: str, password: str, metadata: dict[str, Any]) -> tuple[bool, dict, str]:
    """Register a user in Supabase Auth. Returns (ok, payload, error_message)."""
    try:
        resp = requests.post(
            _endpoint("/signup"),
            headers=_base_headers(),
            json={"email": email, "password": password, "data": metadata},
            timeout=10,
        )
    except requests.RequestException:
        return False, {}, "Authentication service is temporarily unreachable. Please try again."

    if resp.status_code in (200, 201):
        return True, resp.json(), ""

    return False, {}, _extract_error(resp, "Unable to create account.")


def supabase_signin_password(email: str, password: str) -> tuple[bool, dict, str]:
    """Authenticate email + password via Supabase GoTrue. Returns (ok, payload, error_message)."""
    try:
        resp = requests.post(
            _endpoint("/token?grant_type=password"),
            headers=_base_headers(),
            json={"email": email, "password": password},
            timeout=10,
        )
    except requests.RequestException:
        return False, {}, "Authentication service is temporarily unreachable. Please try again."

    if resp.status_code == 200:
        return True, resp.json(), ""

    return False, {}, _extract_error(resp, "Invalid email or password.")


def supabase_send_password_reset(email: str, redirect_to: str) -> tuple[bool, str]:
    """Trigger a Supabase password recovery email."""
    try:
        resp = requests.post(
            _endpoint("/recover"),
            headers=_base_headers(),
            json={"email": email, "redirect_to": redirect_to},
            timeout=10,
        )
    except requests.RequestException:
        return False, "Authentication service is temporarily unreachable. Please try again."

    if resp.status_code in (200, 204):
        return True, ""

    return False, _extract_error(resp, "Could not send password reset email.")


def supabase_update_password(access_token: str, new_password: str) -> tuple[bool, str]:
    """Update a user's password in Supabase using a recovery/session access token."""
    try:
        resp = requests.put(
            _endpoint("/user"),
            headers=_base_headers(token=access_token),
            json={"password": new_password},
            timeout=10,
        )
    except requests.RequestException:
        return False, "Authentication service is temporarily unreachable. Please try again."

    if resp.status_code == 200:
        return True, ""

    return False, _extract_error(resp, "Reset link is invalid or expired.")


def supabase_signout(access_token: str | None) -> None:
    """Best-effort session revocation on Supabase Auth."""
    if not access_token or not is_supabase_enabled():
        return
    try:
        requests.post(
            _endpoint("/logout"),
            headers=_base_headers(token=access_token),
            timeout=5,
        )
    except requests.RequestException:
        pass


def supabase_admin_create_user(
    email: str, password: str, metadata: dict[str, Any]
) -> tuple[bool, dict, str]:
    """Create a pre-confirmed user via Supabase Service Role API (for seeding)."""
    service_key = (current_app.config.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not service_key or not current_app.config.get("SUPABASE_URL"):
        return False, {}, "Service role key not configured."
    try:
        resp = requests.post(
            _endpoint("/admin/users"),
            headers=_base_headers(use_service_role=True),
            json={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": metadata,
            },
            timeout=10,
        )
    except requests.RequestException:
        return False, {}, "Could not reach Supabase Admin API."

    if resp.status_code in (200, 201):
        return True, resp.json(), ""
    return False, {}, _extract_error(resp, "Could not provision Supabase user.")
