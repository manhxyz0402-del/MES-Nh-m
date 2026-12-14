"""M6 - Thiết bị, dừng máy và OEE."""
import pandas as pd
from db.database import execute, query_df, fetch_one
from services.common import minutes_between, to_dt


def record_downtime(ma_tb, bat_dau, ket_thuc, ma_nguyen_nhan, ma_lsx=None, ghi_chu=None):
    if to_dt(ket_thuc) <= to_dt(bat_dau):
        raise ValueError("Thời điểm kết thúc phải sau thời điểm bắt đầu")
    if not fetch_one("SELECT 1 ok FROM thiet_bi WHERE ma_tb=?", (ma_tb,)):
        raise ValueError(f"Không có thiết bị {ma_tb}")
    if not fetch_one("SELECT 1 ok FROM nguyen_nhan_dung WHERE ma_nguyen_nhan=?", (ma_nguyen_nhan,)):
        raise ValueError(f"Không có nguyên nhân dừng {ma_nguyen_nhan}")
    if ma_lsx and not fetch_one("SELECT 1 ok FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)):
        raise ValueError(f"Không có lệnh {ma_lsx}")
    return execute("INSERT INTO dung_may(ma_tb,ma_lsx,thoi_diem_bat_dau,thoi_diem_ket_thuc,ma_nguyen_nhan,ghi_chu) VALUES(?,?,?,?,?,?)",
                   (ma_tb, ma_lsx, str(bat_dau), str(ket_thuc), ma_nguyen_nhan, ghi_chu))


def downtime_summary():
    return query_df("""SELECT t.ma_tram,t.ten_tram,d.ma_nguyen_nhan,n.ten,d.ma_tb,COUNT(d.id) so_lan,
                     COALESCE(SUM((julianday(d.thoi_diem_ket_thuc)-julianday(d.thoi_diem_bat_dau))*1440),0) phut_dung
                     FROM tram t LEFT JOIN thiet_bi tb ON tb.ma_tram=t.ma_tram
                     LEFT JOIN dung_may d ON d.ma_tb=tb.ma_tb
                     LEFT JOIN nguyen_nhan_dung n ON n.ma_nguyen_nhan=d.ma_nguyen_nhan
                     GROUP BY t.ma_tram,t.ten_tram,d.ma_nguyen_nhan,n.ten,d.ma_tb ORDER BY t.ma_tram""")


def _overlap(a0, a1, b0, b1):
    s, e = max(to_dt(a0), to_dt(b0)), min(to_dt(a1), to_dt(b1))
    return max(0.0, (e-s).total_seconds()/60)


def calc_oee(ma_tram, tu, den):
    total = minutes_between(tu, den)
    if total <= 0:
        raise ValueError("Khoảng thời gian tính OEE không hợp lệ")
    stops = query_df("""SELECT d.thoi_diem_bat_dau,d.thoi_diem_ket_thuc,n.anh_huong_oee
                       FROM dung_may d JOIN thiet_bi tb ON tb.ma_tb=d.ma_tb
                       JOIN nguyen_nhan_dung n ON n.ma_nguyen_nhan=d.ma_nguyen_nhan
                       WHERE tb.ma_tram=? AND d.thoi_diem_bat_dau<? AND d.thoi_diem_ket_thuc>?""",
                     (ma_tram, str(den), str(tu)))
    planned_stop = avail_stop = 0.0
    for r in stops.itertuples(index=False):
        mins = _overlap(tu, den, r.thoi_diem_bat_dau, r.thoi_diem_ket_thuc)
        if r.anh_huong_oee == "khả dụng": avail_stop += mins
        elif r.anh_huong_oee == "không tính": planned_stop += mins
    planned = max(0.0, total-planned_stop)
    run = max(0.0, planned-avail_stop)
    logs = query_df("SELECT n.so_luong_dat,n.so_luong_loi,q.thoi_gian_chuan_phut "
                    "FROM nhat_ky_cong_doan n JOIN lenh_san_xuat l ON l.ma_lsx=n.ma_lsx "
                    "JOIN quy_trinh q ON q.ma_san_pham=l.ma_san_pham AND q.ma_tram=n.ma_tram "
                    "WHERE n.ma_tram=? AND n.thoi_diem_ket_thuc IS NOT NULL "
                    "AND n.thoi_diem_bat_dau<? AND n.thoi_diem_ket_thuc>?",
                    (ma_tram, str(den), str(tu)))
    good = float(logs.so_luong_dat.fillna(0).sum()) if not logs.empty else 0.0
    bad = float(logs.so_luong_loi.fillna(0).sum()) if not logs.empty else 0.0
    ideal = float((logs.thoi_gian_chuan_phut*(logs.so_luong_dat.fillna(0)+logs.so_luong_loi.fillna(0))).sum()) if not logs.empty else 0.0
    A = run/planned if planned else 0.0
    P = min(ideal/run, 1.0) if run else 0.0
    Q = good/(good+bad) if good+bad else 0.0
    return {"ma_tram":ma_tram,"thoi_gian_ke_hoach":planned,"thoi_gian_dung":avail_stop,
            "thoi_gian_chay":run,"A":A,"P":P,"Q":Q,"OEE":A*P*Q,
            "san_luong_dat":int(good),"san_luong_loi":int(bad)}


def oee_all(tu, den):
    stations = query_df("SELECT ma_tram FROM tram ORDER BY thu_tu_tren_day_chuyen").ma_tram
    return pd.DataFrame([calc_oee(s, tu, den) for s in stations])


def production_window():
    r = query_df("SELECT MIN(thoi_diem_bat_dau) a,MAX(thoi_diem_ket_thuc) b FROM nhat_ky_cong_doan")
    return (r.a.iloc[0], r.b.iloc[0]) if not r.empty and pd.notna(r.a.iloc[0]) else (None, None)


def maintenance_list():
    """Danh sách phiếu bảo trì, thiết bị và trạng thái thực hiện."""
    return query_df("""SELECT p.ma_phieu,p.ma_tb,t.ten_tb,t.ma_tram,p.loai,
                     p.ngay_ke_hoach,p.ngay_thuc_hien,p.noi_dung,
                     CASE WHEN p.ngay_thuc_hien IS NULL THEN 'Chưa thực hiện' ELSE 'Đã thực hiện' END trang_thai
                     FROM phieu_bao_tri p JOIN thiet_bi t ON t.ma_tb=p.ma_tb
                     ORDER BY p.ngay_ke_hoach DESC,p.ma_phieu""")


def schedule_maintenance(ma_tb, loai, ngay_ke_hoach, noi_dung=""):
    """Lập một phiếu bảo trì cho thiết bị."""
    from datetime import date
    loai = str(loai).strip()
    ngay = str(ngay_ke_hoach)[:10]
    if not loai:
        raise ValueError("Vui lòng nhập loại bảo trì")
    try:
        date.fromisoformat(ngay)
    except ValueError as exc:
        raise ValueError("Ngày kế hoạch phải có dạng YYYY-MM-DD") from exc
    if not fetch_one("SELECT 1 ok FROM thiet_bi WHERE ma_tb=?", (ma_tb,)):
        raise ValueError(f"Không có thiết bị {ma_tb}")
    day_code = ngay.replace("-", "")
    last = fetch_one("SELECT COUNT(*) n FROM phieu_bao_tri WHERE ma_phieu LIKE ?", (f"BT-{day_code}-%",))
    ma_phieu = f"BT-{day_code}-{int(last['n']) + 1:03d}"
    execute("INSERT INTO phieu_bao_tri(ma_phieu,ma_tb,loai,ngay_ke_hoach,noi_dung) VALUES(?,?,?,?,?)",
            (ma_phieu, ma_tb, loai, ngay, str(noi_dung).strip() or None))
    return ma_phieu


def complete_maintenance(ma_phieu, ngay_thuc_hien=None):
    """Đánh dấu phiếu bảo trì đã thực hiện."""
    from datetime import date
    ngay = str(ngay_thuc_hien or date.today().isoformat())[:10]
    try:
        date.fromisoformat(ngay)
    except ValueError as exc:
        raise ValueError("Ngày thực hiện phải có dạng YYYY-MM-DD") from exc
    row = fetch_one("SELECT ngay_thuc_hien FROM phieu_bao_tri WHERE ma_phieu=?", (ma_phieu,))
    if not row:
        raise ValueError(f"Không có phiếu bảo trì {ma_phieu}")
    if row["ngay_thuc_hien"]:
        raise ValueError(f"Phiếu {ma_phieu} đã được thực hiện")
    execute("UPDATE phieu_bao_tri SET ngay_thuc_hien=? WHERE ma_phieu=?", (ngay, ma_phieu))
    return True
