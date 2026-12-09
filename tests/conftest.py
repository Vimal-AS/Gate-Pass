import re
import tempfile
import pytest

from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture
def app():
    with tempfile.TemporaryDirectory() as qr_tmp:
        app = create_app("testing")
        app.config["QR_OUTPUT_DIR"] = qr_tmp
        with app.app_context():
            db.create_all()
            admin = User(
                name="Test Warden",
                email="admin@smartgate.edu",
                department="Campus Administration",
                role="admin",
            )
            admin.set_password("Admin@SmartGate2026")

            student1 = User(
                name="Aarav Sharma",
                email="aarav@smartgate.edu",
                register_number="22CSE001",
                department="Computer Science & Engineering",
                role="student",
            )
            student1.set_password("Password123")

            student2 = User(
                name="Meera Nair",
                email="meera@smartgate.edu",
                register_number="22IT002",
                department="Information Technology",
                role="student",
            )
            student2.set_password("Password123")

            db.session.add_all([admin, student1, student2])
            db.session.commit()
            yield app
            db.session.remove()
            db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def extract_csrf_token(html_bytes: bytes) -> str:
    html = html_bytes.decode("utf-8", errors="ignore")
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    if not match:
        match = re.search(r'<meta name="csrf-token" content="([^"]+)"', html)
    assert match, "CSRF token not found in response HTML"
    return match.group(1)


def login_student(client, email="aarav@smartgate.edu", password="Password123"):
    page = client.get("/auth/login")
    token = extract_csrf_token(page.data)
    return client.post(
        "/auth/login",
        data={"csrf_token": token, "email": email, "password": password},
        follow_redirects=True,
    )


def login_admin(client, email="admin@smartgate.edu", password="Admin@SmartGate2026"):
    page = client.get("/auth/admin/login")
    token = extract_csrf_token(page.data)
    return client.post(
        "/auth/admin/login",
        data={"csrf_token": token, "email": email, "password": password},
        follow_redirects=True,
    )
