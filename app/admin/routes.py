import csv
import io
from datetime import datetime
from urllib.parse import urljoin, urlparse
from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import or_

from app.auth.forms import DEPARTMENTS
from app.extensions import db
from app.models import ActivityLog, GatePass, utc_now
from app.utils.decorators import admin_required
from app.utils.notifications import (
    check_and_dispatch_overdue_alerts,
    notify_student_decision,
    notify_student_returned,
    record_activity,
)
from app.utils.qr import generate_qr_image
from app.utils.tokens import generate_pass_token

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _safe_referrer_or_dashboard() -> str:
    target = request.referrer
    if target:
        ref_url = urlparse(request.host_url)
        test_url = urlparse(urljoin(request.host_url, target))
        if test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc:
            return target
    return url_for("admin.dashboard")


def _wants_json() -> bool:
    if request.args.get("format") == "json" or request.is_json:
        return True
    accept = request.headers.get("Accept", "")
    return "application/json" in accept and "text/html" not in accept


def _sanitize_csv_cell(value: str | None) -> str:
    text = (value or "").replace("\r", " ").replace("\n", " ")
    if text and text[0] in ("=", "+", "-", "@", "\t"):
        return "'" + text
    return text


def _build_filtered_query():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "All").strip()
    dept = request.args.get("dept", "All").strip()
    date_str = request.args.get("date", "").strip()

    query = GatePass.query

    if q:
        pattern = f"%{q}%"
        query = query.filter(
            or_(
                GatePass.pass_code.ilike(pattern),
                GatePass.applicant_name.ilike(pattern),
                GatePass.register_number.ilike(pattern),
                GatePass.department.ilike(pattern),
                GatePass.reason.ilike(pattern),
            )
        )

    if status in GatePass.VALID_STATUSES:
        query = query.filter(GatePass.status == status)
    elif status == "Overdue":
        query = query.filter(
            GatePass.status == GatePass.STATUS_APPROVED,
            GatePass.is_used.is_(True),
            GatePass.returned_at.is_(None),
        )

    if dept and dept != "All":
        query = query.filter(GatePass.department == dept)

    if date_str:
        try:
            target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            query = query.filter(GatePass.leaving_date == target_date)
        except ValueError:
            pass

    return query, {"q": q, "status": status, "dept": dept, "date": date_str}


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    check_and_dispatch_overdue_alerts()
    query, filters = _build_filtered_query()
    passes = query.order_by(GatePass.created_at.desc()).all()
    if filters["status"] == "Overdue":
        passes = [p for p in passes if p.is_overdue]

    open_out = GatePass.query.filter(
        GatePass.status == GatePass.STATUS_APPROVED,
        GatePass.is_used.is_(True),
        GatePass.returned_at.is_(None),
    ).all()
    overdue_count = sum(1 for p in open_out if p.is_overdue)

    stats = {
        "total": GatePass.query.count(),
        "pending": GatePass.query.filter_by(status=GatePass.STATUS_PENDING).count(),
        "approved": GatePass.query.filter_by(status=GatePass.STATUS_APPROVED).count(),
        "rejected": GatePass.query.filter_by(status=GatePass.STATUS_REJECTED).count(),
        "overdue": overdue_count,
    }

    departments = [d[0] for d in DEPARTMENTS]
    return render_template(
        "admin/dashboard.html",
        passes=passes,
        stats=stats,
        filters=filters,
        departments=departments,
    )


@admin_bp.route("/passes/<int:pass_id>")
@admin_required
def pass_detail(pass_id: int):
    gate_pass = db.get_or_404(GatePass, pass_id)
    if _wants_json():
        data = gate_pass.to_summary_dict()
        data["student_email"] = gate_pass.student.email if gate_pass.student else ""
        data["reviewer_name"] = gate_pass.reviewer.name if gate_pass.reviewer else ""
        data["qr_image_url"] = (
            url_for("static", filename=f"qr/{gate_pass.qr_image_filename}")
            if gate_pass.is_approved and gate_pass.qr_image_filename
            else None
        )
        return jsonify({"pass": data})

    return render_template("admin/pass_detail.html", gate_pass=gate_pass)


@admin_bp.route("/passes/<int:pass_id>/approve", methods=["POST"])
@admin_required
def approve_pass(pass_id: int):
    gate_pass = db.get_or_404(GatePass, pass_id)
    if gate_pass.status != GatePass.STATUS_PENDING:
        msg = f"Pass {gate_pass.pass_code} was already {gate_pass.status.lower()}."
        if _wants_json():
            return jsonify({"ok": False, "message": msg}), 409
        flash(msg, "warning")
        return redirect(url_for("admin.dashboard"))

    remark = (
        (request.json.get("remark") if request.is_json else request.form.get("remark")) or ""
    ).strip()[:300]

    token, expires_at = generate_pass_token(gate_pass.id, gate_pass.leaving_date)
    qr_filename = generate_qr_image(
        token=token,
        pass_code=gate_pass.pass_code,
        output_dir=current_app.config["QR_OUTPUT_DIR"],
    )

    gate_pass.status = GatePass.STATUS_APPROVED
    gate_pass.admin_remark = remark or "Approved for exit."
    gate_pass.reviewed_by = current_user.id
    gate_pass.reviewed_at = utc_now()
    gate_pass.qr_token = token
    gate_pass.qr_image_filename = qr_filename
    gate_pass.token_expires_at = expires_at

    notify_student_decision(gate_pass)
    record_activity(
        current_user.id,
        "PASS_APPROVED",
        "GatePass",
        gate_pass.id,
        f"Approved {gate_pass.pass_code} ({gate_pass.register_number})",
    )
    db.session.commit()

    if _wants_json():
        return jsonify(
            {
                "ok": True,
                "message": f"Pass {gate_pass.pass_code} approved and QR generated.",
                "pass": gate_pass.to_summary_dict(),
            }
        )

    flash(f"Pass {gate_pass.pass_code} approved and QR generated.", "success")
    return redirect(_safe_referrer_or_dashboard())


@admin_bp.route("/passes/<int:pass_id>/reject", methods=["POST"])
@admin_required
def reject_pass(pass_id: int):
    gate_pass = db.get_or_404(GatePass, pass_id)
    if gate_pass.status != GatePass.STATUS_PENDING:
        msg = f"Pass {gate_pass.pass_code} was already {gate_pass.status.lower()}."
        if _wants_json():
            return jsonify({"ok": False, "message": msg}), 409
        flash(msg, "warning")
        return redirect(url_for("admin.dashboard"))

    remark = (
        (request.json.get("remark") if request.is_json else request.form.get("remark")) or ""
    ).strip()[:300]

    gate_pass.status = GatePass.STATUS_REJECTED
    gate_pass.admin_remark = remark or "Request declined by administration."
    gate_pass.reviewed_by = current_user.id
    gate_pass.reviewed_at = utc_now()
    gate_pass.qr_token = None
    gate_pass.qr_image_filename = None
    gate_pass.token_expires_at = None

    notify_student_decision(gate_pass)
    record_activity(
        current_user.id,
        "PASS_REJECTED",
        "GatePass",
        gate_pass.id,
        f"Rejected {gate_pass.pass_code} ({gate_pass.register_number})",
    )
    db.session.commit()

    if _wants_json():
        return jsonify(
            {
                "ok": True,
                "message": f"Pass {gate_pass.pass_code} rejected.",
                "pass": gate_pass.to_summary_dict(),
            }
        )

    flash(f"Pass {gate_pass.pass_code} rejected.", "info")
    return redirect(_safe_referrer_or_dashboard())


@admin_bp.route("/passes/<int:pass_id>/mark-returned", methods=["POST"])
@admin_required
def mark_returned(pass_id: int):
    gate_pass = db.get_or_404(GatePass, pass_id)
    if not gate_pass.is_approved or not gate_pass.is_used:
        msg = f"Pass {gate_pass.pass_code} has not exited the campus yet."
        if _wants_json():
            return jsonify({"ok": False, "message": msg}), 400
        flash(msg, "warning")
        return redirect(_safe_referrer_or_dashboard())

    if gate_pass.is_returned:
        msg = f"Return already recorded for {gate_pass.pass_code}."
        if _wants_json():
            return jsonify({"ok": False, "message": msg}), 409
        flash(msg, "info")
        return redirect(_safe_referrer_or_dashboard())

    was_overdue = gate_pass.is_overdue
    gate_pass.returned_at = utc_now()
    notify_student_returned(gate_pass, was_overdue=was_overdue)
    record_activity(
        current_user.id,
        "RETURN_RECORDED",
        "GatePass",
        gate_pass.id,
        f"Marked {gate_pass.pass_code} returned ({'overdue' if was_overdue else 'on time'})",
    )
    db.session.commit()

    if _wants_json():
        return jsonify(
            {
                "ok": True,
                "message": f"Return recorded for {gate_pass.pass_code}.",
                "pass": gate_pass.to_summary_dict(),
            }
        )

    flash(f"Return recorded for {gate_pass.pass_code}.", "success")
    return redirect(_safe_referrer_or_dashboard())


@admin_bp.route("/passes/export")
@admin_required
def export_csv():
    query, filters = _build_filtered_query()
    passes = query.order_by(GatePass.created_at.desc()).all()
    if filters["status"] == "Overdue":
        passes = [p for p in passes if p.is_overdue]

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Pass Code",
            "Student Name",
            "Register Number",
            "Department",
            "Leaving Date",
            "Out Time",
            "Expected Return",
            "Reason",
            "Status",
            "Admin Remark",
            "Gate Scanned",
            "Return Status",
            "Returned At (UTC)",
            "Created At (UTC)",
        ]
    )
    for p in passes:
        writer.writerow(
            [
                _sanitize_csv_cell(p.pass_code),
                _sanitize_csv_cell(p.applicant_name),
                _sanitize_csv_cell(p.register_number),
                _sanitize_csv_cell(p.department),
                p.leaving_date.isoformat(),
                p.leaving_time.strftime("%H:%M") if p.leaving_time else "",
                p.expected_return_time.strftime("%H:%M") if p.expected_return_time else "",
                _sanitize_csv_cell(p.reason),
                p.status,
                _sanitize_csv_cell(p.admin_remark),
                "Yes" if p.is_used else "No",
                p.return_status_label,
                p.returned_at.strftime("%Y-%m-%d %H:%M:%S") if p.returned_at else "",
                p.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            ]
        )

    record_activity(current_user.id, "CSV_EXPORT", "GatePass", None, f"Exported {len(passes)} rows")
    db.session.commit()

    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=smartgate_passes.csv"},
    )


@admin_bp.route("/activity")
@admin_required
def activity_log():
    logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(100).all()
    return render_template("admin/activity.html", logs=logs)
