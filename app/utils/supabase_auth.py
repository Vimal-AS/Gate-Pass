import json
import ssl
from typing import Any
import urllib.error
import urllib.request
from flask import current_app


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


def _extract_error(data: dict, fallback: str) -> str:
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


def _request_json(
    method: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any] | None = None,
    timeout: int = 10,
) -> tuple[int, dict]:
    """
    Execute an HTTPS JSON request using the OS native trust store
    (ssl.create_default_context) so Windows/macOS/Linux certificates verify cleanly.
    """
    body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url=url, data=body_bytes, headers=headers, method=method)
    ctx = ssl.create_default_context()

    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
            data = json.loads(raw) if raw.strip() else {}
            return resp.status, data
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="ignore") if err.fp else ""
        try:
            data = json.loads(raw) if raw.strip() else {}
        except ValueError:
            data = {}
        return err.code, data


def supabase_signup(email: str, password: str, metadata: dict[str, Any]) -> tuple[bool, dict, str]:
    """Register a user in Supabase Auth. Returns (ok, payload, error_message)."""
    try:
        status, data = _request_json(
            "POST",
            _endpoint("/signup"),
            headers=_base_headers(),
            payload={"email": email, "password": password, "data": metadata},
            timeout=10,
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, {}, "Authentication service is temporarily unreachable. Please try again."

    if status in (200, 201):
        return True, data, ""

    return False, {}, _extract_error(data, "Unable to create account.")


def supabase_signin_password(email: str, password: str) -> tuple[bool, dict, str]:
    """Authenticate email + password via Supabase GoTrue. Returns (ok, payload, error_message)."""
    try:
        status, data = _request_json(
            "POST",
            _endpoint("/token?grant_type=password"),
            headers=_base_headers(),
            payload={"email": email, "password": password},
            timeout=10,
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, {}, "Authentication service is temporarily unreachable. Please try again."

    if status == 200:
        return True, data, ""

    return False, {}, _extract_error(data, "Invalid email or password.")


def supabase_send_password_reset(email: str, redirect_to: str) -> tuple[bool, str]:
    """Trigger a Supabase password recovery email."""
    try:
        status, data = _request_json(
            "POST",
            _endpoint("/recover"),
            headers=_base_headers(),
            payload={"email": email, "redirect_to": redirect_to},
            timeout=10,
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, "Authentication service is temporarily unreachable. Please try again."

    if status in (200, 204):
        return True, ""

    return False, _extract_error(data, "Could not send password reset email.")


def supabase_update_password(access_token: str, new_password: str) -> tuple[bool, str]:
    """Update a user's password in Supabase using a recovery/session access token."""
    try:
        status, data = _request_json(
            "PUT",
            _endpoint("/user"),
            headers=_base_headers(token=access_token),
            payload={"password": new_password},
            timeout=10,
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, "Authentication service is temporarily unreachable. Please try again."

    if status == 200:
        return True, ""

    return False, _extract_error(data, "Reset link is invalid or expired.")


def supabase_signout(access_token: str | None) -> None:
    """Best-effort session revocation on Supabase Auth."""
    if not access_token or not is_supabase_enabled():
        return
    try:
        _request_json(
            "POST",
            _endpoint("/logout"),
            headers=_base_headers(token=access_token),
            payload={},
            timeout=5,
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        pass


def supabase_admin_create_user(
    email: str, password: str, metadata: dict[str, Any]
) -> tuple[bool, dict, str]:
    """Create a pre-confirmed user via Supabase Service Role API (for seeding)."""
    service_key = (current_app.config.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not service_key or not current_app.config.get("SUPABASE_URL"):
        return False, {}, "Service role key not configured."
    try:
        status, data = _request_json(
            "POST",
            _endpoint("/admin/users"),
            headers=_base_headers(use_service_role=True),
            payload={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": metadata,
            },
            timeout=10,
        )
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, {}, "Could not reach Supabase Admin API."

    if status in (200, 201):
        return True, data, ""
    return False, {}, _extract_error(data, "Could not provision Supabase user.")
