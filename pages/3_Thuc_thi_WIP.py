"""M3-M4 - Thực thi công đoạn, theo dõi WIP và truy xuất nguồn gốc."""
import streamlit as st
from datetime import datetime
from db.database import query_df
from services import execution as X
from services import qr_tracking as QR
from services import quality as Q
from simulator import station_sim as S
from ui import require_role, show_error

st.set_page_config(page_title="Thực thi và WIP", layout="wide")
require_role("Tổ trưởng ca", "Công nhân vận hành")
st.title("M3–M4 – Thực thi sản xuất, WIP và truy xuất")
st.caption("Theo dõi lệnh từ T1 đến T5; mỗi thao tác tạo nhật ký để truy xuất được người thực hiện, thời gian, sản lượng và vật tư.")

with st.expander("QR Code theo dõi và truy xuất lệnh sản xuất", expanded=True):
    all_qr_orders = query_df("SELECT ma_lsx,trang_thai FROM lenh_san_xuat ORDER BY ngay_tao DESC,ma_lsx DESC")
    if all_qr_orders.empty:
        st.info("Chưa có lệnh sản xuất để tạo QR Code.")
    else:
        qr_order = st.selectbox("Chọn lệnh để tạo QR", all_qr_orders.ma_lsx.tolist(), key="qr_order_select")
        qr_payload = QR.get_order_qr_payload(qr_order)
        qr_image = QR.generate_order_qr_png(qr_order)
        qr_col1, qr_col2 = st.columns([1, 2])
        with qr_col1:
            st.image(qr_image, caption=f"QR lệnh {qr_order}", width=220)
            st.download_button("Tải QR Code PNG", data=qr_image,
                               file_name=f"QR_{qr_order}.png", mime="image/png")
        with qr_col2:
            st.code(qr_payload, language="text")
            st.caption("Dùng máy quét QR USB/Bluetooth ở chế độ bàn phím để nhập chuỗi vào ô tra cứu bên dưới; cũng có thể quét bằng điện thoại rồi dán nội dung.")
        with st.form("qr_lookup_form"):
            scanned_value = st.text_input("Quét QR hoặc nhập mã lệnh", placeholder="MES1412|ORDER|LSX-...")
            qr_submit = st.form_submit_button("Tra cứu lệnh từ QR", type="primary")
        if qr_submit:
            st.session_state.pop("qr_lookup_order", None)
            try:
                resolved_order = QR.parse_order_qr_payload(scanned_value)
                details = query_df("""SELECT l.ma_lsx,l.ma_dh,l.ma_san_pham,s.ten_san_pham,
                                   l.so_luong_ke_hoach,l.so_luong_dat,l.so_luong_loi,l.trang_thai,
                                   l.bat_dau_kh,l.ket_thuc_kh FROM lenh_san_xuat l
                                   JOIN san_pham s ON s.ma_san_pham=l.ma_san_pham WHERE l.ma_lsx=?""",
                                   (resolved_order,))
                st.success(f"Đã nhận diện lệnh {resolved_order}.")
                st.dataframe(details, width="stretch", hide_index=True)
                st.session_state["qr_lookup_order"] = resolved_order
            except ValueError as exc:
                st.error(str(exc))
        if st.session_state.get("qr_lookup_order"):
            found = st.session_state["qr_lookup_order"]
            trace = X.trace_order(found)
            st.caption(f"Lịch sử truy xuất nhanh: {found}")
            st.dataframe(trace["cong_doan"], width="stretch", hide_index=True)
            qr_scrap = Q.scrap_list(found)
            qr_rework = Q.rework_list(found)
            if not qr_scrap.empty:
                st.markdown("**Phế phẩm của lệnh**")
                st.dataframe(qr_scrap, width="stretch", hide_index=True)
            if not qr_rework.empty:
                st.markdown("**Phiếu tái gia công của lệnh**")
                st.dataframe(qr_rework, width="stretch", hide_index=True)

st.divider()
with st.expander("Mô phỏng toàn bộ lệnh đã phát", expanded=False):
    sim_start = st.text_input("Thời điểm bắt đầu mô phỏng (YYYY-MM-DD HH:MM:SS)", value="2026-11-10 06:00:00")
    seed = st.number_input("Hạt giống ngẫu nhiên", min_value=0, value=1, step=1)
    if st.button("Chạy mô phỏng các lệnh đã phát", type="primary"):
        result = show_error(S.simulate_released, sim_start, int(seed))
        if result is not None:
            st.success(f"Đã mô phỏng {len(result)} lệnh sản xuất.")
            for order, events in result.items():
                with st.expander(order):
                    st.write(events)
            st.rerun()

st.subheader("1. Theo dõi bán thành phẩm WIP")
wip = X.wip_status()
if wip.empty:
    st.info("Chưa có lệnh Đã phát lệnh, Đang sản xuất hoặc Tạm dừng.")
else:
    a, b, c = st.columns(3)
    a.metric("Lệnh đang theo dõi", len(wip))
    b.metric("Lệnh đang sản xuất", int((wip.trang_thai == "Đang sản xuất").sum()))
    c.metric("Lệnh tạm dừng", int((wip.trang_thai == "Tạm dừng").sum()))
    st.dataframe(wip, width="stretch", hide_index=True)

st.divider()
st.subheader("2. Ghi nhận thực hiện công đoạn")
orders = query_df("""SELECT ma_lsx,trang_thai,ma_san_pham,so_luong_ke_hoach
                    FROM lenh_san_xuat WHERE trang_thai IN ('Đã phát lệnh','Đang sản xuất')
                    ORDER BY uu_tien,ma_lsx""")
if orders.empty:
    st.info("Không có lệnh được phát để thực hiện. Hãy lập lịch, phân công và phát lệnh ở trang Điều độ.")
else:
    m = st.selectbox("Lệnh sản xuất", orders.ma_lsx.tolist(), key="execute_order")
    state = orders.loc[orders.ma_lsx == m, "trang_thai"].iloc[0]
    st.caption(f"Trạng thái hiện tại: **{state}**")
    next_s = X.next_station(m)
    if next_s:
        qty_in = X.input_quantity(m, next_s)
        st.info(f"Trạm kế tiếp: **{next_s}** · Số lượng đầu vào: **{qty_in:,}**")
        start_ts = st.text_input("Thời điểm bắt đầu (YYYY-MM-DD HH:MM:SS)",
                                 value=datetime.now().replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S"))
        if st.button("Bắt đầu công đoạn", type="primary"):
            result = show_error(X.start_operation, m, next_s, start_ts)
            if result is not None:
                st.success(f"Đã tạo nhật ký công đoạn #{result} tại {next_s}.")
                st.rerun()
    else:
        st.success("Lệnh đã hoàn thành toàn bộ 5 công đoạn.")

    active = query_df("""SELECT id,ma_tram,thoi_diem_bat_dau FROM nhat_ky_cong_doan
                       WHERE ma_lsx=? AND thoi_diem_ket_thuc IS NULL ORDER BY id""", (m,))
    if not active.empty:
        st.markdown("**Công đoạn đang thực hiện**")
        st.dataframe(active, width="stretch", hide_index=True)
        log_id = int(st.selectbox("Chọn nhật ký cần kết thúc", active.id.tolist()))
        station = active.loc[active.id == log_id, "ma_tram"].iloc[0]
        qty = X.input_quantity(m, station)
        with st.form("finish_operation"):
            good = st.number_input("Số lượng đạt", min_value=0, max_value=int(qty), value=int(qty), step=1)
            bad = st.number_input("Số lượng lỗi", min_value=0, max_value=int(qty), value=0, step=1)
            end_ts = st.text_input("Thời điểm kết thúc (YYYY-MM-DD HH:MM:SS)",
                                   value=datetime.now().replace(microsecond=0).strftime("%Y-%m-%d %H:%M:%S"))
            submitted = st.form_submit_button("Kết thúc công đoạn")
        if submitted:
            if show_error(X.finish_operation, log_id, int(good), int(bad), end_ts) is not None:
                st.success("Đã ghi nhận sản lượng công đoạn.")
                st.rerun()

st.divider()
st.subheader("3. Truy xuất nguồn gốc")
tab1, tab2 = st.tabs(["Truy xuất theo lệnh", "Truy xuất theo lô vật tư"])
with tab1:
    all_orders = query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ngay_tao DESC,ma_lsx DESC")
    if not all_orders.empty:
        mo = st.selectbox("Mã lệnh cần truy xuất", all_orders.ma_lsx.tolist(), key="trace_order")
        genealogy = X.trace_order(mo)
        labels = {
            "cong_doan": "Công đoạn",
            "vat_tu": "Vật tư đã xuất",
            "kiem_tra": "Kiểm tra chất lượng",
            "dung_may": "Sự cố dừng máy",
            "trang_thai": "Lịch sử trạng thái",
        }
        trace_tabs = st.tabs(list(labels.values()))
        for panel, key in zip(trace_tabs, labels):
            with panel:
                data = genealogy[key]
                if data.empty:
                    st.info("Chưa có dữ liệu cho nhóm truy xuất này.")
                else:
                    st.dataframe(data, width="stretch", hide_index=True)
    else:
        st.info("Chưa có lệnh sản xuất để truy xuất.")
with tab2:
    lots = query_df("SELECT ma_lo FROM lo_vat_tu ORDER BY ngay_nhap,ma_lo")
    if not lots.empty:
        lot = st.selectbox("Mã lô vật tư", lots.ma_lo.tolist())
        traced = X.trace_lot(lot)
        if traced.empty:
            st.info("Lô này chưa có giao dịch xuất cho lệnh sản xuất.")
        else:
            st.dataframe(traced, width="stretch", hide_index=True)
    else:
        st.info("Chưa có lô vật tư trong kho.")
