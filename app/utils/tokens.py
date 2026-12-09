from datetime import date, datetime, time
import uuid
from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer


def _get_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(
        secret_key=current_app.config["SECRET_KEY"],
        salt=current_app.config["QR_SIGNING_SALT"],
    )


def generate_pass_token(pass_id: int, leaving_date: date) -> tuple[str, datetime]:
    """
    Create a tamper-proof signed token encoding ONLY pass_id, random UUID jti,
    and the valid date — never raw personal data.
    """
    serializer = _get_serializer()
    payload = {
        "pid": pass_id,
        "jti": uuid.uuid4().hex,
        "vdate": leaving_date.isoformat(),
    }
    token = serializer.dumps(payload)
    expires_at = datetime.combine(leaving_date, time(23, 59, 59))
    return token, expires_at


def verify_pass_token(token: str, max_age_seconds: int = 60 * 60 * 24 * 31) -> tuple[bool, dict | None, str]:
    """
    Verify cryptographic signature and structural integrity of a QR token.
    Returns (is_valid, payload_dict, error_reason).
    """
    if not token or not isinstance(token, str):
        return False, None, "Missing QR token."

    serializer = _get_serializer()
    try:
        payload = serializer.loads(token.strip(), max_age=max_age_seconds)
    except SignatureExpired:
        return False, None, "QR token signature has expired."
    except BadSignature:
        return False, None, "Invalid or tampered QR token."

    if not isinstance(payload, dict) or "pid" not in payload or "vdate" not in payload or "jti" not in payload:
        return False, None, "Malformed QR token payload."

    return True, payload, ""
