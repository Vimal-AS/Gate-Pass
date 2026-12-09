from datetime import date, time, timedelta
from pathlib import Path
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    send_file,
    url_for,
)
from flask_login import current_user

from app.extensions import db
from app.models import GatePass, utc_now
from app.student.forms import GatePassApplicationForm
from app.utils.decorators import student_required
from app.utils.notifications import notify_admins_new_application, record_activity
from app.utils.qr import generate_qr_image

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/dashboard")
@student_required
def dashboard():
    passes = (
        GatePass.query.filter_by(student_id=current_user.id)
        .order_by(GatePass.created_at.desc())
        .all()
    )
    stats = {
        "total": len(passes),
        "pending": sum(1 for p in passes if p.is_pending),
        "approved": sum(1 for p in passes if p.is_approved),
        "rejected": sum(1 for p in passes if p.is_rejected),
    }
    active_pass = next(
        (p for p in passes if p.is_approved and p.leaving_date >= date.today() and not p.is_used),
        None,
    )
    return render_template(
        "student/dashboard.html",
        passes=passes,
        stats=stats,
        active_pass=active_pass,
    )


@student_bp.route("/apply", methods=["GET", "POST"])
@student_required
def apply():
    form = GatePassApplicationForm()
    if form.is_submitted() is False:
        form.applicant_name.data = current_user.name
        form.register_number.data = current_user.register_number or ""
        if current_user.department:
            form.department.data = current_user.department
        form.leaving_date.data = date.today()
        form.leaving_time.data = time(10, 0)
        form.expected_return_time.data = time(17, 0)

    if form.validate_on_submit():
        clean_reason = " ".join(form.reason.data.strip().split())
        recent_cutoff = utc_now() - timedelta(seconds=15)
        duplicate = GatePass.query.filter(
            GatePass.student_id == current_user.id,
            GatePass.leaving_date == form.leaving_date.data,
            GatePass.reason == clean_reason,
            GatePass.status == GatePass.STATUS_PENDING,
            GatePass.created_at >= recent_cutoff,
        ).first()

        if duplicate:
            flash("Your request was already submitted. Showing your pending pass.", "info")
            return redirect(url_for("student.pass_response", pass_id=duplicate.id))

        gate_pass = GatePass(
            student_id=current_user.id,
            applicant_name=form.applicant_name.data.strip(),
            register_number=form.register_number.data.strip().upper(),
            department=form.department.data.strip(),
            reason=clean_reason,
            leaving_date=form.leaving_date.data,
            leaving_time=form.leaving_time.data,
            expected_return_time=form.expected_return_time.data,
            status=GatePass.STATUS_PENDING,
        )
        db.session.add(gate_pass)
        db.session.flush()

        notify_admins_new_application(gate_pass)
        record_activity(
            current_user.id,
            "PASS_APPLIED",
            "GatePass",
            gate_pass.id,
            f"Submitted {gate_pass.pass_code} for {gate_pass.leaving_date.isoformat()}",
        )
        db.session.commit()

        flash(f"Application {gate_pass.pass_code} submitted for review.", "success")
        return redirect(url_for("student.pass_response", pass_id=gate_pass.id))

    return render_template(
        "student/apply.html",
        form=form,
        min_date=date.today().isoformat(),
        max_date=(date.today() + timedelta(days=30)).isoformat(),
    )


@student_bp.route("/pass/<int:pass_id>")
@student_required
def pass_response(pass_id: int):
    gate_pass = db.get_or_404(GatePass, pass_id)
    if gate_pass.student_id != current_user.id:
        abort(403)

    if gate_pass.is_approved and gate_pass.qr_token:
        qr_dir = Path(current_app.config["QR_OUTPUT_DIR"])
        if not gate_pass.qr_image_filename or not (qr_dir / gate_pass.qr_image_filename).exists():
            gate_pass.qr_image_filename = generate_qr_image(
                gate_pass.qr_token,
                gate_pass.pass_code,
                str(qr_dir),
            )
            db.session.commit()

    return render_template(
        "student/response.html",
        gate_pass=gate_pass,
        today=date.today(),
    )


@student_bp.route("/pass/<int:pass_id>/download-qr")
@student_required
def download_qr(pass_id: int):
    gate_pass = db.get_or_404(GatePass, pass_id)
    if gate_pass.student_id != current_user.id:
        abort(403)

    if not gate_pass.is_approved or not gate_pass.qr_token:
        abort(404)

    qr_dir = Path(current_app.config["QR_OUTPUT_DIR"])
    if not gate_pass.qr_image_filename or not (qr_dir / gate_pass.qr_image_filename).exists():
        gate_pass.qr_image_filename = generate_qr_image(
            gate_pass.qr_token,
            gate_pass.pass_code,
            str(qr_dir),
        )
        db.session.commit()

    qr_path = (qr_dir / Path(gate_pass.qr_image_filename).name).resolve()
    if qr_dir.resolve() not in qr_path.parents or not qr_path.exists():
        abort(404)

    record_activity(
        current_user.id,
        "QR_DOWNLOADED",
        "GatePass",
        gate_pass.id,
        f"Downloaded QR for {gate_pass.pass_code}",
    )
    db.session.commit()

    return send_file(
        qr_path,
        mimetype="image/png",
        as_attachment=True,
        download_name=f"{gate_pass.pass_code}.png",
    )
