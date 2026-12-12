import plotly.graph_objects as go
import streamlit as st

from db.database import query_df
from services import quality as Q
from ui import require_role, show_error  # noqa: F401

st.set_page_config(page_title="Chất lượng", layout="wide")
require_role("Nhân viên QC")
st.title("M5 Quản lý chất lượng")


def run(fn, *args, ok=None, **kwargs):
    """Gọi hàm nghiệp vụ; lỗi quy tắc hiện thành thông báo thay vì văn bản lỗi đỏ."""
    try:
        res = fn(*args, **kwargs)
    except ValueError as e:
        st.error(str(e))
        return False, None
    if ok:
        st.session_state["flash"] = ok
    return True, res


if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

# ---------- 1. Form ghi kết quả kiểm tra ----------
st.subheader("1. Ghi kết quả kiểm tra")
lenh = query_df("SELECT ma_lsx FROM lenh_san_xuat WHERE trang_thai IN (?, ?, ?) ORDER BY ma_lsx",
                ("Đang sản xuất", "Tạm dừng", "Hoàn thành"))
tram = query_df("SELECT ma_tram FROM tram ORDER BY thu_tu_tren_day_chuyen")
loi = query_df("SELECT * FROM ma_loi ORDER BY ma_loi")

if lenh.empty:
    st.info("Chưa có lệnh nào đã bắt đầu sản xuất. Hãy chạy công đoạn ở trang Thực thi WIP trước.")
else:
    c1, c2 = st.columns(2)
    ma_lsx = c1.selectbox("Lệnh sản xuất", lenh.ma_lsx)
    ma_tram = c2.selectbox("Trạm", tram.ma_tram)

    # lọc mã lỗi theo trạm nếu bảng mã lỗi có cột trạm
    loi_tram = loi
    if "ma_tram" in loi.columns:
        loi_tram = loi[loi.ma_tram.isna() | (loi.ma_tram == ma_tram)]
    ten_loi = dict(zip(loi_tram.ma_loi, loi_tram.get("ten_loi", loi_tram.ma_loi)))

    c3, c4, c5 = st.columns(3)
    so_mau = c3.number_input("Số mẫu", min_value=1, value=10, step=1)
    so_dat = c4.number_input("Số đạt", min_value=0, value=10, step=1)
    so_loi = c5.number_input("Số lỗi", min_value=0, value=0, step=1)
    ma_loi = st.selectbox("Mã lỗi (bắt buộc nếu có lỗi)", [None] + list(ten_loi),
                          format_func=lambda m: "Không có lỗi" if m is None
                          else f"{m} - {ten_loi[m]}")

    if st.button("Ghi kết quả kiểm tra"):
        okk, _ = run(Q.record_inspection, ma_lsx, ma_tram, int(so_mau), int(so_dat),
                     ma_loi, int(so_loi), ok="Đã ghi kết quả kiểm tra.")
        if okk:
            st.rerun()

# ---------- 2. Pareto ----------
st.subheader("2. Biểu đồ Pareto lỗi")
par = Q.pareto_defects()
if par.empty:
    st.info("Chưa có dữ liệu lỗi để vẽ Pareto.")
else:
    fig = go.Figure()
    fig.add_bar(x=par.ma_loi, y=par.so_luong, name="Số lỗi",
                text=par.ten_loi, hovertext=par.ten_loi)
    fig.add_scatter(x=par.ma_loi, y=par.ty_le_tich_luy * 100, name="Tích lũy (%)",
                    yaxis="y2", mode="lines+markers")
    fig.update_layout(
        yaxis=dict(title="Số lỗi"),
        yaxis2=dict(title="Tỷ lệ tích lũy (%)", overlaying="y", side="right", range=[0, 105]),
        legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(par, use_container_width=True, hide_index=True)

# ---------- 3. Tỷ lệ lỗi theo trạm + cảnh báo ----------
st.subheader("3. Tỷ lệ lỗi theo trạm")
rate = Q.defect_rate_by_station()
if rate.empty:
    st.info("Chưa có công đoạn nào hoàn thành.")
else:
    nguong = st.slider("Ngưỡng cảnh báo (%)", 1, 20, 5) / 100
    st.dataframe(rate, use_container_width=True, hide_index=True)
    alerts = Q.quality_alerts(nguong)
    if alerts.empty:
        st.success(f"Không có trạm nào vượt ngưỡng {nguong:.0%}.")
    else:
        for r in alerts.itertuples():
            st.error(f"Cảnh báo: trạm {r.ma_tram} có tỷ lệ lỗi {r.ty_le_loi:.1%}, "
                     f"vượt ngưỡng {nguong:.0%}.")