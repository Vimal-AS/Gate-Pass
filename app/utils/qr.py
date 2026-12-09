import os
from pathlib import Path
import qrcode
from qrcode.constants import ERROR_CORRECT_M
from PIL import Image


def generate_qr_image(token: str, pass_code: str, output_dir: str) -> str:
    """
    Generate a crisp QR code PNG encoding ONLY the signed token string.
    Returns the generated filename relative to output_dir.
    """
    os.makedirs(output_dir, exist_ok=True)
    safe_code = "".join(ch for ch in pass_code if ch.isalnum() or ch in ("-", "_"))
    filename = f"qr_{safe_code}.png"
    target_path = Path(output_dir) / filename

    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(token)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#0b1220", back_color="#ffffff").convert("RGB")
    img = img.resize((360, 360), Image.Resampling.NEAREST)
    img.save(target_path, format="PNG", optimize=True)
    return filename


def remove_qr_image(filename: str | None, output_dir: str) -> None:
    """Delete a QR image file if it exists."""
    if not filename:
        return
    path = Path(output_dir) / Path(filename).name
    if path.exists() and path.is_file():
        path.unlink()
