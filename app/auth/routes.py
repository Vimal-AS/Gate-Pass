from urllib.parse import urljoin, urlparse
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth.forms import AdminLoginForm, StudentLoginForm, StudentRegisterForm
from app.extensions import db, limiter
from app.models import User
from app.utils.notifications import record_activity

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _is_safe_redirect(target: str | None) -> bool:
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


def _redirect_authenticated_user():
    if current_user.is_admin:
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("student.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute;40 per hour", methods=["POST"])
def student_login():
    if current_user.is_authenticated:
        return _redirect_authenticated_user()

    form = StudentLoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email, role="student").first()

        if user and user.is_active and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            record_activity(user.id, "STUDENT_LOGIN", "User", user.id, f"Student {user.email} signed in")
            db.session.commit()
            flash(f"Welcome back, {user.name.split()[0]}.", "success")

            next_url = request.args.get("next")
            if _is_safe_redirect(next_url) and not next_url.startswith("/admin"):
                return redirect(next_url)
            return redirect(url_for("student.dashboard"))

        record_activity(None, "STUDENT_LOGIN_FAILED", "User", None, f"Failed login for {email}")
        db.session.commit()
        flash("Invalid student email or password.", "danger")

    return render_template("auth/student_login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("8 per minute;25 per hour", methods=["POST"])
def student_register():
    if current_user.is_authenticated:
        return _redirect_authenticated_user()

    form = StudentRegisterForm()
    if form.validate_on_submit():
        user = User(
            name=form.name.data.strip(),
            email=form.email.data.strip().lower(),
            register_number=form.register_number.data.strip().upper(),
            department=form.department.data.strip(),
            role="student",
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()
        record_activity(
            user.id,
            "STUDENT_REGISTER",
            "User",
            user.id,
            f"Registered student {user.register_number}",
        )
        db.session.commit()

        login_user(user)
        flash("Account created! You can now apply for a digital gate pass.", "success")
        return redirect(url_for("student.dashboard"))

    return render_template("auth/student_register.html", form=form)


@auth_bp.route("/admin/login", methods=["GET", "POST"])
@limiter.limit("8 per minute;30 per hour", methods=["POST"])
def admin_login():
    if current_user.is_authenticated:
        return _redirect_authenticated_user()

    form = AdminLoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email, role="admin").first()

        if user and user.is_active and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            record_activity(user.id, "ADMIN_LOGIN", "User", user.id, f"Admin {user.email} signed in")
            db.session.commit()
            flash("Signed in to Admin Console.", "success")

            next_url = request.args.get("next")
            if _is_safe_redirect(next_url):
                return redirect(next_url)
            return redirect(url_for("admin.dashboard"))

        record_activity(None, "ADMIN_LOGIN_FAILED", "User", None, f"Failed admin login for {email}")
        db.session.commit()
        flash("Invalid administrator credentials.", "danger")

    return render_template("auth/admin_login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    user_id = current_user.id
    role = current_user.role
    record_activity(user_id, "LOGOUT", "User", user_id, f"{role} signed out")
    db.session.commit()
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.landing"))
