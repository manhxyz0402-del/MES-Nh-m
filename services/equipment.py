"""M5 Thiết bị."""
from db.database import execute, query_df, transaction
from services.common import now_str, to_dt

def record_downtime(ma_tb, bat_dau, ket_thuc, ma_nguyen_nhan, ma_lsx=None, ghi_chu=None):
    """Ghi một lần dừng máy; thời điểm kết thúc phải sau thời điểm bắt đầu."""
    if to_dt(ket_thuc) <= to_dt(bat_dau):
        raise ValueError("Thời điểm kết thúc dừng máy phải sau thời điểm bắt đầu")
    return execute("""INSERT INTO dung_may (ma_tb, ma_lsx, thoi_diem_bat_dau, thoi_diem_ket_thuc,
                      ma_nguyen_nhan, ghi_chu) VALUES (?,?,?,?,?,?)""",
                   (ma_tb, ma_lsx, bat_dau, ket_thuc, ma_nguyen_nhan, ghi_chu))

def downtime_summary():
    return query_df("""
        SELECT ma_tram, ly_do,
               COUNT(*) AS so_lan,
               ROUND(SUM(
                   (strftime('%s', COALESCE(ket_thuc, datetime('now'))) -
                    strftime('%s', bat_dau)) / 60.0
               ), 1) AS tong_phut
        FROM su_co_thiet_bi
        GROUP BY ma_tram, ly_do
        ORDER BY tong_phut DESC""")

def oee(ma_tram, tu_ngay, den_ngay, ca_phut=450):
    rows = query_df("""
        SELECT bat_dau, ket_thuc FROM su_co_thiet_bi
        WHERE ma_tram = ? AND bat_dau >= ? AND bat_dau < ?""",
        (ma_tram, tu_ngay, den_ngay))
    from datetime import datetime
    n_days = (to_dt(den_ngay) - to_dt(tu_ngay)).days or 1
    total_phut = n_days * ca_phut
    if rows.empty:
        downtime = 0.0
    else:
        def mins(r):
            end = r.ket_thuc or now_str()
            return (datetime.fromisoformat(str(end)) -
                    datetime.fromisoformat(str(r.bat_dau))).total_seconds() / 60
        downtime = rows.apply(mins, axis=1).sum()
    availability = max(0.0, (total_phut - downtime) / total_phut) if total_phut else 0
    prod = query_df("""
        SELECT SUM(so_luong_ok) ok, SUM(so_luong_ok + so_luong_loi) total
        FROM cong_doan_sx WHERE ma_tram = ? AND bat_dau_tt >= ? AND bat_dau_tt < ?""",
        (ma_tram, tu_ngay, den_ngay))
    ok = float(prod["ok"].iloc[0] or 0)
    total = float(prod["total"].iloc[0] or 0)
    quality = ok / total if total else 1.0
    return {"availability": round(availability, 3),
            "quality": round(quality, 3),
            "oee": round(availability * quality, 3)}