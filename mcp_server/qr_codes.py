import io
import uuid
from pathlib import Path

import qrcode
from qrcode.constants import ERROR_CORRECT_M

QR_CACHE_DIR = Path(__file__).parent / "qr_cache"
QR_CACHE_DIR.mkdir(exist_ok=True)


def _build_qr_image(data: str):
    qr = qrcode.QRCode(
        version=1,
        error_correction=ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white")


def generate_qr_file(data: str) -> tuple[str, bytes]:
    img = _build_qr_image(data)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    png_bytes = buffer.getvalue()
    filename = f"{uuid.uuid4().hex}.png"
    (QR_CACHE_DIR / filename).write_bytes(png_bytes)
    return filename, png_bytes
