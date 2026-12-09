from tests.conftest import extract_csrf_token, login_admin, login_student


def test_student_registration_and_duplicate_checks(client):
    page = client.get("/auth/register")
    assert page.status_code == 200
    token = extract_csrf_token(page.data)

    res = client.post(
        "/auth/register",
        data={
            "csrf_token": token,
            "name": "Rohan Verma",
            "register_number": "22ECE019",
            "department": "Electronics & Communication",
            "email": "rohan@smartgate.edu",
            "password": "StrongPassword9",
            "confirm_password": "StrongPassword9",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Hello, Rohan Verma" in res.data

    # Log out via POST
    logout_token = extract_csrf_token(res.data)
    client.post("/auth/logout", data={"csrf_token": logout_token}, follow_redirects=True)

    # Attempt duplicate registration
    page2 = client.get("/auth/register")
    token2 = extract_csrf_token(page2.data)
    dup = client.post(
        "/auth/register",
        data={
            "csrf_token": token2,
            "name": "Rohan Clone",
            "register_number": "22ECE019",
            "department": "Electronics & Communication",
            "email": "rohan@smartgate.edu",
            "password": "StrongPassword9",
            "confirm_password": "StrongPassword9",
        },
    )
    assert dup.status_code == 200
    assert b"already exists" in dup.data or b"already registered" in dup.data


def test_role_isolation_between_student_and_admin_portals(client):
    # Student credentials must fail on admin login
    admin_page = client.get("/auth/admin/login")
    admin_csrf = extract_csrf_token(admin_page.data)
    res = client.post(
        "/auth/admin/login",
        data={
            "csrf_token": admin_csrf,
            "email": "aarav@smartgate.edu",
            "password": "Password123",
        },
        follow_redirects=True,
    )
    assert b"Invalid administrator credentials" in res.data

    # Admin credentials must fail on student login
    stu_page = client.get("/auth/login")
    stu_csrf = extract_csrf_token(stu_page.data)
    res2 = client.post(
        "/auth/login",
        data={
            "csrf_token": stu_csrf,
            "email": "admin@smartgate.edu",
            "password": "Admin@SmartGate2026",
        },
        follow_redirects=True,
    )
    assert b"Invalid student email or password" in res2.data


def test_role_decorators_block_cross_role_access(client):
    login_student(client)
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/gate/scan").status_code == 403

    page = client.get("/student/dashboard")
    csrf = extract_csrf_token(page.data)
    client.post("/auth/logout", data={"csrf_token": csrf}, follow_redirects=True)

    login_admin(client)
    assert client.get("/student/dashboard").status_code == 403
    assert client.get("/student/apply").status_code == 403
