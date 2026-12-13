"""M6 Thiết bị."""
import pandas as pd

from db.database import execute, query_df
from services.common import to_dt


def _minutes(a, b):
    """Số phút từ a đến b."""
    return (to_dt(b) - to_dt(a)).total_seconds() / 60


def _overlap(a0, a1, b0, b1):
    """Số phút giao nhau của hai khoảng [a0, a1] và [b0, b1]."""
    s, e = max(to_dt(a0), to_dt(b0)), min(to_dt(a1), to_dt(b1))
    return max(0.0, (e - s).total_seconds() / 60)


def record_downtime(ma_tb, bat_dau, ket_thuc, ma_nguyen_nhan, ma_lsx=None, ghi_chu=None):
    """Ghi một lần dừng máy; thời điểm kết thúc phải sau thời điểm bắt đầu."""
    if to_dt(ket_thuc) <= to_dt(bat_dau):
        raise ValueError("Thời điểm kết thúc dừng máy phải sau thời điểm bắt đầu")
    return execute("""INSERT INTO dung_may (ma_tb, ma_lsx, thoi_diem_bat_dau, thoi_diem_ket_thuc,
                      ma_nguyen_nhan, ghi_chu) VALUES (?,?,?,?,?,?)""",
                   (ma_tb, ma_lsx, bat_dau, ket_thuc, ma_nguyen_nhan, ghi_chu))


def downtime_summary():
    """Tổng phút dừng theo trạm và nguyên nhân."""
    df = query_df("""SELECT t.ma_tram, d.ma_nguyen_nhan, n.ten, n.anh_huong_oee,
                     d.thoi_diem_bat_dau, d.thoi_diem_ket_thuc
                     FROM dung_may d JOIN thiet_bi t ON t.ma_tb = d.ma_tb
                     JOIN nguyen_nhan_dung n ON n.ma_nguyen_nhan = d.ma_nguyen_nhan""")
    if df.empty:
        return pd.DataFrame(columns=["ma_tram", "ma_nguyen_nhan", "ten", "phut"])
    df["phut"] = [_minutes(a, b) for a, b in zip(df.thoi_diem_bat_dau, df.thoi_diem_ket_thuc)]
    return df.groupby(["ma_tram", "ma_nguyen_nhan", "ten"], as_index=False)["phut"].sum()


def calc_oee(ma_tram, tu, den):
    """OEE = A x P x Q của một trạm trong khoảng [tu, den]."""
    dm = query_df("""SELECT d.thoi_diem_bat_dau a, d.thoi_diem_ket_thuc b, n.anh_huong_oee
                     FROM dung_may d JOIN thiet_bi t ON t.ma_tb = d.ma_tb
                     JOIN nguyen_nhan_dung n ON n.ma_nguyen_nhan = d.ma_nguyen_nhan
                     WHERE t.ma_tram = ?""", (ma_tram,))
    planned_stop = sum(_overlap(r.a, r.b, tu, den) for r in dm.itertuples()
                       if r.anh_huong_oee == "không tính")
    avail_loss = sum(_overlap(r.a, r.b, tu, den) for r in dm.itertuples()
                     if r.anh_huong_oee == "khả dụng")
    planned = _minutes(tu, den) - planned_stop
    run = planned - avail_loss
    logs = query_df("""SELECT n.so_luong_dat, n.so_luong_loi, q.thoi_gian_chuan_phut
                       FROM nhat_ky_cong_doan n JOIN lenh_san_xuat l ON l.ma_lsx = n.ma_lsx
                       JOIN quy_trinh q ON q.ma_san_pham = l.ma_san_pham AND q.ma_tram = n.ma_tram
                       WHERE n.ma_tram = ? AND n.thoi_diem_ket_thuc BETWEEN ? AND ?""",
                    (ma_tram, tu, den))
    total = float((logs.so_luong_dat + logs.so_luong_loi).sum()) if not logs.empty else 0.0
    good = float(logs.so_luong_dat.sum()) if not logs.empty else 0.0
    ideal = float(((logs.so_luong_dat + logs.so_luong_loi) * logs.thoi_gian_chuan_phut).sum()) \
        if not logs.empty else 0.0
    A = run / planned if planned > 0 else 0.0
    Pf = min(ideal / run, 1.0) if run > 0 else 0.0     # chặn P tối đa bằng 1
    Q = good / total if total > 0 else 0.0
    return {"ma_tram": ma_tram, "ke_hoach_phut": round(planned, 1), "dung_phut": round(avail_loss, 1),
            "A": round(A, 4), "P": round(Pf, 4), "Q": round(Q, 4), "OEE": round(A * Pf * Q, 4)}


def production_window():
    """Khoảng mặc định: từ lúc công đoạn đầu tiên bắt đầu đến công đoạn cuối cùng kết thúc."""
    r = query_df("""SELECT MIN(thoi_diem_bat_dau) tu, MAX(thoi_diem_ket_thuc) den
                    FROM nhat_ky_cong_doan WHERE thoi_diem_ket_thuc IS NOT NULL""")
    if r.empty or pd.isna(r["tu"].iloc[0]) or pd.isna(r["den"].iloc[0]):
        return None, None
    return str(r["tu"].iloc[0]), str(r["den"].iloc[0])


def oee_all(tu, den):
    """OEE của tất cả các trạm trong cùng khoảng thời gian."""
    trams = list(query_df("SELECT ma_tram FROM tram ORDER BY thu_tu_tren_day_chuyen")["ma_tram"])
    return pd.DataFrame([calc_oee(t, tu, den) for t in trams])