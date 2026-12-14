"""QR Code cho lệnh sản xuất và tra cứu nhanh hồ sơ MES1412."""
from io import BytesIO

import qrcode
from qrcode.constants import ERROR_CORRECT_M

from db.database import fetch_one, transaction
from services.common import now_str

QR_PREFIX = "MES1412|ORDER|"


def get_order_qr_payload(ma_lsx: str) -> str:
    """Tạo hoặc lấy payload QR ổn định cho một lệnh sản xuất."""
    if not fetch_one("SELECT 1 ok FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)):
        raise ValueError(f"Không tìm thấy lệnh sản xuất {ma_lsx}")
    existing = fetch_one("SELECT qr_payload FROM qr_lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,))
    if existing:
        return existing["qr_payload"]
    payload = f"{QR_PREFIX}{ma_lsx}"
    with transaction() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO qr_lenh_san_xuat(ma_lsx,qr_payload,tao_luc) VALUES(?,?,?)",
            (ma_lsx, payload, now_str()),
        )
    row = fetch_one("SELECT qr_payload FROM qr_lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,))
    return row["qr_payload"]


def generate_order_qr_png(ma_lsx: str) -> bytes:
    """Trả ảnh PNG QR, có thể hiển thị hoặc tải về từ Streamlit."""
    payload = get_order_qr_payload(ma_lsx)
    code = qrcode.QRCode(version=None, error_correction=ERROR_CORRECT_M, box_size=8, border=4)
    code.add_data(payload)
    code.make(fit=True)
    image = code.make_image(fill_color="black", back_color="white")
    stream = BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def parse_order_qr_payload(value: str) -> str:
    """Đọc chuỗi từ máy quét QR dạng bàn phím, hoặc mã lệnh nhập trực tiếp."""
    text = (value or "").strip()
    if not text:
        raise ValueError("Hãy quét hoặc nhập nội dung QR")
    if text.startswith(QR_PREFIX):
        ma_lsx = text[len(QR_PREFIX):].strip()
    elif text.startswith("MES1412|"):
        parts = text.split("|")
        if len(parts) != 3 or parts[1] != "ORDER":
            raise ValueError("Định dạng QR MES1412 không hợp lệ")
        ma_lsx = parts[2].strip()
    else:
        # Cho phép máy quét cấu hình chỉ trả về mã lệnh LSX.
        ma_lsx = text
    if not ma_lsx or not fetch_one("SELECT 1 ok FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)):
        raise ValueError(f"Không tìm thấy lệnh tương ứng với QR: {ma_lsx or text}")
    return ma_lsx
