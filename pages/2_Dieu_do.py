"""M2 - Kế hoạch, điều độ flow-shop và phát lệnh sản xuất."""
import streamlit as st
import plotly.express as px
from datetime import date
from db.database import query_df
from services import planning as P
from ui import require_role, show_error

st.set_page_config(page_title="Điều độ", layout="wide")
require_role("Kế hoạch viên", "Tổ trưởng ca")
st.title("M2 – Kế hoạch và điều độ sản xuất")
st.caption("Luồng CD07: T1 Tạo sóng → T2 In flexo → T3 Cắt bế → T4 Dán thùng → T5 Bó kiện.")

orders = query_df("SELECT trang_thai,COUNT(*) so_luong FROM lenh_san_xuat GROUP BY trang_thai ORDER BY trang_thai")
if orders.empty:
    st.info("Chưa có lệnh sản xuất. Bắt đầu bằng cách tạo lệnh từ các đơn hàng mới bên dưới.")
else:
    st.subheader("Tình trạng lệnh hiện tại")
    st.dataframe(orders, width="stretch", hide_index=True)

st.subheader("1. Đơn hàng chờ lập lệnh")
new_orders = query_df("""SELECT d.ma_dh,k.ten_kh,d.ma_san_pham,s.ten_san_pham,d.so_luong,d.ngay_dat,d.ngay_giao
                       FROM don_hang d JOIN khach_hang k ON k.ma_kh=d.ma_kh
                       JOIN san_pham s ON s.ma_san_pham=d.ma_san_pham
                       WHERE d.trang_thai='mới' ORDER BY d.ngay_giao,d.ma_dh""")
st.dataframe(new_orders, width="stretch", hide_index=True)
if not new_orders.empty and st.button("Tạo lệnh cho tất cả đơn hàng mới", type="primary"):
    created, failed = [], []
    for order_id in new_orders.ma_dh:
        result = show_error(P.create_work_order, order_id)
        if result:
            created.append(result)
        else:
            failed.append(order_id)
    if created:
        st.success(f"Đã tạo {len(created)} lệnh: {', '.join(created)}")
    if failed:
        st.warning("Chưa tạo được các đơn: " + ", ".join(failed))
    st.rerun()

st.divider()
st.subheader("2. So sánh quy tắc điều độ FIFO – EDD – SPT")
start = st.date_input("Ngày bắt đầu sản xuất", value=date(2026, 11, 10), key="planning_start")
try:
    compare = P.compare_rules(str(start))
    st.dataframe(compare, width="stretch", hide_index=True)
    rule = st.radio("Chọn quy tắc lập lịch", list(P.RULES),
                    format_func=lambda r: f"{r}: {P.RULES[r]}", horizontal=True)
    plan, summary = P.schedule_orders(rule, str(start))
    if plan.empty:
        st.info("Không có lệnh ở trạng thái Mới tạo hoặc Đã lập lịch để xếp lịch.")
    else:
        st.subheader(f"Biểu đồ Gantt – quy tắc {rule}")
        fig = px.timeline(plan, x_start="bat_dau", x_end="ket_thuc", y="ma_tram", color="ma_lsx",
                          hover_data=["ma_san_pham", "ten_cong_doan", "bat_dau", "ket_thuc"],
                          category_orders={"ma_tram": ["T1", "T2", "T3", "T4", "T5"]})
        fig.update_yaxes(autorange="reversed", title="Trạm sản xuất")
        fig.update_layout(xaxis_title="Thời gian", legend_title="Lệnh sản xuất")
        st.plotly_chart(fig, width="stretch")
        st.subheader("Bảng dự kiến hoàn thành và trễ hạn")
        st.dataframe(summary, width="stretch", hide_index=True)
        if st.button("Lưu lịch sản xuất", type="primary"):
            if show_error(P.save_schedule, plan) is not None:
                st.success("Đã lưu lịch và chuyển các lệnh sang trạng thái Đã lập lịch.")
                st.rerun()
except Exception as exc:
    st.error(f"Không thể lập lịch: {exc}")

st.divider()
st.subheader("3. Phân công nhân lực và phát lệnh")
sched = query_df("""SELECT ma_lsx,ma_dh,ma_san_pham,so_luong_ke_hoach,uu_tien,bat_dau_kh,ket_thuc_kh
                   FROM lenh_san_xuat WHERE trang_thai=? ORDER BY uu_tien,ma_lsx""", (P.DA_LAP_LICH,))
st.dataframe(sched, width="stretch", hide_index=True)
if not sched.empty:
    m = st.selectbox("Chọn lệnh cần phân công", sched.ma_lsx.tolist())
    st.markdown("**Nhu cầu vật tư theo BOM và cảnh báo tồn khả dụng**")
    req = P.material_requirements(m)
    st.dataframe(req[["ma_vat_tu", "ten_vat_tu", "don_vi", "can", "ton_hien_tai",
                      "ton_da_giu_cho_lenh", "ton_da_giu_khac", "ton_kha_dung", "thieu"]],
                 width="stretch", hide_index=True)
    shortage = req[req.thieu > 0]
    if not shortage.empty:
        st.error("Chưa thể giữ kho/phát lệnh. Thiếu: " + ", ".join(
            f"{r.ma_vat_tu} thiếu {r.thieu:g} {r.don_vi}" for r in shortage.itertuples()))
    else:
        st.success("Tồn khả dụng đáp ứng BOM của lệnh này. Phần giữ kho của lệnh khác đã được loại trừ.")
    if st.button("Giữ vật tư theo FIFO", key="reserve_materials", use_container_width=True,
                 disabled=not shortage.empty):
        held = show_error(P.reserve_materials, m)
        if held is not None:
            st.success(f"Đã giữ vật tư cho {m} theo lô nhập trước – xuất trước.")
            st.rerun()
    held_rows = P.reserved_materials(m)
    if not held_rows.empty:
        st.caption("Chi tiết lô vật tư đang giữ/đã xuất cho lệnh")
        st.dataframe(held_rows, width="stretch", hide_index=True)
    ca = st.selectbox("Ca làm việc", ["CA1", "CA2"])
    c1, c2 = st.columns(2)
    if c1.button("Tự phân công công nhân", use_container_width=True):
        result = show_error(P.auto_assign, m, ca, str(start))
        if result is not None:
            st.success("Đã phân công công nhân theo kỹ năng tại từng trạm.")
            st.rerun()
    if c2.button("Phát lệnh xuống xưởng", type="primary", use_container_width=True):
        if show_error(P.release_order, m) is not None:
            st.success(f"Đã phát lệnh {m}; vật tư được tự động giữ kho nếu chưa giữ trước đó.")
            st.rerun()
    st.caption("Phân công hiện tại")
    assigned = query_df("""SELECT p.ma_tram,t.ten_tram,p.ma_nv,n.ho_ten,p.ma_ca,p.ngay
                          FROM phan_cong p JOIN tram t ON t.ma_tram=p.ma_tram
                          JOIN nhan_vien n ON n.ma_nv=p.ma_nv
                          WHERE p.ma_lsx=? ORDER BY t.thu_tu_tren_day_chuyen""", (m,))
    st.dataframe(assigned, width="stretch", hide_index=True)
else:
    st.info("Chưa có lệnh đã lập lịch. Hãy lưu lịch ở mục 2 trước khi phân công và phát lệnh.")

st.subheader("4. Danh sách lệnh sản xuất")
all_orders = query_df("""SELECT ma_lsx,ma_dh,ma_san_pham,so_luong_ke_hoach,so_luong_dat,so_luong_loi,
                       trang_thai,uu_tien,bat_dau_kh,ket_thuc_kh FROM lenh_san_xuat
                       ORDER BY ngay_tao DESC,ma_lsx""")
st.dataframe(all_orders, width="stretch", hide_index=True)
