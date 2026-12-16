"""M6 - Quản lý thiết bị, sự cố dừng máy, bảo trì và OEE."""
import streamlit as st
import plotly.express as px
from datetime import datetime, date
from db.database import query_df
from services import equipment as E
from ui import require_role, show_error

st.set_page_config(page_title="Thiết bị và OEE", layout="wide")
require_role("Tổ trưởng ca")
st.title("M6 – Thiết bị, bảo trì và OEE")
st.caption("Ghi nhận dừng máy, lập kế hoạch bảo trì, theo dõi thời gian dừng và tính A–P–Q–OEE.")

equipment = query_df("SELECT ma_tb,ma_tram,ten_tb,trang_thai,chu_ky_bao_tri_gio FROM thiet_bi ORDER BY ma_tram")
st.subheader("1. Danh mục thiết bị")
st.dataframe(equipment, width="stretch", hide_index=True)

st.divider()
col_a, col_b = st.columns(2)
with col_a:
    st.subheader("2. Ghi nhận sự cố dừng máy")
    causes = query_df("SELECT ma_nguyen_nhan,ten FROM nguyen_nhan_dung ORDER BY ma_nguyen_nhan")
    with st.form("downtime_form"):
        tb = st.selectbox("Thiết bị", equipment.ma_tb.tolist(),
                          format_func=lambda x: f"{x} – {equipment.loc[equipment.ma_tb == x, 'ten_tb'].iloc[0]}")
        start = st.text_input("Thời điểm bắt đầu", value="2026-11-10 07:00:00")
        end = st.text_input("Thời điểm kết thúc", value="2026-11-10 07:30:00")
        cause = st.selectbox("Nguyên nhân dừng", causes.ma_nguyen_nhan.tolist(),
                             format_func=lambda x: f"{x} – {causes.loc[causes.ma_nguyen_nhan == x, 'ten'].iloc[0]}")
        related_orders = query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ngay_tao DESC")
        order = st.selectbox("Lệnh liên quan (không bắt buộc)", [None] + related_orders.ma_lsx.tolist(),
                             format_func=lambda x: "Không gắn với lệnh" if x is None else x)
        note = st.text_input("Ghi chú")
        save_stop = st.form_submit_button("Lưu sự cố dừng máy", type="primary")
    if save_stop:
        result = show_error(E.record_downtime, tb, start, end, cause, order, note)
        if result is not None:
            st.success("Đã ghi nhận sự cố dừng máy.")
            st.rerun()
with col_b:
    st.subheader("3. Lập kế hoạch bảo trì")
    with st.form("maintenance_form"):
        mtb = st.selectbox("Thiết bị cần bảo trì", equipment.ma_tb.tolist(), key="maintenance_equipment",
                           format_func=lambda x: f"{x} – {equipment.loc[equipment.ma_tb == x, 'ten_tb'].iloc[0]}")
        kind = st.selectbox("Loại bảo trì", ["Định kỳ", "Sửa chữa", "Kiểm tra", "Thay thế vật tư"])
        plan_date = st.date_input("Ngày kế hoạch", value=date.today())
        content = st.text_area("Nội dung công việc")
        add_maintenance = st.form_submit_button("Tạo phiếu bảo trì")
    if add_maintenance:
        result = show_error(E.schedule_maintenance, mtb, kind, str(plan_date), content)
        if result is not None:
            st.success(f"Đã tạo phiếu bảo trì {result}.")
            st.rerun()

st.subheader("4. Danh sách phiếu bảo trì")
maintenance = E.maintenance_list()
if maintenance.empty:
    st.info("Chưa có phiếu bảo trì. Có thể tạo phiếu tại biểu mẫu bên trên.")
else:
    st.dataframe(maintenance, width="stretch", hide_index=True)
    pending = maintenance[maintenance.ngay_thuc_hien.isna()]
    if not pending.empty:
        with st.form("complete_maintenance_form"):
            pending_id = st.selectbox("Phiếu chưa thực hiện", pending.ma_phieu.tolist())
            actual_date = st.date_input("Ngày thực hiện", value=date.today())
            mark_done = st.form_submit_button("Đánh dấu đã thực hiện")
        if mark_done:
            result = show_error(E.complete_maintenance, pending_id, str(actual_date))
            if result is not None:
                st.success(f"Đã cập nhật phiếu {pending_id}.")
                st.rerun()

st.divider()
st.subheader("5. Phân tích OEE theo trạm")
window = E.production_window()
if window[0] and window[1]:
    left, right = st.columns(2)
    from_ts = left.text_input("Từ thời điểm (YYYY-MM-DD HH:MM:SS)", value=window[0])
    to_ts = right.text_input("Đến thời điểm (YYYY-MM-DD HH:MM:SS)", value=window[1])
    try:
        oee = E.oee_all(from_ts, to_ts)
        cards = st.columns(4)
        for i, (label, key) in enumerate([("Khả dụng A", "A"), ("Hiệu suất P", "P"),
                                          ("Chất lượng Q", "Q"), ("OEE", "OEE")]):
            cards[i].metric(label, f"{oee[key].mean():.1%}" if not oee.empty else "-")
        fig = px.bar(oee, x="ma_tram", y=["A", "P", "Q", "OEE"], barmode="group",
                     title="A – Khả dụng · P – Hiệu suất · Q – Chất lượng · OEE",
                     range_y=[0, 1])
        st.plotly_chart(fig, width="stretch")
        st.dataframe(oee, width="stretch", hide_index=True)
    except Exception as exc:
        st.error(f"Không tính được OEE: {exc}")
else:
    st.info("Chưa có nhật ký sản xuất đã kết thúc; OEE sẽ hiển thị sau khi thực hiện công đoạn hoặc chạy mô phỏng.")

st.subheader("6. Tổng hợp thời gian dừng máy")
downtime = E.downtime_summary()
st.dataframe(downtime, width="stretch", hide_index=True)
if not downtime.empty and "phut_dung" in downtime.columns and downtime.phut_dung.sum() > 0:
    st.plotly_chart(px.bar(downtime, x="ma_tram", y="phut_dung", color="ma_nguyen_nhan",
                           title="Thời gian dừng theo trạm và nguyên nhân"), width="stretch")
