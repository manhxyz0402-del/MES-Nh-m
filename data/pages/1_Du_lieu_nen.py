"""M1 - Quản lý dữ liệu nền và kho vật tư."""
import streamlit as st
import pandas as pd

from db import database as db
from services import master_data as M
from ui import require_role, show_error

st.set_page_config(page_title="Dữ liệu nền", layout="wide")
require_role("Quản trị hệ thống")
st.title("M1 – Dữ liệu nền")
st.caption("Quản lý 17 bảng dữ liệu gốc của xưởng carton sóng CD07.")

# Chỉ số nhanh của dữ liệu nền
c1, c2, c3, c4 = st.columns(4)
c1.metric("Số bảng dữ liệu nền", len(db.MASTER_TABLES))
c2.metric("Số trạm sản xuất", int(db.query_df("SELECT COUNT(*) n FROM tram").iloc[0]["n"]))
c3.metric("Số sản phẩm", int(db.query_df("SELECT COUNT(*) n FROM san_pham").iloc[0]["n"]))
c4.metric("Số vật tư", int(db.query_df("SELECT COUNT(*) n FROM vat_tu").iloc[0]["n"]))

st.subheader("1. Tra cứu và quản lý bảng dữ liệu")
# Dùng khóa ghép khi bảng có nhiều cột định danh; riêng bảng tiêu chuẩn kiểm tra
# chưa khai báo PRIMARY KEY trong schema nên dùng bộ cột tự nhiên.
KEY_COLUMNS = {
    "bom": ["ma_san_pham", "ma_vat_tu"],
    "quy_trinh": ["ma_san_pham", "thu_tu"],
    "ky_nang": ["ma_nv", "ma_tram"],
    "tieu_chuan_kiem_tra": ["ma_san_pham", "ma_tram", "dac_tinh"],
}
table = st.selectbox("Chọn bảng dữ liệu", db.MASTER_TABLES, format_func=lambda x: x.replace("_", " ").title())
df = db.list_rows(table)
st.caption(f"Bảng **{table}** · {len(df):,} bản ghi")
st.dataframe(df, width="stretch", hide_index=True)
if not df.empty:
    st.download_button("Tải bảng đang xem (CSV)", df.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"{table}.csv", mime="text/csv")

with st.expander("Thêm bản ghi"):
    with st.form(f"them_{table}", clear_on_submit=True):
        values = {c: st.text_input(c, key=f"add_{table}_{c}") for c in df.columns}
        submitted = st.form_submit_button("Lưu bản ghi", type="primary")
    if submitted:
        data = {k: (v.strip() if v.strip() != "" else None) for k, v in values.items()}
        result = show_error(db.insert_row, table, data)
        if result is not None:
            st.success("Đã thêm bản ghi.")
            st.rerun()

with st.expander("Chỉnh sửa bản ghi"):
    if df.empty:
        st.info("Bảng chưa có dữ liệu để chỉnh sửa.")
    else:
        key_cols = KEY_COLUMNS.get(table, [df.columns[0]])
        row_options = list(range(len(df)))
        edit_index = st.selectbox(
            "Chọn bản ghi cần sửa",
            row_options,
            format_func=lambda i: " · ".join(f"{c}={df.iloc[i][c]}" for c in key_cols),
            key=f"edit_select_{table}",
        )
        current = df.iloc[int(edit_index)]
        with st.form(f"sua_{table}"):
            changes = {
                c: st.text_input(c, value="" if pd.isna(current[c]) else str(current[c]), key=f"edit_{table}_{c}")
                for c in df.columns if c not in key_cols
            }
            submitted = st.form_submit_button("Lưu thay đổi")
        if submitted:
            data = {k: (v.strip() if v.strip() != "" else None) for k, v in changes.items()}
            key_values = tuple(current[c].item() if hasattr(current[c], "item") else current[c] for c in key_cols)
            result = show_error(db.update_row, table, key_cols, key_values, data)
            if result is not None:
                st.success("Đã cập nhật bản ghi.")
                st.rerun()

with st.expander("Xóa bản ghi"):
    if df.empty:
        st.info("Bảng chưa có dữ liệu để xóa.")
    else:
        key_cols = KEY_COLUMNS.get(table, [df.columns[0]])
        row_options = list(range(len(df)))
        delete_index = st.selectbox(
            "Chọn bản ghi cần xóa",
            row_options,
            format_func=lambda i: " · ".join(f"{c}={df.iloc[i][c]}" for c in key_cols),
            key=f"delete_{table}",
        )
        delete_row = df.iloc[int(delete_index)]
        confirm = st.checkbox("Tôi xác nhận xóa đúng bản ghi đã chọn", key=f"confirm_delete_{table}")
        if st.button("Xóa bản ghi", disabled=not confirm, key=f"delete_btn_{table}"):
            key_values = tuple(delete_row[c].item() if hasattr(delete_row[c], "item") else delete_row[c] for c in key_cols)
            if show_error(db.delete_row, table, key_cols, key_values) is not None:
                st.success("Đã xóa bản ghi.")
                st.rerun()

st.divider()
st.subheader("2. Kiểm tra tính toàn vẹn dữ liệu nền")
issues = M.validate_master_data()
if issues.empty:
    st.success("Không phát hiện vấn đề về quy trình, BOM, nhân lực hoặc tồn kho.")
else:
    st.warning(f"Phát hiện {len(issues)} cảnh báo cần theo dõi.")
    st.dataframe(issues, width="stretch", hide_index=True)

st.subheader("3. Tồn kho vật tư")
stock = M.get_stock()
if not stock.empty:
    st.dataframe(stock, width="stretch", hide_index=True)
    low = stock[stock.duoi_muc_toi_thieu]
    if not low.empty:
        st.warning("Có vật tư dưới mức tồn tối thiểu: " + ", ".join(low.ma_vat_tu.astype(str)))
    else:
        st.success("Tất cả vật tư đang ở mức tồn tối thiểu trở lên.")
