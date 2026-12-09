from functools import wraps
from flask import abort, redirect, request, url_for
from flask_login import current_user


def student_required(view_func):
    """Restrict route access to authenticated student users."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.student_login", next=request.path))
        if not current_user.is_student:
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped


def admin_required(view_func):
    """Restrict route access to authenticated admin users."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.admin_login", next=request.path))
        if not current_user.is_admin:
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped
