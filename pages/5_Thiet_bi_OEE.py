"""M6 Thiết bị: OEE theo trạm và ghi nhận dừng máy."""
from datetime import datetime, time

import plotly.express as px
import streamlit as st

from db.database import query_df
from services import equipment as E
from ui import require_role

st.set_page_config(page_title="Thiết bị OEE", layout="wide")
require_role("Tổ trưởng ca")
st.title("M6 Thiết bị và OEE")

# ---------- OEE theo trạm ----------
st.subheader("OEE theo trạm")
tu_mac_dinh, den_mac_dinh = E.production_window()

if tu_mac_dinh is None:
    st.info("Chưa có dữ liệu sản xuất để tính OEE. Hãy chạy simulator trước.")
else:
    c1, c2 = st.columns(2)
    tu = c1.text_input("Từ", tu_mac_dinh)
    den = c2.text_input("Đến", den_mac_dinh)
    try:
        df = E.oee_all(tu, den)
    except Exception as ex:
        st.error(f"Không tính được OEE: {ex}")
        df = None

    if df is not None and not df.empty:
        st.plotly_chart(px.bar(df, x="ma_tram", y="OEE", range_y=[0, 1]), width="stretch")
        st.dataframe(df, width="stretch", hide_index=True)

# ---------- Dừng máy ----------
st.subheader("Tổng hợp dừng máy")
ds = E.downtime_summary()
if ds.empty:
    st.caption("Chưa có lần dừng máy nào.")
else:
    st.dataframe(ds, width="stretch", hide_index=True)

st.subheader("Ghi nhận dừng máy")
tb = query_df("SELECT ma_tb, ma_tram FROM thiet_bi ORDER BY ma_tb")
nn = query_df("SELECT ma_nguyen_nhan, ten FROM nguyen_nhan_dung ORDER BY ma_nguyen_nhan")

if tb.empty or nn.empty:
    st.warning("Thiếu danh mục thiết bị hoặc nguyên nhân dừng.")
else:
    ma_tb = st.selectbox("Thiết bị", tb["ma_tb"])
    nguyen_nhan = st.selectbox("Nguyên nhân", nn["ma_nguyen_nhan"],
                               format_func=lambda m: f"{m} - {nn.set_index('ma_nguyen_nhan').loc[m, 'ten']}")
    d1, t1, d2, t2 = st.columns(4)
    ngay_bd = d1.date_input("Ngày bắt đầu")
    gio_bd = t1.time_input("Giờ bắt đầu", time(8, 0))
    ngay_kt = d2.date_input("Ngày kết thúc")
    gio_kt = t2.time_input("Giờ kết thúc", time(8, 30))
    ghi_chu = st.text_input("Ghi chú", "")

    if st.button("Ghi dừng máy"):
        bd = datetime.combine(ngay_bd, gio_bd).isoformat(sep=" ")
        kt = datetime.combine(ngay_kt, gio_kt).isoformat(sep=" ")
        try:
            E.record_downtime(ma_tb, bd, kt, nguyen_nhan, ghi_chu=ghi_chu or None)
            st.success("Đã ghi dừng máy.")
            st.rerun()
        except ValueError as ex:
            st.error(str(ex))