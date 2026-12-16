"""M7 - Dashboard KPI, phân tích xưởng và báo cáo ERP."""
import os
import streamlit as st
import plotly.express as px
from services import kpi as K
from services import equipment as E
from services import quality as Q
from services import planning as P
from services import master_data as M
from db.database import query_df
from ui import require_role, show_error

st.set_page_config(page_title="Dashboard", layout="wide")
require_role("Quản đốc")
st.title("M7 – Dashboard điều hành xưởng thùng carton sóng")
st.caption("Tổng hợp tình trạng lệnh, sản lượng đầu ra, chất lượng, OEE và dữ liệu báo cáo ERP.")

k = K.kpi_summary()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Thành phẩm đạt", f"{k['thanh_pham_dat']:,} thùng")
c2.metric("Tỷ lệ lỗi", f"{k['ty_le_loi']:.1%}")
c3.metric("Giao đúng hạn", "-" if k["giao_dung_han"] is None else f"{k['giao_dung_han']:.1%}")
c4.metric("Lead time trung bình", "-" if k["lead_time_trung_binh"] is None else f"{k['lead_time_trung_binh'] / 60:.1f} giờ")

st.divider()
left, right = st.columns(2)
with left:
    st.subheader("1. Lệnh sản xuất theo trạng thái")
    states = query_df("SELECT trang_thai,COUNT(*) so_lenh FROM lenh_san_xuat GROUP BY trang_thai ORDER BY trang_thai")
    if states.empty:
        st.info("Chưa có lệnh sản xuất.")
    else:
        st.plotly_chart(px.bar(states, x="trang_thai", y="so_lenh", text="so_lenh",
                               title="Số lệnh theo trạng thái"), width="stretch")
        st.dataframe(states, width="stretch", hide_index=True)
with right:
    st.subheader("2. Tỷ lệ lỗi theo trạm")
    rates = Q.defect_rate_by_station()
    if rates.empty or rates.tong_so.sum() == 0:
        st.info("Chưa có dữ liệu sản lượng để tính tỷ lệ lỗi theo trạm.")
    else:
        st.plotly_chart(px.bar(rates, x="ma_tram", y="ty_le_loi", text=rates.ty_le_loi.map(lambda x: f"{x:.1%}"),
                               range_y=[0, max(0.05, float(rates.ty_le_loi.max()) * 1.2)],
                               title="Tỷ lệ lỗi tại từng trạm"), width="stretch")
        st.dataframe(rates, width="stretch", hide_index=True)

st.divider()
st.subheader("3. OEE theo trạm")
window = E.production_window()
if window[0] and window[1]:
    oee = E.oee_all(*window)
    st.plotly_chart(px.bar(oee, x="ma_tram", y="OEE", text=oee.OEE.map(lambda x: f"{x:.1%}"),
                           range_y=[0, 1], title="Hiệu quả thiết bị tổng thể (OEE)"), width="stretch")
    st.dataframe(oee, width="stretch", hide_index=True)
else:
    st.info("Chưa có dữ liệu sản xuất đã kết thúc để tính OEE.")

st.subheader("4. Kết quả thực hiện đơn hàng")
results = K.order_results()
if results.empty:
    st.info("Chưa có lệnh hoàn thành. Kết quả đơn hàng sẽ xuất hiện sau khi hoàn tất trạm T5.")
else:
    st.dataframe(results, width="stretch", hide_index=True)

st.divider()
st.subheader("5. Báo cáo gửi ERP")
st.write("Báo cáo gồm một dòng cho mỗi lệnh đã hoàn thành, sản lượng đạt/lỗi, hạn giao, lead time và lượng tiêu hao từng mã vật tư.")
if st.button("Tạo báo cáo ERP (CSV)", type="primary"):
    report_path = os.path.join("reports", "erp_report.csv")
    result = show_error(K.export_erp_report, report_path)
    if result:
        st.session_state["erp_report_path"] = result
        st.success("Đã tạo báo cáo ERP.")
if st.session_state.get("erp_report_path") and os.path.exists(st.session_state["erp_report_path"]):
    with open(st.session_state["erp_report_path"], "rb") as stream:
        st.download_button("Tải báo cáo ERP", stream, file_name="erp_report.csv", mime="text/csv")


st.divider()
st.subheader("6. Vật tư giữ kho, phế phẩm và tái gia công")
stock = M.get_stock()
reserved = P.reserved_materials()
active_reserved = reserved[reserved.trang_thai == "Đang giữ"] if not reserved.empty else reserved
scraps = Q.scrap_list()
reworks = Q.rework_list()
recovered_qty = int(scraps.so_luong_thu_hoi.sum()) if not scraps.empty else 0
net_scrap_qty = int(scraps.so_luong_phe_pham_con_lai.sum()) if not scraps.empty else 0
m1, m2, m3, m4 = st.columns(4)
m1.metric("Dòng giữ kho còn hiệu lực", len(active_reserved))
m2.metric("Vật tư khả dụng dưới tối thiểu", int(stock.duoi_muc_toi_thieu.sum()) if not stock.empty else 0)
m3.metric("Phế phẩm còn lại", f"{net_scrap_qty:,} chiếc")
m4.metric("Đã thu hồi qua tái gia công", f"{recovered_qty:,} chiếc")
left2, right2 = st.columns(2)
with left2:
    st.markdown("**Tồn kho và lượng đã giữ**")
    if stock.empty:
        st.info("Chưa có dữ liệu tồn kho.")
    else:
        st.dataframe(stock, width="stretch", hide_index=True)
        low_available = stock[stock.duoi_muc_toi_thieu]
        if not low_available.empty:
            st.warning("Cảnh báo tồn khả dụng dưới mức tối thiểu: " + ", ".join(low_available.ma_vat_tu.astype(str)))
with right2:
    st.markdown("**Lệnh và lô vật tư đang được giữ**")
    if active_reserved.empty:
        st.info("Hiện không có vật tư đang giữ cho lệnh.")
    else:
        st.dataframe(active_reserved, width="stretch", hide_index=True)
if not scraps.empty:
    st.markdown("**Phế phẩm và trạng thái xử lý**")
    st.dataframe(scraps, width="stretch", hide_index=True)
if not reworks.empty:
    st.markdown("**Tiến độ tái gia công**")
    st.dataframe(reworks, width="stretch", hide_index=True)
