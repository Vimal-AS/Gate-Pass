from flask import request, url_for

from app.extensions import db
from app.models import ActivityLog, GatePass, Notification, User


def notify_admins_new_application(gate_pass: GatePass) -> None:
    """Send an in-app notification to all active admins for a new gate pass request."""
    admins = User.query.filter_by(role="admin", is_active_account=True).all()
    link = url_for("admin.pass_detail", pass_id=gate_pass.id)
    for admin in admins:
        notif = Notification(
            user_id=admin.id,
            pass_id=gate_pass.id,
            title="New Gate Pass Request",
            message=(
                f"{gate_pass.applicant_name} ({gate_pass.register_number}) requested exit "
                f"for {gate_pass.leaving_date.strftime('%b %d, %Y')}."
            ),
            kind="info",
            link=link,
        )
        db.session.add(notif)


def notify_student_decision(gate_pass: GatePass) -> None:
    """Notify the student when their gate pass is approved or rejected."""
    link = url_for("student.pass_response", pass_id=gate_pass.id)
    if gate_pass.status == GatePass.STATUS_APPROVED:
        title = "Gate Pass Approved"
        kind = "success"
        message = (
            f"Pass {gate_pass.pass_code} for {gate_pass.leaving_date.strftime('%b %d, %Y')} "
            "is approved. Your QR pass is ready."
        )
    else:
        title = "Gate Pass Rejected"
        kind = "danger"
        remark_part = f" Remark: {gate_pass.admin_remark}" if gate_pass.admin_remark else ""
        message = f"Pass {gate_pass.pass_code} was rejected.{remark_part}"[:295]

    notif = Notification(
        user_id=gate_pass.student_id,
        pass_id=gate_pass.id,
        title=title,
        message=message,
        kind=kind,
        link=link,
    )
    db.session.add(notif)


def record_activity(
    actor_id: int | None,
    action: str,
    target_type: str,
    target_id: int | None = None,
    details: str | None = None,
) -> None:
    """Persist an audit trail entry for security-sensitive actions."""
    ip_addr = request.headers.get("X-Forwarded-For", request.remote_addr or "")
    if ip_addr and "," in ip_addr:
        ip_addr = ip_addr.split(",")[0].strip()

    log = ActivityLog(
        actor_id=actor_id,
        action=action[:64],
        target_type=target_type[:32],
        target_id=target_id,
        details=details[:300] if details else None,
        ip_address=ip_addr[:64] if ip_addr else None,
    )
    db.session.add(log)
