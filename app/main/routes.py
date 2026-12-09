from flask import Blueprint, render_template, request
from flask_login import current_user, login_required

from app.models import Notification
from app.utils.decorators import admin_required

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    return render_template("landing.html")


@main_bp.route("/notifications")
@login_required
def notifications_page():
    filter_mode = request.args.get("filter", "all")
    query = Notification.query.filter_by(user_id=current_user.id)
    if filter_mode == "unread":
        query = query.filter_by(is_read=False)
    items = query.order_by(Notification.created_at.desc()).all()
    unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return render_template(
        "notifications.html",
        notifications=items,
        unread_count=unread_count,
        filter_mode=filter_mode,
    )


@main_bp.route("/gate/scan")
@admin_required
def gate_scanner():
    return render_template("admin/gate_scan.html")
