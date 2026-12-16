"""Thành phần giao diện dùng chung: chọn vai trò, kiểm tra quyền, khởi tạo CSDL."""
import os
import csv
import streamlit as st
from db import database as db

ROLES = [
    "Quản đốc",
    "Quản trị hệ thống",
    "Kế hoạch viên",
    "Tổ trưởng ca",
    "Công nhân vận hành",
    "Nhân viên QC",
]

ROLE_PAGES = {
    "Quản trị hệ thống": ["Dữ liệu nền"],
    "Kế hoạch viên": ["Điều độ"],
    "Tổ trưởng ca": ["Điều độ", "Thực thi, WIP", "Thiết bị, OEE"],
    "Công nhân vận hành": ["Thực thi, WIP"],
    "Nhân viên QC": ["Chất lượng"],
    "Quản đốc": ["Tất cả các trang"],
}


def _switch_to_manager():
    """Callback chuyển nhanh sang vai trò có quyền xem toàn bộ trang."""
    st.session_state["vai_tro"] = "Quản đốc"


def _master_data_csv_mismatch():
    """Phát hiện CSDL SQLite có danh mục sản phẩm khác CSV hiện hành; không tự ý ghi đè."""
    csv_path = os.path.join(db.CSV_DIR, "san_pham.csv")
    try:
        with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        csv_items = {
            (str(row.get("ma_san_pham", "")).strip(), str(row.get("ten_san_pham", "")).strip())
            for row in rows
        }
        db_df = db.query_df("SELECT ma_san_pham, ten_san_pham FROM san_pham")
        db_items = {
            (str(row.ma_san_pham).strip(), str(row.ten_san_pham).strip())
            for row in db_df.itertuples(index=False)
        }
        return bool(csv_items) and csv_items != db_items
    except Exception:
        # Không chặn ứng dụng chỉ vì không đọc được tệp kiểm tra.
        return False


def sidebar():
    """Thanh bên chung; Quản đốc là vai trò mặc định để xem được toàn hệ thống."""
    if "vai_tro" not in st.session_state:
        st.session_state["vai_tro"] = "Quản đốc"
    st.sidebar.selectbox(
        "Vai trò đăng nhập",
        ROLES,
        key="vai_tro",
        help="Vai trò dùng để mô phỏng phân quyền người dùng MES theo tài liệu thực hành.",
    )
    role = st.session_state.get("vai_tro", "Quản đốc")
    if role != "Quản đốc":
        st.sidebar.button(
            "Chuyển nhanh sang Quản đốc",
            use_container_width=True,
            on_click=_switch_to_manager,
            help="Quản đốc có thể xem tất cả sáu trang MES.",
        )
    st.sidebar.caption("Trang được phép: " + ", ".join(ROLE_PAGES.get(role, [])))

    if not os.path.exists(db.db_file()):
        db.reset_db()
    else:
        # Migration nhẹ, tương thích DB cũ: CREATE TABLE IF NOT EXISTS bổ sung
        # các bảng giữ kho, QR và tái gia công mà không xóa giao dịch hiện có.
        db.init_db()

    if _master_data_csv_mismatch():
        st.sidebar.warning(
            "CSDL SQLite hiện tại khác danh mục sản phẩm trong data/csv/san_pham.csv. "
            "Ứng dụng đang hiển thị dữ liệu từ data/mes.db, không đọc trực tiếp CSV ở mỗi lần mở. "
            "Sao lưu data/mes.db rồi đăng nhập vai trò Quản trị hệ thống và chọn "
            "'Khởi tạo lại CSDL từ CSV' để đồng bộ. Thao tác này xóa dữ liệu giao dịch hiện có."
        )

    if role == "Quản trị hệ thống":
        st.sidebar.divider()
        if st.sidebar.button("Khởi tạo lại CSDL từ CSV", use_container_width=True):
            n = db.reset_db()
            st.sidebar.success(f"Đã nạp {sum(n.values())} dòng vào {len(n)} bảng.")
            st.rerun()


def require_role(*allowed):
    """Chặn trang theo Bảng 6.13; Quản đốc được quyền xem toàn bộ."""
    sidebar()
    role = st.session_state.get("vai_tro", "Quản đốc")
    if role not in allowed and role != "Quản đốc":
        st.warning(
            f"Trang này dành cho: {', '.join(allowed)}. "
            "Hãy đổi vai trò ở thanh bên. Quản đốc có thể xem tất cả các trang."
        )
        if role == "Quản trị hệ thống":
            st.info("Quản trị hệ thống chỉ quản lý Dữ liệu nền. Để kiểm tra toàn bộ MES, chọn vai trò Quản đốc.")
        st.stop()
    return role


def show_error(fn, *args, **kwargs):
    """Hiển thị lỗi nghiệp vụ mà không làm mất thông báo do st.rerun()."""
    try:
        result = fn(*args, **kwargs)
        return True if result is None else result
    except ValueError as exc:
        st.error(str(exc))
    except Exception as exc:  # lỗi CSDL, khóa ngoại, dữ liệu đầu vào...
        st.error(f"Lỗi dữ liệu: {exc}")
    return None
