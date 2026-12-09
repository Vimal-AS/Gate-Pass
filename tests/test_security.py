from datetime import date

from app.extensions import db
from app.models import GatePass, Notification, User
from app.utils.tokens import verify_pass_token
from tests.conftest import extract_csrf_token, login_admin, login_student


def test_idor_blocked_on_student_pass_and_notifications(client):
    login_student(client, "aarav@smartgate.edu", "Password123")
    apply_page = client.get("/student/apply")
    csrf = extract_csrf_token(apply_page.data)
    res = client.post(
        "/student/apply",
        data={
            "csrf_token": csrf,
            "applicant_name": "Aarav Sharma",
            "register_number": "22CSE001",
            "department": "Computer Science & Engineering",
            "leaving_date": date.today().isoformat(),
            "leaving_time": "10:00",
            "expected_return_time": "17:00",
            "reason": "Bank KYC verification downtown.",
        },
        follow_redirects=True,
    )
    gp = GatePass.query.first()

    # Admin approves so QR exists
    client.post("/auth/logout", data={"csrf_token": extract_csrf_token(res.data)}, follow_redirects=True)
    dash = login_admin(client)
    admin_csrf = extract_csrf_token(dash.data)
    client.post(f"/admin/passes/{gp.id}/approve", data={"csrf_token": admin_csrf}, follow_redirects=True)
    client.post("/auth/logout", data={"csrf_token": admin_csrf}, follow_redirects=True)

    # Student 2 attempts IDOR on Student 1's pass and notification
    login_student(client, "meera@smartgate.edu", "Password123")
    assert client.get(f"/student/pass/{gp.id}").status_code == 403
    assert client.get(f"/student/pass/{gp.id}/download-qr").status_code == 403

    aarav = User.query.filter_by(email="aarav@smartgate.edu").first()
    aarav_notif = Notification.query.filter_by(user_id=aarav.id).first()
    meera_page = client.get("/student/dashboard")
    meera_csrf = extract_csrf_token(meera_page.data)
    assert (
        client.post(
            f"/api/notifications/{aarav_notif.id}/read",
            headers={"X-CSRFToken": meera_csrf},
        ).status_code
        == 403
    )


def test_xss_and_sqli_inputs_are_escaped_and_safe(client):
    login_student(client)
    apply_page = client.get("/student/apply")
    csrf = extract_csrf_token(apply_page.data)
    xss_payload = "<script>alert('xss')</script> medical visit"
    res = client.post(
        "/student/apply",
        data={
            "csrf_token": csrf,
            "applicant_name": "Aarav Sharma",
            "register_number": "22CSE001",
            "department": "Computer Science & Engineering",
            "leaving_date": date.today().isoformat(),
            "leaving_time": "10:00",
            "expected_return_time": "17:00",
            "reason": xss_payload,
        },
        follow_redirects=True,
    )
    assert b"<script>alert('xss')</script>" not in res.data
    assert b"&lt;script&gt;alert(&#39;xss&#39;)&lt;/script&gt;" in res.data

    client.post("/auth/logout", data={"csrf_token": extract_csrf_token(res.data)}, follow_redirects=True)
    login_admin(client)
    sqli_res = client.get("/admin/dashboard?q=' OR '1'='1")
    assert sqli_res.status_code == 200
    assert GatePass.query.count() == 1


def test_qr_token_contains_no_pii_and_rejects_tampering(client, app):
    login_student(client)
    apply_page = client.get("/student/apply")
    csrf = extract_csrf_token(apply_page.data)
    res = client.post(
        "/student/apply",
        data={
            "csrf_token": csrf,
            "applicant_name": "Aarav Sharma",
            "register_number": "22CSE001",
            "department": "Computer Science & Engineering",
            "leaving_date": date.today().isoformat(),
            "leaving_time": "10:00",
            "expected_return_time": "17:00",
            "reason": "Passport office appointment.",
        },
        follow_redirects=True,
    )
    gp = GatePass.query.first()
    client.post("/auth/logout", data={"csrf_token": extract_csrf_token(res.data)}, follow_redirects=True)

    dash = login_admin(client)
    admin_csrf = extract_csrf_token(dash.data)
    client.post(f"/admin/passes/{gp.id}/approve", data={"csrf_token": admin_csrf}, follow_redirects=True)

    db.session.expire_all()
    gp = db.session.get(GatePass, gp.id)
    assert "Aarav" not in gp.qr_token
    assert "22CSE001" not in gp.qr_token

    with app.app_context():
        ok, payload, _ = verify_pass_token(gp.qr_token)
        assert ok is True
        assert set(payload.keys()) == {"pid", "jti", "vdate"}

        tampered = gp.qr_token[:-4] + "XXXX"
        ok_bad, _, err = verify_pass_token(tampered)
        assert ok_bad is False
        assert "Invalid" in err
