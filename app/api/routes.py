from datetime import date
from flask import Blueprint, abort, jsonify, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import GatePass, Notification, utc_now
from app.utils.decorators import admin_required
from app.utils.notifications import record_activity
from app.utils.tokens import verify_pass_token

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health")
def health():
    return jsonify({"status": "ok", "service": "SmartGate"})


@api_bp.route("/notifications", methods=["GET"])
@login_required
def list_notifications():
    limit = min(max(request.args.get("limit", 15, type=int), 1), 50)
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )
    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify(
        {
            "unread_count": unread_count,
            "notifications": [n.to_dict() for n in items],
        }
    )


@api_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notif_id: int):
    notif = db.get_or_404(Notification, notif_id)
    if notif.user_id != current_user.id:
        abort(403)

    if not notif.is_read:
        notif.is_read = True
        db.session.commit()

    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify({"ok": True, "unread_count": unread_count})


@api_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"ok": True, "unread_count": 0})


@api_bp.route("/gate/verify", methods=["POST"])
@admin_required
def verify_gate_qr():
    """Validate a scanned QR token and mark the gate pass as USED (prevents replay)."""
    payload_data = request.get_json(silent=True) or {}
    token = (payload_data.get("token") or "").strip()

    is_sig_valid, decoded, err_msg = verify_pass_token(token)
    if not is_sig_valid:
        return jsonify({"valid": False, "status": "INVALID", "message": err_msg}), 400

    gate_pass = GatePass.query.filter_by(id=decoded["pid"]).first()
    if not gate_pass or gate_pass.qr_token != token:
        return (
            jsonify(
                {
                    "valid": False,
                    "status": "INVALID",
                    "message": "QR token does not match any active gate pass.",
                }
            ),
            404,
        )

    if gate_pass.status != GatePass.STATUS_APPROVED:
        return (
            jsonify(
                {
                    "valid": False,
                    "status": gate_pass.status.upper(),
                    "message": f"Gate pass {gate_pass.pass_code} is {gate_pass.status}.",
                }
            ),
            400,
        )

    today = date.today()
    if gate_pass.leaving_date < today:
        return (
            jsonify(
                {
                    "valid": False,
                    "status": "EXPIRED",
                    "message": f"Pass {gate_pass.pass_code} expired on {gate_pass.leaving_date.isoformat()}.",
                    "pass": gate_pass.to_summary_dict(),
                }
            ),
            400,
        )

    if gate_pass.leaving_date > today:
        return (
            jsonify(
                {
                    "valid": False,
                    "status": "NOT_YET_VALID",
                    "message": f"Pass {gate_pass.pass_code} is valid only on {gate_pass.leaving_date.isoformat()}.",
                    "pass": gate_pass.to_summary_dict(),
                }
            ),
            400,
        )

    if gate_pass.is_used:
        return (
            jsonify(
                {
                    "valid": False,
                    "status": "ALREADY_USED",
                    "message": (
                        f"Duplicate scan blocked! {gate_pass.pass_code} was already used at "
                        f"{gate_pass.used_at.strftime('%H:%M:%S')} UTC."
                    ),
                    "pass": gate_pass.to_summary_dict(),
                }
            ),
            409,
        )

    gate_pass.is_used = True
    gate_pass.used_at = utc_now()
    record_activity(
        current_user.id,
        "GATE_VERIFIED",
        "GatePass",
        gate_pass.id,
        f"Exit verified for {gate_pass.pass_code} ({gate_pass.register_number})",
    )
    db.session.commit()

    return jsonify(
        {
            "valid": True,
            "status": "VERIFIED",
            "message": f"Exit approved for {gate_pass.applicant_name} ({gate_pass.register_number}).",
            "pass": gate_pass.to_summary_dict(),
        }
    )
