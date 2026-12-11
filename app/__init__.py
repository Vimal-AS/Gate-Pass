from datetime import date
import os
from flask import Flask, jsonify, render_template, request
from flask_login import current_user
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix

from config import CONFIG_MAP
from app.extensions import csrf, db, limiter, login_manager


def _ensure_sqlite_columns() -> None:
    """Safely add new columns to existing SQLite tables without requiring manual migrations."""
    if db.engine.dialect.name != "sqlite":
        return

    user_rows = db.session.execute(text("PRAGMA table_info(users)")).fetchall()
    user_cols = {row[1] for row in user_rows}
    added = False
    if "supabase_uid" not in user_cols:
        db.session.execute(text("ALTER TABLE users ADD COLUMN supabase_uid VARCHAR(64)"))
        added = True

    rows = db.session.execute(text("PRAGMA table_info(gate_passes)")).fetchall()
    existing = {row[1] for row in rows}
    migrations = {
        "leaving_time": "TIME",
        "expected_return_time": "TIME",
        "returned_at": "DATETIME",
        "overdue_notified_at": "DATETIME",
    }
    for col_name, col_type in migrations.items():
        if col_name not in existing:
            db.session.execute(text(f"ALTER TABLE gate_passes ADD COLUMN {col_name} {col_type}"))
            added = True
    if added:
        db.session.commit()


def create_app(config_name: str | None = None) -> Flask:
    """Application factory for SmartGate."""
    if config_name is None:
        config_name = os.getenv("FLASK_ENV", "development").lower()
    if config_name not in CONFIG_MAP:
        config_name = "development"

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(CONFIG_MAP[config_name])
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["QR_OUTPUT_DIR"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    from app.auth.routes import auth_bp
    from app.student.routes import student_bp
    from app.admin.routes import admin_bp
    from app.api.routes import api_bp
    from app.main.routes import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    with app.app_context():
        from app import models  # noqa: F401
        db.create_all()
        _ensure_sqlite_columns()

    @app.context_processor
    def inject_globals():
        from app.utils.supabase_auth import is_supabase_enabled

        unread_count = 0
        if current_user.is_authenticated:
            from app.models import Notification
            unread_count = Notification.query.filter_by(
                user_id=current_user.id, is_read=False
            ).count()
        return {
            "current_year": date.today().year,
            "unread_notifications_count": unread_count,
            "supabase_auth_enabled": is_supabase_enabled(),
        }

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    def _error_response(status_code: int, template: str, title: str, message: str):
        if request.path.startswith("/api/"):
            return jsonify({"error": title, "message": message, "status": status_code}), status_code
        return render_template(template, title=title, message=message, status_code=status_code), status_code

    @app.errorhandler(403)
    def forbidden(_err):
        return _error_response(
            403,
            "errors/403.html",
            "Access Restricted",
            "You do not have permission to view this resource.",
        )

    @app.errorhandler(404)
    def not_found(_err):
        return _error_response(
            404,
            "errors/404.html",
            "Page Not Found",
            "The gate pass or page you requested could not be found.",
        )

    @app.errorhandler(429)
    def rate_limited(_err):
        return _error_response(
            429,
            "errors/429.html",
            "Too Many Attempts",
            "For security, please wait a moment before trying again.",
        )

    @app.errorhandler(500)
    def server_error(_err):
        db.session.rollback()
        return _error_response(
            500,
            "errors/500.html",
            "Unexpected Server Error",
            "Something went wrong on our side. Please try again shortly.",
        )

    return app
