"""M5 - Kiểm tra chất lượng, Pareto lỗi và cảnh báo theo trạm."""
import streamlit as st
import plotly.graph_objects as go
from db.database import query_df
from services import quality as Q
from ui import require_role, show_error

st.set_page_config(page_title="Chất lượng", layout="wide")
require_role("Nhân viên QC")
st.title("M5 – Quản lý chất lượng")
st.caption("Ghi phiếu kiểm tra theo lệnh/trạm, phân tích mã lỗi và cảnh báo khi tỷ lệ lỗi vượt 5%.")

st.subheader("1. Ghi phiếu kiểm tra chất lượng")
orders = query_df("SELECT ma_lsx,ma_san_pham FROM lenh_san_xuat ORDER BY ngay_tao DESC")
stations = query_df("SELECT ma_tram,ten_tram FROM tram ORDER BY thu_tu_tren_day_chuyen")
if not orders.empty and not stations.empty:
    with st.form("inspection_form"):
        order = st.selectbox("Lệnh sản xuất", orders.ma_lsx.tolist())
        station = st.selectbox("Trạm kiểm tra", stations.ma_tram.tolist(),
                               format_func=lambda x: f"{x} – {stations.loc[stations.ma_tram == x, 'ten_tram'].iloc[0]}")
        qty = st.number_input("Số mẫu", min_value=1, value=10, step=1)
        good = st.number_input("Số mẫu đạt", min_value=0, value=10, step=1)
        defects = query_df("SELECT ma_loi,ten_loi FROM ma_loi WHERE ma_tram_phat_sinh=? ORDER BY ma_loi", (station,))
        defect = st.selectbox("Mã lỗi (bắt buộc nếu có lỗi)", [None] + defects.ma_loi.tolist(),
                              format_func=lambda x: "Không có lỗi" if x is None else f"{x} – {defects.loc[defects.ma_loi == x, 'ten_loi'].iloc[0]}")
        bad = st.number_input("Số lượng lỗi", min_value=0, value=0, step=1)
        qc_staff = query_df("SELECT ma_nv,ho_ten FROM nhan_vien WHERE lower(vai_tro) LIKE '%qc%' OR lower(vai_tro) LIKE '%kiểm%' ORDER BY ma_nv")
        qc_id = st.selectbox("Nhân viên QC", [None] + qc_staff.ma_nv.tolist(),
                             format_func=lambda x: "Chưa chọn" if x is None else f"{x} – {qc_staff.loc[qc_staff.ma_nv == x, 'ho_ten'].iloc[0]}")
        submitted = st.form_submit_button("Lưu phiếu kiểm tra", type="primary")
    if submitted:
        result = show_error(Q.record_inspection, order, station, int(qty), int(good), defect, int(bad), qc_id)
        if result is not None:
            st.success("Đã lưu phiếu kiểm tra chất lượng.")
            st.rerun()
else:
    st.info("Cần có lệnh sản xuất và danh sách trạm trước khi ghi phiếu kiểm tra.")

st.divider()
st.subheader("2. Pareto mã lỗi")
pareto = Q.pareto_defects()
if pareto.empty:
    st.info("Chưa có dữ liệu lỗi được ghi nhận; biểu đồ Pareto sẽ xuất hiện sau khi có phiếu lỗi.")
else:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=pareto.ma_loi, y=pareto.so_luong, name="Số lượng lỗi",
                         text=pareto.so_luong, textposition="outside"))
    fig.add_trace(go.Scatter(x=pareto.ma_loi, y=pareto.ty_le_tich_luy * 100,
                             name="Tỷ lệ tích lũy", mode="lines+markers", yaxis="y2"))
    fig.add_hline(y=80, line_dash="dash", line_color="red", yref="y2",
                  annotation_text="Ngưỡng 80%", annotation_position="top left")
    fig.update_layout(title="Biểu đồ Pareto theo mã lỗi", xaxis_title="Mã lỗi",
                      yaxis=dict(title="Số lượng lỗi", rangemode="tozero"),
                      yaxis2=dict(title="Tỷ lệ tích lũy (%)", overlaying="y", side="right", range=[0, 110]),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    st.plotly_chart(fig, width="stretch")
    st.dataframe(pareto, width="stretch", hide_index=True)

st.divider()
st.subheader("3. Tỷ lệ lỗi theo trạm")
rates = Q.defect_rate_by_station()
st.dataframe(rates, width="stretch", hide_index=True)
if not rates.empty:
    st.bar_chart(rates.set_index("ma_tram")["ty_le_loi"])
alerts = Q.quality_alerts(0.05)
if not alerts.empty:
    st.error("Cảnh báo: có trạm có tỷ lệ lỗi vượt ngưỡng 5%.")
    st.dataframe(alerts, width="stretch", hide_index=True)
else:
    st.success("Không có trạm vượt ngưỡng lỗi 5%.")

st.subheader("4. Lịch sử phiếu kiểm tra")
inspection_history = query_df("""SELECT q.id,q.ma_lsx,q.ma_tram,t.ten_tram,q.thoi_diem,q.so_mau,q.so_dat,
                               q.ma_loi,m.ten_loi,q.so_luong_loi,q.ket_luan,q.ma_nv_qc
                               FROM kiem_tra_chat_luong q JOIN tram t ON t.ma_tram=q.ma_tram
                               LEFT JOIN ma_loi m ON m.ma_loi=q.ma_loi
                               ORDER BY q.thoi_diem DESC,q.id DESC""")
if inspection_history.empty:
    st.info("Chưa có phiếu kiểm tra nào.")
else:
    st.dataframe(inspection_history, width="stretch", hide_index=True)

st.divider()
st.subheader("5. Quản lý phế phẩm và tái gia công")
st.caption("Phế phẩm phát sinh từ số lượng lỗi khi kết thúc công đoạn sẽ được ghi tự động. Chỉ dùng biểu mẫu ghi bổ sung cho lỗi mới phát hiện chưa được tính trong nhật ký công đoạn, tránh ghi trùng số lượng.")
scraps = Q.scrap_list()
if scraps.empty:
    st.info("Chưa có phế phẩm được ghi nhận. Khi công nhân kết thúc công đoạn với số lượng lỗi lớn hơn 0, hệ thống sẽ tự tạo bản ghi phế phẩm.")
else:
    gross_scrap = int(scraps.so_luong.sum())
    recovered = int(scraps.so_luong_thu_hoi.sum())
    remaining_scrap = int(scraps.so_luong_phe_pham_con_lai.sum())
    s1, s2, s3 = st.columns(3)
    s1.metric("Phế phẩm phát sinh", f"{gross_scrap:,}")
    s2.metric("Đã thu hồi qua tái gia công", f"{recovered:,}")
    s3.metric("Phế phẩm còn lại", f"{remaining_scrap:,}")
    st.dataframe(scraps, width="stretch", hide_index=True)

with st.expander("Ghi nhận phế phẩm bổ sung (phát hiện riêng tại QC)"):
    scrap_orders = query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ngay_tao DESC")
    if scrap_orders.empty:
        st.info("Chưa có lệnh sản xuất.")
    else:
        with st.form("manual_scrap_form"):
            scrap_order = st.selectbox("Lệnh sản xuất", scrap_orders.ma_lsx.tolist(), key="manual_scrap_order")
            order_product = query_df("SELECT ma_san_pham FROM lenh_san_xuat WHERE ma_lsx=?", (scrap_order,)).iloc[0].ma_san_pham
            route_stations = query_df("SELECT ma_tram,ten_cong_doan FROM quy_trinh WHERE ma_san_pham=? ORDER BY thu_tu", (order_product,))
            scrap_station = st.selectbox("Trạm phát hiện", route_stations.ma_tram.tolist(), key="manual_scrap_station")
            scrap_qty = st.number_input("Số lượng phế phẩm", min_value=1, value=1, step=1, key="manual_scrap_qty")
            codes = query_df("SELECT ma_loi,ten_loi FROM ma_loi WHERE ma_tram_phat_sinh=? ORDER BY ma_loi", (scrap_station,))
            scrap_code = st.selectbox("Mã lỗi (có thể để trống nếu chưa phân loại)", [None] + codes.ma_loi.tolist(),
                                      format_func=lambda x: "Chưa xác định" if x is None else f"{x} – {codes.loc[codes.ma_loi == x, 'ten_loi'].iloc[0]}")
            scrap_note = st.text_input("Ghi chú / vị trí lỗi", key="manual_scrap_note")
            scrap_submitted = st.form_submit_button("Ghi nhận phế phẩm")
        if scrap_submitted:
            result = show_error(Q.record_scrap, scrap_order, scrap_station, int(scrap_qty), scrap_code, scrap_note or None)
            if result is not None:
                st.success(f"Đã ghi nhận phế phẩm #{result}.")
                st.rerun()

st.markdown("**Phân loại phế phẩm chưa xử lý**")
pending_scraps = Q.scrap_list()
if not pending_scraps.empty:
    pending_scraps = pending_scraps[pending_scraps.huong_xu_ly == "Chờ phân loại"]
if pending_scraps.empty:
    st.info("Không còn bản ghi chờ phân loại.")
else:
    with st.form("classify_scrap_form"):
        scrap_id = st.selectbox("Chọn bản ghi phế phẩm", pending_scraps.id.tolist(),
                                format_func=lambda x: (lambda r: f"#{x} · {r.ma_lsx} · {r.ma_tram} · {r.so_luong} chiếc")(pending_scraps.loc[pending_scraps.id == x].iloc[0]))
        selected_scrap = pending_scraps.loc[pending_scraps.id == scrap_id].iloc[0]
        defect_options = query_df("SELECT ma_loi,ten_loi FROM ma_loi WHERE ma_tram_phat_sinh=? ORDER BY ma_loi", (selected_scrap.ma_tram,))
        classify_code = st.selectbox("Mã lỗi", [None] + defect_options.ma_loi.tolist(),
                                     format_func=lambda x: "Không xác định" if x is None else f"{x} – {defect_options.loc[defect_options.ma_loi == x, 'ten_loi'].iloc[0]}")
        disposition = st.radio("Hướng xử lý", ["Loại bỏ", "Tái gia công"], horizontal=True)
        classify_note = st.text_input("Ghi chú xử lý")
        classify_submitted = st.form_submit_button("Lưu phân loại", type="primary")
    if classify_submitted:
        result = show_error(Q.classify_scrap, int(scrap_id), classify_code, disposition, classify_note or None)
        if result is not None:
            if disposition == "Tái gia công":
                st.success(f"Đã tạo phiếu tái gia công #{result} cho phế phẩm #{scrap_id}.")
            else:
                st.success(f"Đã chuyển phế phẩm #{scrap_id} sang trạng thái loại bỏ.")
            st.rerun()

st.markdown("**Theo dõi phiếu tái gia công**")
rework = Q.rework_list()
if rework.empty:
    st.info("Chưa có phiếu tái gia công.")
else:
    st.dataframe(rework, width="stretch", hide_index=True)
    pending_rework = rework[rework.trang_thai == "Chờ thực hiện"]
    if not pending_rework.empty:
        rework_id = st.selectbox("Phiếu chờ thực hiện", pending_rework.id.tolist(),
                                 format_func=lambda x: (lambda r: f"#{x} · {r.ma_lsx} · {r.ma_tram} · {r.so_luong_ke_hoach} chiếc")(pending_rework.loc[pending_rework.id == x].iloc[0]),
                                 key="pending_rework_select")
        selected_rework = pending_rework.loc[pending_rework.id == rework_id].iloc[0]
        operators = query_df("""SELECT n.ma_nv,n.ho_ten FROM nhan_vien n JOIN ky_nang k ON k.ma_nv=n.ma_nv
                             WHERE n.vai_tro='công nhân' AND k.ma_tram=? ORDER BY k.muc_thanh_thao DESC,n.ma_nv""",
                             (selected_rework.ma_tram,))
        if operators.empty:
            st.warning(f"Không có công nhân được khai báo kỹ năng tại {selected_rework.ma_tram}; chưa thể bắt đầu tái gia công.")
        else:
            with st.form("start_rework_form"):
                operator_id = st.selectbox("Công nhân tái gia công", operators.ma_nv.tolist(),
                                           format_func=lambda x: f"{x} – {operators.loc[operators.ma_nv == x, 'ho_ten'].iloc[0]}")
                start_rework_submit = st.form_submit_button("Bắt đầu tái gia công")
            if start_rework_submit:
                if show_error(Q.start_rework, int(rework_id), operator_id) is not None:
                    st.success(f"Đã bắt đầu tái gia công phiếu #{rework_id}.")
                    st.rerun()

    active_rework = rework[rework.trang_thai == "Đang thực hiện"]
    if not active_rework.empty:
        with st.form("finish_rework_form"):
            finish_id = st.selectbox("Phiếu đang thực hiện", active_rework.id.tolist(),
                                     format_func=lambda x: (lambda r: f"#{x} · {r.ma_lsx} · {r.ma_tram} · kế hoạch {r.so_luong_ke_hoach}")(active_rework.loc[active_rework.id == x].iloc[0]))
            target_qty = int(active_rework.loc[active_rework.id == finish_id, "so_luong_ke_hoach"].iloc[0])
            rework_good = st.number_input("Số lượng thu hồi đạt", min_value=0, max_value=target_qty, value=target_qty, step=1)
            rework_bad = st.number_input("Số lượng không đạt sau tái gia công", min_value=0, max_value=target_qty, value=0, step=1)
            finish_rework_submit = st.form_submit_button("Kết thúc tái gia công")
        if finish_rework_submit:
            if show_error(Q.finish_rework, int(finish_id), int(rework_good), int(rework_bad)) is not None:
                st.success("Đã lưu kết quả tái gia công và cập nhật số lượng thu hồi.")
                st.rerun()

scrap_summary = Q.scrap_summary()
if not scrap_summary.empty:
    st.subheader("Tổng hợp phế phẩm theo trạm")
    st.dataframe(scrap_summary, width="stretch", hide_index=True)
    st.bar_chart(scrap_summary.set_index("ma_tram")[["so_luong_phat_sinh", "so_luong_thu_hoi", "so_luong_phe_pham_con_lai"]])
