"""M3-M4 - Thực thi công đoạn, theo dõi WIP và truy xuất nguồn gốc."""
from datetime import datetime

import streamlit as st

from db.database import query_df
from services import execution as X
from simulator import station_sim as S
from ui import require_role, show_error

TS_FORMAT = "%Y-%m-%d %H:%M:%S"

st.set_page_config(page_title="Thực thi và WIP", layout="wide")
require_role("Tổ trưởng ca", "Công nhân vận hành")


def now_str() -> str:
    return datetime.now().replace(microsecond=0).strftime(TS_FORMAT)


def valid_ts(value: str) -> bool:
    """Kiểm tra chuỗi thời gian đúng định dạng YYYY-MM-DD HH:MM:SS."""
    try:
        datetime.strptime(value.strip(), TS_FORMAT)
        return True
    except ValueError:
        st.error("Thời gian không hợp lệ. Dùng định dạng YYYY-MM-DD HH:MM:SS.")
        return False


st.title("M3–M4 – Thực thi sản xuất, WIP và truy xuất")
st.caption(
    "Theo dõi lệnh từ T1 đến T5; mỗi thao tác tạo nhật ký để truy xuất được "
    "người thực hiện, thời gian, sản lượng và vật tư."
)

# ---------------------------------------------------------------- Mô phỏng
with st.expander("Mô phỏng toàn bộ lệnh đã phát", expanded=False):
    sim_start = st.text_input(
        "Thời điểm bắt đầu mô phỏng (YYYY-MM-DD HH:MM:SS)",
        value="2026-11-10 06:00:00",
    )
    seed = st.number_input("Hạt giống ngẫu nhiên", min_value=0, value=1, step=1)
    if st.button("Chạy mô phỏng các lệnh đã phát", type="primary"):
        if valid_ts(sim_start):
            sim_result = show_error(S.simulate_released, sim_start.strip(), int(seed))
            if sim_result is not None:
                st.session_state["sim_result"] = sim_result

# Hiển thị kết quả ngoài expander (Streamlit không cho phép expander lồng nhau)
sim_result = st.session_state.get("sim_result")
if sim_result:
    st.success(f"Đã mô phỏng {len(sim_result)} lệnh sản xuất.")
    with st.expander("Kết quả mô phỏng lần chạy gần nhất"):
        sim_order = st.selectbox("Chọn lệnh", list(sim_result.keys()), key="sim_order")
        st.write(sim_result[sim_order])

# ---------------------------------------------------------------- 1. WIP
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

# ---------------------------------------------------------------- 2. Thực hiện
st.divider()
st.subheader("2. Ghi nhận thực hiện công đoạn")
orders = query_df(
    """SELECT ma_lsx, trang_thai, ma_san_pham, so_luong_ke_hoach
       FROM lenh_san_xuat
       WHERE trang_thai IN ('Đã phát lệnh', 'Đang sản xuất')
       ORDER BY uu_tien, ma_lsx"""
)
if orders.empty:
    st.info("Không có lệnh được phát để thực hiện. "
            "Hãy lập lịch, phân công và phát lệnh ở trang Điều độ.")
else:
    m = st.selectbox("Lệnh sản xuất", orders.ma_lsx.tolist(), key="execute_order")
    state = orders.loc[orders.ma_lsx == m, "trang_thai"].iloc[0]
    st.caption(f"Trạng thái hiện tại: **{state}**")

    next_s = X.next_station(m)
    if next_s:
        qty_in = X.input_quantity(m, next_s)
        st.info(f"Trạm kế tiếp: **{next_s}** · Số lượng đầu vào: **{qty_in:,}**")
        start_ts = st.text_input(
            "Thời điểm bắt đầu (YYYY-MM-DD HH:MM:SS)",
            value=now_str(),
            key=f"start_ts_{m}",
        )
        if st.button("Bắt đầu công đoạn", type="primary", key=f"start_btn_{m}"):
            if valid_ts(start_ts):
                log = show_error(X.start_operation, m, next_s, start_ts.strip())
                if log is not None:
                    st.success(f"Đã tạo nhật ký công đoạn #{log} tại {next_s}.")
                    st.rerun()
    else:
        st.success("Lệnh đã hoàn thành toàn bộ 5 công đoạn.")

    active = query_df(
        """SELECT id, ma_tram, thoi_diem_bat_dau FROM nhat_ky_cong_doan
           WHERE ma_lsx = ? AND thoi_diem_ket_thuc IS NULL ORDER BY id""",
        (m,),
    )
    if not active.empty:
        st.markdown("**Công đoạn đang thực hiện**")
        st.dataframe(active, width="stretch", hide_index=True)

        log_id = int(
            st.selectbox("Chọn nhật ký cần kết thúc", active.id.tolist(), key=f"log_{m}")
        )
        station = active.loc[active.id == log_id, "ma_tram"].iloc[0]
        qty = int(X.input_quantity(m, station))

        with st.form("finish_operation"):
            good = st.number_input("Số lượng đạt", min_value=0, max_value=qty,
                                   value=qty, step=1)
            bad = st.number_input("Số lượng lỗi", min_value=0, max_value=qty,
                                  value=0, step=1)
            end_ts = st.text_input("Thời điểm kết thúc (YYYY-MM-DD HH:MM:SS)",
                                   value=now_str())
            submitted = st.form_submit_button("Kết thúc công đoạn")

        if submitted:
            if int(good) + int(bad) > qty:
                st.error(f"Tổng đạt + lỗi ({int(good) + int(bad)}) vượt số lượng đầu vào ({qty}).")
            elif valid_ts(end_ts):
                if show_error(X.finish_operation, log_id, int(good), int(bad),
                              end_ts.strip()) is not None:
                    st.success("Đã ghi nhận sản lượng công đoạn.")
                    st.rerun()

# ---------------------------------------------------------------- 3. Truy xuất
st.divider()
st.subheader("3. Truy xuất nguồn gốc")
tab1, tab2 = st.tabs(["Truy xuất theo lệnh", "Truy xuất theo lô vật tư"])

with tab1:
    all_orders = query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY ngay_tao DESC, ma_lsx DESC")
    if all_orders.empty:
        st.info("Chưa có lệnh sản xuất để truy xuất.")
    else:
        mo = st.selectbox("Mã lệnh cần truy xuất", all_orders.ma_lsx.tolist(), key="trace_order")
        genealogy = X.trace_order(mo)
        labels = {
            "cong_doan": "Công đoạn",
            "vat_tu": "Vật tư đã xuất",
            "kiem_tra": "Kiểm tra chất lượng",
            "dung_may": "Sự cố dừng máy",
            "trang_thai": "Lịch sử trạng thái",
        }
        for panel, key in zip(st.tabs(list(labels.values())), labels):
            with panel:
                data = genealogy[key]
                if data.empty:
                    st.info("Chưa có dữ liệu cho nhóm truy xuất này.")
                else:
                    st.dataframe(data, width="stretch", hide_index=True)

with tab2:
    lots = query_df("SELECT ma_lo FROM lo_vat_tu ORDER BY ngay_nhap, ma_lo")
    if lots.empty:
        st.info("Chưa có lô vật tư trong kho.")
    else:
        lot = st.selectbox("Mã lô vật tư", lots.ma_lo.tolist(), key="trace_lot")
        traced = X.trace_lot(lot)
        if traced.empty:
            st.info("Lô này chưa có giao dịch xuất cho lệnh sản xuất.")
        else:
            st.dataframe(traced, width="stretch", hide_index=True)