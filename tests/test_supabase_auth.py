import urllib.error

from app.models import User
from tests.conftest import extract_csrf_token


def _enable_supabase(app):
    app.config["AUTH_PROVIDER"] = "supabase"
    app.config["SUPABASE_URL"] = "https://example.supabase.co"
    app.config["SUPABASE_ANON_KEY"] = "sb-anon-test-key"


def test_supabase_student_signup_email_confirmation_and_signin(client, app, monkeypatch):
    _enable_supabase(app)

    def fake_request(method, url, headers=None, payload=None, timeout=10):
        if method == "POST" and url.endswith("/auth/v1/signup"):
            return (
                200,
                {
                    "id": "sb-uid-student-101",
                    "email": payload["email"],
                    "user_metadata": payload["data"],
                },
            )
        if method == "POST" and "/auth/v1/token" in url:
            return (
                200,
                {
                    "access_token": "sb-jwt-token-abc",
                    "user": {
                        "id": "sb-uid-student-101",
                        "email": payload["email"],
                        "user_metadata": {
                            "name": "Priya Mani",
                            "register_number": "22CSE088",
                            "department": "Computer Science & Engineering",
                            "role": "student",
                        },
                    },
                },
            )
        if method == "POST" and url.endswith("/auth/v1/logout"):
            return 204, {}
        raise AssertionError(f"Unexpected request: {method} {url}")

    monkeypatch.setattr("app.utils.supabase_auth._request_json", fake_request)

    # Registration when Supabase requires email verification (no access_token yet)
    reg_page = client.get("/auth/register")
    assert b"Secured by Supabase Auth" in reg_page.data
    csrf = extract_csrf_token(reg_page.data)
    reg_res = client.post(
        "/auth/register",
        data={
            "csrf_token": csrf,
            "name": "Priya Mani",
            "register_number": "22CSE088",
            "department": "Computer Science & Engineering",
            "email": "priya@smartgate.edu",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=True,
    )
    assert reg_res.status_code == 200
    assert b"confirm your email inbox" in reg_res.data
    created = User.query.filter_by(email="priya@smartgate.edu").first()
    assert created is not None
    assert created.supabase_uid == "sb-uid-student-101"

    # Sign in with Supabase credentials
    login_csrf = extract_csrf_token(reg_res.data)
    login_res = client.post(
        "/auth/login",
        data={
            "csrf_token": login_csrf,
            "email": "priya@smartgate.edu",
            "password": "Password123!",
        },
        follow_redirects=True,
    )
    assert login_res.status_code == 200
    assert b"Hello, Priya Mani" in login_res.data

    # Admin portal rejects student role even with valid Supabase token
    logout_csrf = extract_csrf_token(login_res.data)
    client.post("/auth/logout", data={"csrf_token": logout_csrf}, follow_redirects=True)
    admin_page = client.get("/auth/admin/login")
    admin_csrf = extract_csrf_token(admin_page.data)
    bad_admin = client.post(
        "/auth/admin/login",
        data={
            "csrf_token": admin_csrf,
            "email": "priya@smartgate.edu",
            "password": "Password123!",
        },
        follow_redirects=True,
    )
    assert b"Invalid administrator credentials" in bad_admin.data


def test_supabase_auto_provisions_admin_and_handles_password_reset(client, app, monkeypatch):
    _enable_supabase(app)

    def fake_request(method, url, headers=None, payload=None, timeout=10):
        if method == "POST" and "/auth/v1/token" in url:
            return (
                200,
                {
                    "access_token": "sb-admin-jwt",
                    "user": {
                        "id": "sb-uid-admin-900",
                        "email": payload["email"],
                        "user_metadata": {
                            "name": "Hostel Dean",
                            "role": "admin",
                        },
                    },
                },
            )
        if method == "POST" and url.endswith("/auth/v1/recover"):
            return 200, {}
        if method == "POST" and url.endswith("/auth/v1/logout"):
            return 204, {}
        if method == "PUT" and url.endswith("/auth/v1/user"):
            assert headers.get("Authorization") == "Bearer sb-recovery-token"
            return 200, {"id": "sb-uid-admin-900"}
        raise AssertionError(f"Unexpected request: {method} {url}")

    monkeypatch.setattr("app.utils.supabase_auth._request_json", fake_request)

    # Admin user created in Supabase Dashboard auto-provisions locally on first login
    admin_page = client.get("/auth/admin/login")
    csrf = extract_csrf_token(admin_page.data)
    res = client.post(
        "/auth/admin/login",
        data={
            "csrf_token": csrf,
            "email": "dean@smartgate.edu",
            "password": "DeanPassword123!",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Gate Pass Console" in res.data
    dean = User.query.filter_by(email="dean@smartgate.edu").first()
    assert dean is not None
    assert dean.role == "admin"
    assert dean.supabase_uid == "sb-uid-admin-900"

    client.post("/auth/logout", data={"csrf_token": extract_csrf_token(res.data)}, follow_redirects=True)

    # Forgot password & Reset password flow
    fp_page = client.get("/auth/forgot-password")
    fp_res = client.post(
        "/auth/forgot-password",
        data={"csrf_token": extract_csrf_token(fp_page.data), "email": "dean@smartgate.edu"},
        follow_redirects=True,
    )
    assert b"recovery link has been sent" in fp_res.data

    rp_page = client.get("/auth/reset-password")
    rp_res = client.post(
        "/auth/reset-password",
        data={
            "csrf_token": extract_csrf_token(rp_page.data),
            "access_token": "sb-recovery-token",
            "password": "NewStrongPassword9!",
            "confirm_password": "NewStrongPassword9!",
        },
        follow_redirects=True,
    )
    assert b"password has been updated" in rp_res.data


def test_supabase_network_failure_returns_clean_flash_error(client, app, monkeypatch):
    _enable_supabase(app)

    def fail_request(*args, **kwargs):
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr("app.utils.supabase_auth._request_json", fail_request)

    page = client.get("/auth/login")
    res = client.post(
        "/auth/login",
        data={
            "csrf_token": extract_csrf_token(page.data),
            "email": "aarav@smartgate.edu",
            "password": "Password123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"temporarily unreachable" in res.data
