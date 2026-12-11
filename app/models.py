from datetime import date, datetime, time, timezone
import uuid
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager


def utc_now() -> datetime:
    """Return current UTC time as a naive datetime for consistent SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_pass_code() -> str:
    """Generate a human-friendly unique pass reference code."""
    year = date.today().year
    suffix = uuid.uuid4().hex[:6].upper()
    return f"SG-{year}-{suffix}"


class User(UserMixin, db.Model):
    """Application user representing either a Student or an Admin."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    supabase_uid = db.Column(db.String(64), unique=True, nullable=True, index=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    register_number = db.Column(db.String(32), unique=True, nullable=True, index=True)
    department = db.Column(db.String(80), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student", index=True)
    is_active_account = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    passes = db.relationship(
        "GatePass",
        foreign_keys="GatePass.student_id",
        back_populates="student",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    reviewed_passes = db.relationship(
        "GatePass",
        foreign_keys="GatePass.reviewed_by",
        back_populates="reviewer",
        lazy="dynamic",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    @property
    def is_active(self) -> bool:
        return self.is_active_account

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_student(self) -> bool:
        return self.role == "student"

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email} ({self.role})>"


@login_manager.user_loader
def load_user(user_id: str):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


class GatePass(db.Model):
    """Digital gate pass application submitted by a student and reviewed by an admin."""

    __tablename__ = "gate_passes"

    STATUS_PENDING = "Pending"
    STATUS_APPROVED = "Approved"
    STATUS_REJECTED = "Rejected"
    VALID_STATUSES = (STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED)

    id = db.Column(db.Integer, primary_key=True)
    pass_code = db.Column(
        db.String(24), unique=True, nullable=False, default=generate_pass_code, index=True
    )
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    applicant_name = db.Column(db.String(100), nullable=False)
    register_number = db.Column(db.String(32), nullable=False, index=True)
    department = db.Column(db.String(80), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    leaving_date = db.Column(db.Date, nullable=False, index=True)
    leaving_time = db.Column(db.Time, nullable=True)
    expected_return_time = db.Column(db.Time, nullable=True)

    status = db.Column(db.String(20), nullable=False, default=STATUS_PENDING, index=True)
    admin_remark = db.Column(db.Text, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)

    qr_token = db.Column(db.String(512), unique=True, nullable=True)
    qr_image_filename = db.Column(db.String(128), nullable=True)
    token_expires_at = db.Column(db.DateTime, nullable=True)

    is_used = db.Column(db.Boolean, default=False, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    returned_at = db.Column(db.DateTime, nullable=True)
    overdue_notified_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    student = db.relationship("User", foreign_keys=[student_id], back_populates="passes")
    reviewer = db.relationship("User", foreign_keys=[reviewed_by], back_populates="reviewed_passes")

    @property
    def is_pending(self) -> bool:
        return self.status == self.STATUS_PENDING

    @property
    def is_approved(self) -> bool:
        return self.status == self.STATUS_APPROVED

    @property
    def is_rejected(self) -> bool:
        return self.status == self.STATUS_REJECTED

    @property
    def is_valid_today(self) -> bool:
        return self.is_approved and self.leaving_date == date.today() and not self.is_used

    @property
    def is_expired(self) -> bool:
        return date.today() > self.leaving_date

    @property
    def is_returned(self) -> bool:
        return self.returned_at is not None

    @property
    def expected_return_dt(self) -> datetime:
        cutoff_time = self.expected_return_time or time(23, 59, 59)
        return datetime.combine(self.leaving_date, cutoff_time)

    @property
    def is_overdue(self) -> bool:
        return (
            self.is_approved
            and self.is_used
            and not self.is_returned
            and datetime.now() > self.expected_return_dt
        )

    @property
    def return_status_label(self) -> str:
        if not self.is_approved:
            return "-"
        if self.is_returned:
            return "Returned"
        if self.is_overdue:
            return "Overdue"
        if self.is_used:
            return "Out of Campus"
        return "Not Yet Exited"

    def to_summary_dict(self) -> dict:
        return {
            "id": self.id,
            "pass_code": self.pass_code,
            "applicant_name": self.applicant_name,
            "register_number": self.register_number,
            "department": self.department,
            "reason": self.reason,
            "leaving_date": self.leaving_date.isoformat(),
            "leaving_time": self.leaving_time.strftime("%H:%M") if self.leaving_time else None,
            "expected_return_time": (
                self.expected_return_time.strftime("%H:%M") if self.expected_return_time else None
            ),
            "status": self.status,
            "admin_remark": self.admin_remark or "",
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "created_at": self.created_at.isoformat(),
            "is_used": self.is_used,
            "used_at": self.used_at.isoformat() if self.used_at else None,
            "is_returned": self.is_returned,
            "returned_at": self.returned_at.isoformat() if self.returned_at else None,
            "is_overdue": self.is_overdue,
            "return_status": self.return_status_label,
            "has_qr": bool(self.qr_token and self.is_approved),
        }

    def __repr__(self) -> str:
        return f"<GatePass {self.pass_code} ({self.status})>"


class Notification(db.Model):
    """In-app notification delivered to students or admins."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    pass_id = db.Column(db.Integer, db.ForeignKey("gate_passes.id"), nullable=True)
    title = db.Column(db.String(120), nullable=False)
    message = db.Column(db.String(300), nullable=False)
    kind = db.Column(db.String(20), nullable=False, default="info")
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    user = db.relationship("User", back_populates="notifications")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "pass_id": self.pass_id,
            "title": self.title,
            "message": self.message,
            "kind": self.kind,
            "link": self.link,
            "is_read": self.is_read,
            "created_at": self.created_at.strftime("%b %d, %H:%M"),
            "created_at_iso": self.created_at.isoformat() + "Z",
        }


class ActivityLog(db.Model):
    """Audit trail of key gate pass, approval, and scan events."""

    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    action = db.Column(db.String(64), nullable=False, index=True)
    target_type = db.Column(db.String(32), nullable=False)
    target_id = db.Column(db.Integer, nullable=True)
    details = db.Column(db.String(300), nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    actor = db.relationship("User", foreign_keys=[actor_id])
