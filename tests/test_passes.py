from datetime import date, timedelta
from pathlib import Path

from app.extensions import db
from app.models import GatePass, Notification, User
from tests.conftest import extract_csrf_token, login_admin, login_student


def _submit_application(
    client,
    leaving_date: str,
    reason: str,
    leaving_time: str = "10:00",
    expected_return_time: str = "17:00",
):
    apply_page = client.get("/student/apply")
    csrf = extract_csrf_token(apply_page.data)
    return client.post(
        "/student/apply",
        data={
            "csrf_token": csrf,
            "applicant_name": "Aarav Sharma",
            "register_number": "22CSE001",
            "department": "Computer Science & Engineering",
            "leaving_date": leaving_date,
            "leaving_time": leaving_time,
            "expected_return_time": expected_return_time,
            "reason": reason,
        },
        follow_redirects=True,
    )


def test_application_validation_blocks_past_dates_and_short_reason(client):
    login_student(client)
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    res = _submit_application(client, yesterday, "Medical appointment in town")
    assert b"Leaving date cannot be in the past" in res.data

    res_short = _submit_application(client, date.today().isoformat(), "Short")
    assert b"between 10 and 500 characters" in res_short.data

    res_spaces = _submit_application(client, date.today().isoformat(), "              ")
    assert b"Reason is required" in res_spaces.data

    res_bad_time = _submit_application(
        client,
        date.today().isoformat(),
        "Valid medical appointment reason.",
        leaving_time="16:00",
        expected_return_time="14:00",
    )
    assert b"Expected return time must be later than out-time" in res_bad_time.data
    assert GatePass.query.count() == 0


def test_approve_generates_qr_and_notifies_both_sides(client, app):
    login_student(client)
    today_iso = date.today().isoformat()
    res = _submit_application(client, today_iso, "Dental surgery follow-up at city hospital.")
    assert res.status_code == 200
    assert b"Approval Pending" in res.data

    gp = GatePass.query.first()
    assert gp is not None
    assert gp.status == "Pending"
    assert gp.qr_token is None
    assert gp.qr_image_filename is None

    # Admin received notification
    admin = User.query.filter_by(role="admin").first()
    admin_notifs = Notification.query.filter_by(user_id=admin.id).all()
    assert len(admin_notifs) == 1

    # Logout student, login admin
    stu_csrf = extract_csrf_token(res.data)
    client.post("/auth/logout", data={"csrf_token": stu_csrf}, follow_redirects=True)
    dash = login_admin(client)
    admin_csrf = extract_csrf_token(dash.data)

    approve_res = client.post(
        f"/admin/passes/{gp.id}/approve",
        data={"csrf_token": admin_csrf, "remark": "Approved with parent consent"},
        follow_redirects=True,
    )
    assert approve_res.status_code == 200

    db.session.expire_all()
    gp = db.session.get(GatePass, gp.id)
    assert gp.status == "Approved"
    assert gp.qr_token is not None
    assert gp.qr_image_filename is not None
    assert (Path(app.config["QR_OUTPUT_DIR"]) / gp.qr_image_filename).exists()

    # Double-approve must be blocked idempotently
    dup_res = client.post(
        f"/admin/passes/{gp.id}/approve",
        json={"remark": "Second click"},
        headers={"X-CSRFToken": admin_csrf, "Accept": "application/json"},
    )
    assert dup_res.status_code == 409

    # Student sees QR and can download PNG
    client.post("/auth/logout", data={"csrf_token": admin_csrf}, follow_redirects=True)
    login_student(client)
    resp_page = client.get(f"/student/pass/{gp.id}")
    assert b"Download QR" in resp_page.data
    assert b"Approved with parent consent" in resp_page.data

    dl = client.get(f"/student/pass/{gp.id}/download-qr")
    assert dl.status_code == 200
    assert dl.mimetype == "image/png"


def test_reject_flow_creates_no_qr(client):
    login_student(client)
    res = _submit_application(client, date.today().isoformat(), "Attending a family gathering nearby.")
    gp = GatePass.query.first()
    stu_csrf = extract_csrf_token(res.data)
    client.post("/auth/logout", data={"csrf_token": stu_csrf}, follow_redirects=True)

    dash = login_admin(client)
    admin_csrf = extract_csrf_token(dash.data)
    client.post(
        f"/admin/passes/{gp.id}/reject",
        data={"csrf_token": admin_csrf, "remark": "Mid-term lab assessment scheduled"},
        follow_redirects=True,
    )

    db.session.expire_all()
    gp = db.session.get(GatePass, gp.id)
    assert gp.status == "Rejected"
    assert gp.qr_token is None
    assert gp.qr_image_filename is None

    client.post("/auth/logout", data={"csrf_token": admin_csrf}, follow_redirects=True)
    login_student(client)
    resp_page = client.get(f"/student/pass/{gp.id}")
    assert b"Pass Not Issued" in resp_page.data
    assert b"Download QR" not in resp_page.data
    assert client.get(f"/student/pass/{gp.id}/download-qr").status_code == 404
