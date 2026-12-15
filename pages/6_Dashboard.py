import pandas as pd
import plotly.express as px
import streamlit as st

from services import equipment as E
from services import kpi as K
from services import quality as Q
from ui import require_role, show_error  # noqa: F401

st.set_page_config(page_title="Dashboard", layout="wide")
require_role("Quản đốc")
st.title("M7 Dashboard KPI")

# ---------- 4 thẻ chỉ số ----------
k = K.kpi_summary()
c = st.columns(4)
c[0].metric("Thành phẩm đạt", k["thanh_pham_dat"])
c[1].metric("Tỷ lệ lỗi", f"{k['ty_le_loi']:.1%}")
c[2].metric("Giao đúng hạn", "-" if k["ty_le_dung_han"] is None else f"{k['ty_le_dung_han']:.0%}")
c[3].metric("Lead time TB (giờ)",
            "-" if k["lead_time_tb_phut"] is None else f"{k['lead_time_tb_phut'] / 60:.1f}")

# ---------- Lệnh theo trạng thái ----------
st.subheader("Lệnh theo trạng thái")
if k["lenh_theo_trang_thai"]:
    st.bar_chart(pd.Series(k["lenh_theo_trang_thai"]))
else:
    st.info("Chưa có lệnh sản xuất nào.")

# ---------- OEE theo trạm ----------
tu, den = E.production_window()
if tu:
    st.subheader("OEE theo trạm")
    st.plotly_chart(px.bar(E.oee_all(tu, den), x="ma_tram", y="OEE", range_y=[0, 1]),
                    use_container_width=True)

# ---------- Tỷ lệ lỗi theo trạm ----------
rate = Q.defect_rate_by_station()
if not rate.empty:
    st.subheader("Tỷ lệ lỗi theo trạm")
    st.plotly_chart(px.bar(rate, x="ma_tram", y="ty_le_loi"), use_container_width=True)

# ---------- Kết quả từng lệnh ----------
st.subheader("Kết quả từng lệnh")
res = K.order_results()
if res.empty:
    st.info("Chưa có lệnh nào hoàn thành.")
else:
    st.dataframe(res, use_container_width=True, hide_index=True)

# ---------- Xuất báo cáo ERP ----------
st.subheader("Báo cáo ERP")
if st.button("Xuất báo cáo ERP"):
    path = "data/bao_cao_erp.csv"
    df = K.export_erp_report(path)
    st.success(f"Đã xuất {len(df)} dòng ra {path}")
    with open(path, "rb") as f:
        st.download_button("Tải bao_cao_erp.csv", f.read(), file_name="bao_cao_erp.csv",
                           mime="text/csv")