from datetime import date, timedelta

from app.extensions import db
from app.models import GatePass
from app.utils.tokens import generate_pass_token
from tests.conftest import extract_csrf_token, login_admin, login_student


def test_notifications_api_and_gate_scanner_replay_and_expiry(client, app):
    # Student submits pass for today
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
            "reason": "Urgent dental clinic visit.",
        },
        follow_redirects=True,
    )
    gp = GatePass.query.first()
    client.post("/auth/logout", data={"csrf_token": extract_csrf_token(res.data)}, follow_redirects=True)

    # Admin polls notifications, marks read, approves pass
    dash = login_admin(client)
    admin_csrf = extract_csrf_token(dash.data)
    notif_res = client.get("/api/notifications")
    assert notif_res.status_code == 200
    assert notif_res.get_json()["unread_count"] == 1

    read_all = client.post("/api/notifications/read-all", headers={"X-CSRFToken": admin_csrf})
    assert read_all.status_code == 200
    assert read_all.get_json()["unread_count"] == 0

    client.post(f"/admin/passes/{gp.id}/approve", data={"csrf_token": admin_csrf}, follow_redirects=True)
    db.session.expire_all()
    gp = db.session.get(GatePass, gp.id)

    # First gate verification succeeds
    verify1 = client.post(
        "/api/gate/verify",
        json={"token": gp.qr_token},
        headers={"X-CSRFToken": admin_csrf},
    )
    assert verify1.status_code == 200
    assert verify1.get_json()["valid"] is True

    # Replay scan is blocked
    verify2 = client.post(
        "/api/gate/verify",
        json={"token": gp.qr_token},
        headers={"X-CSRFToken": admin_csrf},
    )
    assert verify2.status_code == 409
    assert verify2.get_json()["status"] == "ALREADY_USED"

    # Expired pass verification is rejected
    with app.app_context():
        yesterday = date.today() - timedelta(days=1)
        expired_pass = GatePass(
            student_id=gp.student_id,
            applicant_name="Aarav Sharma",
            register_number="22CSE001",
            department="Computer Science & Engineering",
            reason="Past day test pass.",
            leaving_date=yesterday,
            status=GatePass.STATUS_APPROVED,
        )
        db.session.add(expired_pass)
        db.session.flush()
        exp_token, exp_dt = generate_pass_token(expired_pass.id, yesterday)
        expired_pass.qr_token = exp_token
        expired_pass.token_expires_at = exp_dt
        db.session.commit()

    exp_res = client.post(
        "/api/gate/verify",
        json={"token": exp_token},
        headers={"X-CSRFToken": admin_csrf},
    )
    assert exp_res.status_code == 400
    assert exp_res.get_json()["status"] == "EXPIRED"

    # Future-dated pass verification is rejected until its leaving date
    with app.app_context():
        tomorrow = date.today() + timedelta(days=1)
        future_pass = GatePass(
            student_id=gp.student_id,
            applicant_name="Aarav Sharma",
            register_number="22CSE001",
            department="Computer Science & Engineering",
            reason="=HYPERLINK(\"http://evil\") future test",
            leaving_date=tomorrow,
            status=GatePass.STATUS_APPROVED,
        )
        db.session.add(future_pass)
        db.session.flush()
        fut_token, fut_dt = generate_pass_token(future_pass.id, tomorrow)
        future_pass.qr_token = fut_token
        future_pass.token_expires_at = fut_dt
        db.session.commit()

    fut_res = client.post(
        "/api/gate/verify",
        json={"token": fut_token},
        headers={"X-CSRFToken": admin_csrf},
    )
    assert fut_res.status_code == 400
    assert fut_res.get_json()["status"] == "NOT_YET_VALID"

    # CSV export neutralizes leading '=' formula injection
    csv_res = client.get("/admin/passes/export")
    assert csv_res.status_code == 200
    assert b"'=HYPERLINK" in csv_res.data
