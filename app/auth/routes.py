import secrets
from urllib.parse import urljoin, urlparse
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth.forms import (
    AdminLoginForm,
    ForgotPasswordForm,
    ResetPasswordForm,
    StudentLoginForm,
    StudentRegisterForm,
)
from app.extensions import db, limiter
from app.models import User
from app.utils.notifications import record_activity
from app.utils.supabase_auth import (
    is_supabase_enabled,
    supabase_send_password_reset,
    supabase_signin_password,
    supabase_signout,
    supabase_signup,
    supabase_update_password,
)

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


def _sync_supabase_user(sb_user: dict, expected_role: str) -> tuple[User | None, str]:
    """
    Find or provision a local User row matching an authenticated Supabase user.
    Enforces role isolation between Student and Admin portals.
    """
    uid = sb_user.get("id")
    email = (sb_user.get("email") or "").strip().lower()
    meta = sb_user.get("user_metadata") or {}

    if not email:
        return None, "Authentication response did not include an email."

    user = None
    if uid:
        user = User.query.filter_by(supabase_uid=uid).first()
    if not user:
        user = User.query.filter_by(email=email).first()

    if user:
        if user.role != expected_role:
            return None, "role_mismatch"
        if uid and not user.supabase_uid:
            user.supabase_uid = uid
        if not user.is_active:
            return None, "This account is currently disabled."
        return user, ""

    meta_role = str(meta.get("role") or "student").strip().lower()
    if meta_role != expected_role:
        return None, "role_mismatch"

    regno = (meta.get("register_number") or "").strip().upper() or None
    if expected_role == "student" and not regno:
        regno = f"SB-{(uid or secrets.token_hex(4))[:8].upper()}"

    user = User(
        supabase_uid=uid,
        name=(meta.get("name") or email.split("@")[0])[:100],
        email=email,
        register_number=regno,
        department=(
            (meta.get("department") or "Other")[:80]
            if expected_role == "student"
            else "Campus Administration"
        ),
        role=expected_role,
    )
    user.set_password(secrets.token_urlsafe(32))
    db.session.add(user)
    db.session.flush()
    return user, ""


def _authenticate_portal_login(
    email: str,
    raw_password: str,
    remember_me: bool,
    expected_role: str,
    fail_message: str,
) -> tuple[User | None, str]:
    """Authenticate via Supabase (when enabled) or local password hash, enforcing role."""
    if is_supabase_enabled():
        ok, payload, err_msg = supabase_signin_password(email, raw_password)
        if not ok:
            record_activity(
                None,
                f"{expected_role.upper()}_LOGIN_FAILED",
                "User",
                None,
                f"Supabase failed login for {email}",
            )
            db.session.commit()
            return None, err_msg or fail_message

        user, sync_err = _sync_supabase_user(payload.get("user") or {}, expected_role)
        if not user:
            db.session.rollback()
            return None, fail_message if sync_err == "role_mismatch" else sync_err

        session["supabase_access_token"] = payload.get("access_token")
        login_user(user, remember=remember_me)
        record_activity(
            user.id,
            f"{expected_role.upper()}_LOGIN",
            "User",
            user.id,
            f"Supabase login {user.email}",
        )
        db.session.commit()
        return user, ""

    user = User.query.filter_by(email=email, role=expected_role).first()
    if user and user.is_active and user.check_password(raw_password):
        login_user(user, remember=remember_me)
        record_activity(
            user.id,
            f"{expected_role.upper()}_LOGIN",
            "User",
            user.id,
            f"{expected_role} {user.email} signed in",
        )
        db.session.commit()
        return user, ""

    record_activity(
        None,
        f"{expected_role.upper()}_LOGIN_FAILED",
        "User",
        None,
        f"Failed login for {email}",
    )
    db.session.commit()
    return None, fail_message


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute;40 per hour", methods=["POST"])
def student_login():
    if current_user.is_authenticated:
        return _redirect_authenticated_user()

    form = StudentLoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user, err_msg = _authenticate_portal_login(
            email=email,
            raw_password=form.password.data,
            remember_me=form.remember_me.data,
            expected_role="student",
            fail_message="Invalid student email or password.",
        )
        if user:
            flash(f"Welcome back, {user.name.split()[0]}.", "success")
            next_url = request.args.get("next")
            if _is_safe_redirect(next_url) and not next_url.startswith("/admin"):
                return redirect(next_url)
            return redirect(url_for("student.dashboard"))
        flash(err_msg, "danger")

    return render_template("auth/student_login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("8 per minute;25 per hour", methods=["POST"])
def student_register():
    if current_user.is_authenticated:
        return _redirect_authenticated_user()

    form = StudentRegisterForm()
    if form.validate_on_submit():
        name = form.name.data.strip()
        email = form.email.data.strip().lower()
        regno = form.register_number.data.strip().upper()
        dept = form.department.data.strip()

        supabase_uid = None
        sb_access_token = None

        if is_supabase_enabled():
            ok, payload, err_msg = supabase_signup(
                email=email,
                password=form.password.data,
                metadata={
                    "name": name,
                    "register_number": regno,
                    "department": dept,
                    "role": "student",
                },
            )
            if not ok:
                flash(err_msg, "danger")
                return render_template("auth/student_register.html", form=form)

            sb_user = payload.get("user") or payload
            supabase_uid = sb_user.get("id")
            sb_access_token = payload.get("access_token")

        user = User(
            supabase_uid=supabase_uid,
            name=name,
            email=email,
            register_number=regno,
            department=dept,
            role="student",
        )
        user.set_password(
            secrets.token_urlsafe(32) if is_supabase_enabled() else form.password.data
        )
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

        if is_supabase_enabled() and not sb_access_token:
            flash("Account created! Please confirm your email inbox, then sign in.", "info")
            return redirect(url_for("auth.student_login"))

        if sb_access_token:
            session["supabase_access_token"] = sb_access_token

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
        user, err_msg = _authenticate_portal_login(
            email=email,
            raw_password=form.password.data,
            remember_me=form.remember_me.data,
            expected_role="admin",
            fail_message="Invalid administrator credentials.",
        )
        if user:
            flash("Signed in to Admin Console.", "success")
            next_url = request.args.get("next")
            if _is_safe_redirect(next_url):
                return redirect(next_url)
            return redirect(url_for("admin.dashboard"))
        flash(err_msg, "danger")

    return render_template("auth/admin_login.html", form=form)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("6 per minute;20 per hour", methods=["POST"])
def forgot_password():
    if current_user.is_authenticated:
        return _redirect_authenticated_user()

    form = ForgotPasswordForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if is_supabase_enabled():
            redirect_to = url_for("auth.reset_password", _external=True)
            supabase_send_password_reset(email, redirect_to)
            flash(
                "If an account exists for that email, a password recovery link has been sent.",
                "info",
            )
        else:
            flash(
                "Password recovery emails require Supabase Auth configuration. Contact your campus admin for local resets.",
                "info",
            )
        return redirect(url_for("auth.student_login"))

    return render_template("auth/forgot_password.html", form=form)


@auth_bp.route("/reset-password", methods=["GET", "POST"])
@limiter.limit("6 per minute;20 per hour", methods=["POST"])
def reset_password():
    if current_user.is_authenticated:
        return _redirect_authenticated_user()

    form = ResetPasswordForm()
    if form.validate_on_submit():
        if not is_supabase_enabled():
            flash("Supabase Auth is not enabled on this server.", "warning")
            return redirect(url_for("auth.student_login"))

        ok, err_msg = supabase_update_password(form.access_token.data.strip(), form.password.data)
        if ok:
            flash("Your password has been updated. Please sign in with your new password.", "success")
            return redirect(url_for("auth.student_login"))

        flash(err_msg or "Unable to reset password. Request a fresh link.", "danger")

    return render_template("auth/reset_password.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    user_id = current_user.id
    role = current_user.role
    supabase_signout(session.pop("supabase_access_token", None))
    record_activity(user_id, "LOGOUT", "User", user_id, f"{role} signed out")
    db.session.commit()
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.landing"))
