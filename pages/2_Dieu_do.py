import streamlit as st
import plotly.express as px

from db.database import query_df
from services import planning as P

from ui import require_role, show_error  # noqa: F401

st.set_page_config(page_title="Điều độ", layout="wide")
require_role("Kế hoạch viên", "Tổ trưởng ca")
st.title("M2 Lệnh sản xuất và điều độ")

def run(fn, *args, ok=None):
    """Gọi hàm nghiệp vụ; lỗi quy tắc hiện thành thông báo thay vì văn bản lỗi đỏ."""
    try:
        res = fn(*args)
        if ok:
            st.success(ok)
        return res
    except ValueError as e:
        st.error(str(e))
        return None


# ---------- 1. Đơn hàng mới -> tạo lệnh ----------
st.subheader("1. Đơn hàng mới")
don_moi = query_df("SELECT ma_dh, ma_san_pham, so_luong, ngay_dat, ngay_giao"
                   " FROM don_hang WHERE trang_thai = 'mới' ORDER BY ngay_dat")
if don_moi.empty:
    st.info("Không có đơn hàng nào ở trạng thái 'mới'.")
else:
    st.dataframe(don_moi, use_container_width=True, hide_index=True)
    c1, c2 = st.columns([3, 1])
    ma_dh = c1.selectbox("Chọn đơn hàng", don_moi.ma_dh)
    if c2.button("Tạo lệnh", use_container_width=True):
        ma = run(P.create_work_order, ma_dh)
        if ma:
            st.success(f"Đã tạo lệnh {ma}")
            st.rerun()

# ---------- 2. Ngày bắt đầu + so sánh quy tắc ----------
st.subheader("2. So sánh quy tắc điều độ")
start_day = str(st.date_input("Ngày bắt đầu sản xuất"))
cmp_df = run(P.compare_rules, start_day)
if cmp_df is not None:
    if cmp_df.empty:
        st.info("Chưa có lệnh nào ở trạng thái 'Mới tạo' hoặc 'Đã lập lịch'.")
    else:
        st.dataframe(cmp_df, use_container_width=True, hide_index=True)

# ---------- 3. Chọn quy tắc + Gantt ----------
st.subheader("3. Lập lịch")
rule = st.radio("Quy tắc", list(P.RULES), horizontal=True,
                format_func=lambda r: f"{r} - {P.RULES[r]}")
res = run(P.schedule_orders, rule, start_day)
if res is not None:
    plan, summ = res
    if plan.empty:
        st.info("Không có lệnh để lập lịch.")
    else:
        fig = px.timeline(plan, x_start="bat_dau", x_end="ket_thuc",
                          y="ma_tram", color="ma_lsx")
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(summ, use_container_width=True, hide_index=True)

        # ---------- 4. Lưu lịch ----------
        if st.button("Lưu lịch"):
            if run(P.save_schedule, plan, ok="Đã lưu lịch, các lệnh chuyển sang 'Đã lập lịch'.") is None:
                pass
            else:
                st.rerun()

# ---------- 5. Vật tư, phân công, phát lệnh ----------
st.subheader("4. Vật tư, phân công và phát lệnh")
da_lap = query_df("SELECT ma_lsx FROM lenh_san_xuat WHERE trang_thai = ? ORDER BY uu_tien",
                  (P.DA_LAP_LICH,))
if da_lap.empty:
    st.info("Chưa có lệnh nào ở trạng thái 'Đã lập lịch'.")
else:
    ma_lsx = st.selectbox("Chọn lệnh đã lập lịch", da_lap.ma_lsx)

    st.markdown("**Nhu cầu vật tư**")
    vt = P.material_requirements(ma_lsx)
    st.dataframe(vt, use_container_width=True, hide_index=True)
    if (vt.thieu > 0).any():
        st.warning("Lệnh này đang thiếu vật tư, chưa thể phát lệnh.")

    ca_list = list(query_df("SELECT DISTINCT ma_ca FROM nhan_vien WHERE ma_ca IS NOT NULL"
                            " ORDER BY ma_ca")["ma_ca"])
    c1, c2 = st.columns(2)
    ma_ca = c1.selectbox("Ca làm việc", ca_list)
    ngay = str(c2.date_input("Ngày làm việc", key="ngay_pc"))

    b1, b2 = st.columns(2)
    if b1.button("Tự phân công", use_container_width=True):
        if run(P.auto_assign, ma_lsx, ma_ca, ngay, ok="Đã phân công đủ các trạm.") is None:
            pass
    if b2.button("Phát lệnh", use_container_width=True):
        run(P.release_order, ma_lsx, ok=f"Đã phát lệnh {ma_lsx}.")

    pc = query_df("SELECT p.ma_tram, p.ma_nv, n.ho_ten, p.ma_ca, p.ngay FROM phan_cong p"
                  " JOIN nhan_vien n ON n.ma_nv = p.ma_nv WHERE p.ma_lsx = ?"
                  " ORDER BY p.ma_tram", (ma_lsx,))
    st.markdown("**Phân công hiện tại**")
    st.dataframe(pc, use_container_width=True, hide_index=True)