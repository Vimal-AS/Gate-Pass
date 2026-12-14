from datetime import date, time, timedelta
from app import create_app
from app.extensions import db
from app.models import GatePass, Notification, User
from app.utils.qr import generate_qr_image
from app.utils.supabase_auth import is_supabase_enabled, supabase_admin_create_user
from app.utils.tokens import generate_pass_token


def seed_database():
    app = create_app()
    with app.app_context():
        db.create_all()

        admin_email = app.config["ADMIN_EMAIL"].strip().lower()
        admin = User.query.filter_by(email=admin_email).first()
        if not admin:
            admin = User(
                name=app.config["ADMIN_NAME"],
                email=admin_email,
                department="Campus Administration",
                role="admin",
            )
            admin.set_password(app.config["ADMIN_PASSWORD"])
            db.session.add(admin)
            db.session.flush()
            print(f"[seed] Created admin: {admin.email}")
        else:
            was_role = admin.role
            admin.role = "admin"
            admin.name = app.config["ADMIN_NAME"]
            admin.department = "Campus Administration"
            admin.set_password(app.config["ADMIN_PASSWORD"])
            if was_role != "admin":
                print(f"[seed] Promoted existing user to admin: {admin.email}")
            else:
                print(f"[seed] Admin synced: {admin.email}")

        student_email = app.config["DEMO_STUDENT_EMAIL"].strip().lower()
        student = User.query.filter_by(email=student_email).first()
        if not student:
            student = User(
                name="Aarav Sharma",
                email=student_email,
                register_number="22CSE042",
                department="Computer Science & Engineering",
                role="student",
            )
            student.set_password(app.config["DEMO_STUDENT_PASSWORD"])
            db.session.add(student)
            db.session.flush()
            print(f"[seed] Created demo student: {student.email}")
        else:
            print(f"[seed] Demo student already exists: {student.email}")

        if GatePass.query.count() == 0:
            today = date.today()
            approved_pass = GatePass(
                student_id=student.id,
                applicant_name=student.name,
                register_number=student.register_number,
                department=student.department,
                reason="Dental appointment at City General Hospital with parent permission.",
                leaving_date=today,
                leaving_time=time(10, 30),
                expected_return_time=time(16, 30),
                status=GatePass.STATUS_APPROVED,
                admin_remark="Verified parent confirmation. Valid for today's exit.",
                reviewed_by=admin.id,
            )
            db.session.add(approved_pass)
            db.session.flush()
            token, expires_at = generate_pass_token(approved_pass.id, approved_pass.leaving_date)
            approved_pass.qr_token = token
            approved_pass.token_expires_at = expires_at
            approved_pass.qr_image_filename = generate_qr_image(
                token, approved_pass.pass_code, app.config["QR_OUTPUT_DIR"]
            )

            pending_pass = GatePass(
                student_id=student.id,
                applicant_name=student.name,
                register_number=student.register_number,
                department=student.department,
                reason="Attending inter-collegiate hackathon briefing at Tech Park.",
                leaving_date=today + timedelta(days=1),
                leaving_time=time(9, 0),
                expected_return_time=time(18, 0),
                status=GatePass.STATUS_PENDING,
            )
            db.session.add(pending_pass)
            db.session.flush()

            db.session.add(
                Notification(
                    user_id=student.id,
                    pass_id=approved_pass.id,
                    title="Gate Pass Approved",
                    message=f"Pass {approved_pass.pass_code} is approved. Your QR pass is ready.",
                    kind="success",
                    link=f"/student/pass/{approved_pass.id}",
                )
            )
            db.session.add(
                Notification(
                    user_id=admin.id,
                    pass_id=pending_pass.id,
                    title="New Gate Pass Request",
                    message=f"{pending_pass.applicant_name} ({pending_pass.register_number}) requested exit.",
                    kind="info",
                    link=f"/admin/passes/{pending_pass.id}",
                )
            )
            print("[seed] Created sample gate passes and notifications.")

        db.session.commit()

        if is_supabase_enabled() and app.config.get("SUPABASE_SERVICE_ROLE_KEY"):
            for u, raw_pw in (
                (admin, app.config["ADMIN_PASSWORD"]),
                (student, app.config["DEMO_STUDENT_PASSWORD"]),
            ):
                ok, sb_payload, _ = supabase_admin_create_user(
                    email=u.email,
                    password=raw_pw,
                    metadata={
                        "name": u.name,
                        "register_number": u.register_number,
                        "department": u.department,
                        "role": u.role,
                    },
                )
                if ok and sb_payload.get("id") and not u.supabase_uid:
                    u.supabase_uid = sb_payload["id"]
                    db.session.commit()
                    print(f"[seed] Synced user to Supabase Auth: {u.email}")

        print("[seed] Database ready.")


if __name__ == "__main__":
    seed_database()
