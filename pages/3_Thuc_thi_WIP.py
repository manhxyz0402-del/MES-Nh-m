import streamlit as st

from db.database import query_df
from services import execution as X
from simulator import station_sim as S
from services.common import now_str
from ui import require_role, show_error  # noqa: F401

st.set_page_config(page_title="Thực thi, WIP", layout="wide")
require_role("Tổ trưởng ca", "Công nhân vận hành")
st.title("M3 Theo dõi WIP, truy xuất và M4 Thu thập dữ liệu")


def run(fn, *args, ok=None):
    """Gọi hàm nghiệp vụ. Trả về (thành công?, kết quả); lỗi quy tắc hiện thành thông báo."""
    try:
        res = fn(*args)
    except ValueError as e:
        st.error(str(e))
        return False, None
    if ok:
        st.session_state["flash"] = ok
    return True, res


if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

# ---------- 1. Thời điểm bắt đầu + chạy mô phỏng ----------
st.subheader("1. Thời điểm và mô phỏng")
c1, c2, c3 = st.columns([2, 1, 1])
ts_bd = c1.text_input("Thời điểm bắt đầu (dùng cho nút Bắt đầu)", value=now_str(), key="ts_bd")
seed = c2.number_input("Hạt giống (seed)", min_value=0, value=42, step=1)
if c3.button("Chạy mô phỏng", use_container_width=True):
    da_phat = query_df("SELECT ma_lsx FROM lenh_san_xuat WHERE trang_thai IN (?, ?)"
                       " ORDER BY uu_tien", ("Đã phát lệnh", "Đang sản xuất"))
    if da_phat.empty:
        st.warning("Chưa có lệnh nào được phát. Hãy phát lệnh ở trang Điều độ.")
    else:
        try:
            for i, ma in enumerate(da_phat.ma_lsx):
                S.simulate_order(ma, ts_bd, int(seed) + i)
            st.session_state["flash"] = f"Đã mô phỏng {len(da_phat)} lệnh."
            st.rerun()
        except ValueError as e:
            st.error(str(e))

tab_wip, tab_tt, tab_tx = st.tabs(["Theo dõi WIP", "Thu thập dữ liệu công đoạn", "Truy xuất"])

# ---------- 2 + 3. WIP và thu thập dữ liệu ----------
with tab_wip:
    wip = X.wip_status()
    if wip.empty:
        st.info("Chưa có lệnh nào đang ở trạng thái phát lệnh, đang sản xuất hoặc tạm dừng.")
    else:
        st.dataframe(wip, use_container_width=True, hide_index=True)

with tab_tt:
    st.subheader("Bắt đầu công đoạn")
    sx = query_df("SELECT ma_lsx FROM lenh_san_xuat WHERE trang_thai IN (?, ?) ORDER BY uu_tien",
                  ("Đã phát lệnh", "Đang sản xuất"))
    if sx.empty:
        st.info("Chưa có lệnh nào được phát xuống trạm. Hãy phát lệnh ở trang Điều độ.")
    else:
        a, b, c = st.columns(3)
        ma_lsx = a.selectbox("Lệnh sản xuất", sx.ma_lsx)
        tram = X.next_station(ma_lsx)
        if tram is None:
            b.info("Lệnh này đã qua hết các trạm.")
        else:
            b.text_input("Trạm kế tiếp", tram, disabled=True)
            c.text_input("Số lượng vào trạm", str(X.input_quantity(ma_lsx, tram)), disabled=True)
            if st.button("Bắt đầu"):
                okk, _ = run(X.start_operation, ma_lsx, tram, ts_bd,
                             ok=f"Đã bắt đầu {ma_lsx} tại trạm {tram}.")
                if okk:
                    st.rerun()

    st.divider()
    st.subheader("Kết thúc công đoạn")
    dang_lam = query_df("SELECT id, ma_lsx, ma_tram, thoi_diem_bat_dau FROM nhat_ky_cong_doan"
                        " WHERE thoi_diem_ket_thuc IS NULL ORDER BY id")
    if dang_lam.empty:
        st.info("Không có công đoạn nào đang làm dở.")
    else:
        st.dataframe(dang_lam, use_container_width=True, hide_index=True)
        info = dang_lam.set_index("id")
        log_id = st.selectbox(
            "Chọn công đoạn", list(info.index),
            format_func=lambda i: f"{info.loc[i, 'ma_lsx']} - trạm {info.loc[i, 'ma_tram']}")
        qty_in = int(X.input_quantity(info.loc[log_id, "ma_lsx"], info.loc[log_id, "ma_tram"]))
        st.caption(f"Số lượng vào trạm: {qty_in}")
        a, b = st.columns(2)
        so_dat = a.number_input("Số đạt", min_value=0, max_value=qty_in, value=qty_in, step=1)
        so_loi = b.number_input("Số lỗi", min_value=0, max_value=qty_in, value=0, step=1)
        if st.button("Kết thúc"):
            okk, _ = run(X.finish_operation, int(log_id), int(so_dat), int(so_loi),
                         ok="Đã ghi nhận kết thúc công đoạn.")
            if okk:
                st.rerun()

# ---------- 4. Truy xuất ----------
with tab_tx:
    st.subheader("Hồ sơ phả hệ theo lệnh")
    tat_ca = query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ma_lsx")
    if tat_ca.empty:
        st.info("Chưa có lệnh sản xuất.")
    else:
        ma = st.selectbox("Chọn lệnh", tat_ca.ma_lsx, key="tx_lsx")
        ten = {"cong_doan": "Công đoạn", "vat_tu": "Lô vật tư đã xuất",
               "kiem_tra": "Kiểm tra chất lượng", "dung_may": "Dừng máy",
               "trang_thai": "Lịch sử trạng thái"}
        for k, df in X.trace_order(ma).items():
            st.markdown(f"**{ten[k]}**")
            if df.empty:
                st.caption("Không có dữ liệu.")
            else:
                st.dataframe(df, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Truy xuất ngược theo lô vật tư")
    lo = query_df("SELECT ma_lo FROM lo_vat_tu ORDER BY ma_lo")
    if lo.empty:
        st.info("Chưa có lô vật tư.")
    else:
        ma_lo = st.selectbox("Chọn lô vật tư", lo.ma_lo)
        kq = X.trace_lot(ma_lo)
        if kq.empty:
            st.info("Lô này chưa được dùng cho lệnh nào.")
        else:
            st.dataframe(kq, use_container_width=True, hide_index=True)