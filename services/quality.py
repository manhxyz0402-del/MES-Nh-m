"""M4 Chất lượng."""
import pandas as pd
from db.database import fetch_one, query_df, transaction
from services.common import now_str

def record_inspection(ma_cong_doan, ma_lsx, so_kiem_tra, so_loi, loai_loi, ts=None):
    ts = ts or now_str()
    with transaction() as c:
        c.execute("""INSERT INTO kiem_tra_chat_luong
                     (ma_cong_doan, ma_lsx, so_kiem_tra, so_loi, loai_loi, thoi_diem)
                     VALUES (?, ?, ?, ?, ?, ?)""",
                  (ma_cong_doan, ma_lsx, so_kiem_tra, so_loi, loai_loi, ts))

def pareto_defects():
    return query_df("""
        SELECT loai_loi,
               SUM(so_loi) AS tong_loi,
               ROUND(100.0 * SUM(so_loi) / (SELECT SUM(so_loi) FROM kiem_tra_chat_luong), 1) AS pct
        FROM kiem_tra_chat_luong
        GROUP BY loai_loi
        ORDER BY tong_loi DESC""")

def defect_rate_by_station():
    return query_df("""
        SELECT ma_cong_doan,
               SUM(so_kiem_tra) AS tong_kiem_tra,
               SUM(so_loi) AS tong_loi,
               ROUND(100.0 * SUM(so_loi) / NULLIF(SUM(so_kiem_tra), 0), 2) AS ty_le_loi_pct
        FROM kiem_tra_chat_luong
        GROUP BY ma_cong_doan
        ORDER BY ty_le_loi_pct DESC""")

def quality_alerts(nguong_pct=5.0):
    df = defect_rate_by_station()
    if df.empty:
        return df
    return df[df["ty_le_loi_pct"] >= nguong_pct].reset_index(drop=True)