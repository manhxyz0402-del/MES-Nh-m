"""M7 - KPI tổng hợp và xuất báo cáo ERP giả lập."""
import os
import pandas as pd
from db.database import query_df


def order_results():
    """Kết quả các lệnh đã hoàn thành, gồm lead time và đúng hạn."""
    return query_df("""SELECT l.ma_lsx,l.ma_dh,l.ma_san_pham,s.ten_san_pham,
                     l.so_luong_ke_hoach,l.so_luong_dat,l.so_luong_loi,d.ngay_giao,
                     MIN(n.thoi_diem_bat_dau) thoi_diem_bat_dau,
                     MAX(n.thoi_diem_ket_thuc) thoi_diem_ket_thuc,
                     CASE WHEN MAX(n.thoi_diem_ket_thuc)<=d.ngay_giao||' 23:59:59' THEN 1 ELSE 0 END dung_han,
                     CASE WHEN MIN(n.thoi_diem_bat_dau) IS NOT NULL AND MAX(n.thoi_diem_ket_thuc) IS NOT NULL
                          THEN (julianday(MAX(n.thoi_diem_ket_thuc))-julianday(MIN(n.thoi_diem_bat_dau)))*1440
                          ELSE NULL END lead_time_phut
                     FROM lenh_san_xuat l JOIN don_hang d ON d.ma_dh=l.ma_dh
                     JOIN san_pham s ON s.ma_san_pham=l.ma_san_pham
                     LEFT JOIN nhat_ky_cong_doan n ON n.ma_lsx=l.ma_lsx
                     WHERE l.trang_thai IN ('Hoàn thành','Đã đóng')
                     GROUP BY l.ma_lsx ORDER BY d.ngay_giao,l.ma_lsx""")


def kpi_summary():
    """5 KPI chính cho trang chủ và Dashboard."""
    orders = query_df("SELECT trang_thai,COUNT(*) n FROM lenh_san_xuat GROUP BY trang_thai")
    states = {r.trang_thai: int(r.n) for r in orders.itertuples(index=False)}
    sums = query_df("SELECT COALESCE(SUM(so_luong_dat),0) dat,COALESCE(SUM(so_luong_loi),0) loi FROM lenh_san_xuat")
    good, bad = float(sums.dat.iloc[0]), float(sums.loi.iloc[0])
    results = order_results()
    if results.empty:
        ontime_rate = None
        lead_time = None
    else:
        ontime_rate = float(results.dung_han.mean())
        lead_values = results.lead_time_phut.dropna()
        lead_time = float(lead_values.mean()) if not lead_values.empty else None
    return {
        "thanh_pham_dat": int(good),
        "so_luong_loi": int(bad),
        "ty_le_loi": bad / (good + bad) if good + bad else 0.0,
        "lenh_theo_trang_thai": states,
        "giao_dung_han": ontime_rate,
        "lead_time_trung_binh": lead_time,
        "lead_time_tb_phut": lead_time,
        "so_lenh": sum(states.values()),
    }


def export_erp_report(path):
    """Xuất một dòng cho mỗi lệnh, kèm sản lượng, lead time và tiêu hao từng vật tư."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    result = order_results()
    use = query_df("""SELECT g.ma_lsx,l.ma_vat_tu,SUM(g.so_luong) AS tieu_hao
                     FROM giao_dich_kho g JOIN lo_vat_tu l ON l.ma_lo=g.ma_lo
                     WHERE g.loai='xuất' GROUP BY g.ma_lsx,l.ma_vat_tu""")
    if not result.empty and not use.empty:
        pivot = use.pivot_table(index="ma_lsx", columns="ma_vat_tu", values="tieu_hao", aggfunc="sum").reset_index()
        result = result.merge(pivot, on="ma_lsx", how="left")
    result.to_csv(path, index=False, encoding="utf-8-sig")
    return path
