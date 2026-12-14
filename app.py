"""Trang chủ MES giả định cho xưởng sản xuất thùng carton sóng CD07."""
import streamlit as st
from services import kpi
from ui import sidebar

st.set_page_config(page_title="MES – Thùng carton sóng", layout="wide")
sidebar()
st.title("Phần mềm MES giả định – Xưởng sản xuất thùng carton sóng")
st.caption("Học phần ME6182 – Hệ thống vận hành sản xuất · Chủ đề CD07")

try:
    values = kpi.kpi_summary()
    a, b, c, d = st.columns(4)
    a.metric("Thành phẩm đạt", f"{values['thanh_pham_dat']:,} thùng")
    b.metric("Tỷ lệ lỗi", f"{values['ty_le_loi']:.1%}")
    c.metric("Số lệnh sản xuất", values["so_lenh"])
    d.metric("Giao đúng hạn", "-" if values["giao_dung_han"] is None else f"{values['giao_dung_han']:.1%}")
except Exception as exc:
    st.info(f"Các chỉ số KPI sẽ xuất hiện sau khi khởi tạo CSDL. Chi tiết: {exc}")

st.subheader("Dây chuyền công nghệ")
st.markdown("**T1 Tạo sóng → T2 In flexo → T3 Cắt bế → T4 Dán thùng → T5 Bó kiện**")
st.subheader("Các phân hệ MES")
st.markdown("""
| Trang chức năng | Module | Chức năng chính |
|---|---|---|
| Dữ liệu nền | M1 | Quản lý danh mục, BOM, quy trình, tồn vật lý và tồn khả dụng |
| Điều độ | M2 | Tạo lệnh, FIFO/EDD/SPT, Gantt, phân công, cảnh báo và giữ kho vật tư |
| Thực thi, WIP | M3–M4 | Xuất vật tư FIFO, ghi công đoạn, QR Code, WIP và truy xuất |
| Chất lượng | M5 | Phiếu QC, Pareto, phế phẩm, phân loại và tái gia công |
| Thiết bị, OEE | M6 | Dừng máy, bảo trì, Availability/Performance/Quality/OEE |
| Dashboard | M7 | KPI, tồn kho giữ chỗ, phế phẩm, tái gia công, OEE và báo cáo ERP |
""")
st.info("Để mở và kiểm tra tất cả phân hệ, chọn vai trò **Quản đốc** ở thanh bên. Mỗi vai trò còn lại chỉ xem các trang được phân quyền theo tài liệu thực hành.")
