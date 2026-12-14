"""M5 - Kiểm tra chất lượng, Pareto và cảnh báo."""
import pandas as pd
from db.database import execute, query_df, fetch_one
from services.common import now_str


def record_inspection(ma_lsx,ma_tram,so_mau,so_dat,ma_loi=None,so_luong_loi=0,ma_nv_qc=None,ts=None):
    so_mau,so_dat,so_luong_loi=int(so_mau),int(so_dat),int(so_luong_loi)
    if so_mau<=0 or so_dat<0 or so_luong_loi<0: raise ValueError("Số mẫu phải dương; số đạt/lỗi không được âm")
    if so_dat+so_luong_loi>so_mau: raise ValueError("Số đạt + số lỗi không được vượt số mẫu")
    if so_luong_loi>0 and not ma_loi: raise ValueError("Có sản phẩm lỗi phải chọn mã lỗi")
    order=fetch_one("SELECT ma_san_pham FROM lenh_san_xuat WHERE ma_lsx=?",(ma_lsx,))
    if not order: raise ValueError(f"Không có lệnh {ma_lsx}")
    if not fetch_one("SELECT 1 ok FROM quy_trinh WHERE ma_san_pham=? AND ma_tram=?",(order["ma_san_pham"],ma_tram)):
        raise ValueError(f"Trạm {ma_tram} không thuộc quy trình sản phẩm")
    if ma_loi and not fetch_one("SELECT 1 ok FROM ma_loi WHERE ma_loi=? AND ma_tram_phat_sinh=?",(ma_loi,ma_tram)):
        raise ValueError(f"Mã lỗi {ma_loi} không thuộc trạm {ma_tram}")
    ket_luan="Đạt" if so_luong_loi==0 else "Không đạt"
    return execute("""INSERT INTO kiem_tra_chat_luong(ma_lsx,ma_tram,thoi_diem,so_mau,so_dat,ma_loi,so_luong_loi,ket_luan,ma_nv_qc)
                    VALUES(?,?,?,?,?,?,?,?,?)""",(ma_lsx,ma_tram,ts or now_str(),so_mau,so_dat,ma_loi,so_luong_loi,ket_luan,ma_nv_qc))


def pareto_defects():
    df=query_df("""SELECT q.ma_loi,m.ten_loi,q.ma_tram,SUM(q.so_luong_loi) so_luong
                  FROM kiem_tra_chat_luong q LEFT JOIN ma_loi m ON m.ma_loi=q.ma_loi
                  WHERE q.so_luong_loi>0 GROUP BY q.ma_loi,m.ten_loi,q.ma_tram ORDER BY so_luong DESC,q.ma_loi""")
    if df.empty:
        df["ty_le"]=pd.Series(dtype=float); df["ty_le_tich_luy"]=pd.Series(dtype=float); return df
    total=float(df.so_luong.sum()); df["ty_le"]=df.so_luong/total; df["ty_le_tich_luy"]=df.ty_le.cumsum()
    return df


def defect_rate_by_station():
    df=query_df("""SELECT t.ma_tram,t.ten_tram,COALESCE(SUM(n.so_luong_dat),0) so_dat,
                  COALESCE(SUM(n.so_luong_loi),0) so_loi
                  FROM tram t LEFT JOIN nhat_ky_cong_doan n ON n.ma_tram=t.ma_tram AND n.thoi_diem_ket_thuc IS NOT NULL
                  GROUP BY n.ma_tram,t.ten_tram ORDER BY t.ma_tram""")
    df["tong_so"]=df.so_dat+df.so_loi
    df["ty_le_loi"]=df.apply(lambda r:r.so_loi/r.tong_so if r.tong_so else 0.0,axis=1)
    return df


def quality_alerts(threshold=0.05):
    df=defect_rate_by_station()
    return df[df.ty_le_loi>float(threshold)].copy()


# ===== Quản lý phế phẩm và tái gia công =====

def record_scrap(ma_lsx, ma_tram, so_luong, ma_loi=None, ghi_chu=None,
                 ma_nhat_ky=None, nguon_ghi_nhan="Thủ công", ts=None):
    """Ghi nhận phế phẩm phát hiện bổ sung; lỗi từ kết thúc công đoạn được tự ghi."""
    from db.database import transaction

    so_luong = int(so_luong)
    if so_luong <= 0:
        raise ValueError("Số lượng phế phẩm phải lớn hơn 0")
    order = fetch_one("SELECT ma_san_pham FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,))
    if not order:
        raise ValueError(f"Không có lệnh {ma_lsx}")
    if not fetch_one("SELECT 1 ok FROM quy_trinh WHERE ma_san_pham=? AND ma_tram=?", (order["ma_san_pham"], ma_tram)):
        raise ValueError(f"Trạm {ma_tram} không thuộc quy trình sản phẩm")
    if ma_loi and not fetch_one("SELECT 1 ok FROM ma_loi WHERE ma_loi=? AND ma_tram_phat_sinh=?", (ma_loi, ma_tram)):
        raise ValueError(f"Mã lỗi {ma_loi} không thuộc trạm {ma_tram}")
    if ma_nhat_ky:
        log = fetch_one("SELECT ma_lsx,ma_tram,thoi_diem_ket_thuc FROM nhat_ky_cong_doan WHERE id=?", (ma_nhat_ky,))
        if not log or log["ma_lsx"] != ma_lsx or log["ma_tram"] != ma_tram or not log["thoi_diem_ket_thuc"]:
            raise ValueError("Nhật ký công đoạn không khớp lệnh/trạm hoặc chưa kết thúc")
    with transaction() as conn:
        cur = conn.execute("""INSERT INTO phe_pham(ma_lsx,ma_tram,ma_nhat_ky,ma_loi,so_luong,
                         nguon_ghi_nhan,ghi_chu,thoi_diem)
                         VALUES(?,?,?,?,?,?,?,?)""",
                           (ma_lsx, ma_tram, ma_nhat_ky, ma_loi, so_luong,
                            nguon_ghi_nhan, ghi_chu, ts or now_str()))
        return cur.lastrowid


def scrap_list(ma_lsx=None):
    sql = """SELECT p.id,p.ma_lsx,p.ma_tram,t.ten_tram,p.ma_nhat_ky,p.ma_loi,m.ten_loi,
              p.so_luong,p.so_luong_thu_hoi,p.so_luong_loi_tai_gia_cong,
              p.so_luong-p.so_luong_thu_hoi AS so_luong_phe_pham_con_lai,
              p.nguon_ghi_nhan,p.huong_xu_ly,p.trang_thai,p.ghi_chu,p.thoi_diem
              FROM phe_pham p JOIN tram t ON t.ma_tram=p.ma_tram
              LEFT JOIN ma_loi m ON m.ma_loi=p.ma_loi"""
    if ma_lsx:
        return query_df(sql + " WHERE p.ma_lsx=? ORDER BY p.thoi_diem DESC,p.id DESC", (ma_lsx,))
    return query_df(sql + " ORDER BY p.thoi_diem DESC,p.id DESC")


def classify_scrap(scrap_id, ma_loi=None, huong_xu_ly="Loại bỏ", ghi_chu=None, ts=None):
    """Phân loại phế phẩm; chọn tái gia công sẽ tự tạo một phiếu tái gia công."""
    from db.database import transaction

    if huong_xu_ly not in ("Loại bỏ", "Tái gia công"):
        raise ValueError("Hướng xử lý phải là Loại bỏ hoặc Tái gia công")
    stamp = ts or now_str()
    with transaction() as conn:
        row = conn.execute("SELECT * FROM phe_pham WHERE id=?", (int(scrap_id),)).fetchone()
        if not row:
            raise ValueError(f"Không có bản ghi phế phẩm #{scrap_id}")
        if row["huong_xu_ly"] != "Chờ phân loại":
            raise ValueError("Phế phẩm này đã được phân loại")
        if huong_xu_ly == "Tái gia công":
            route = [r[0] for r in conn.execute("""SELECT q.ma_tram FROM quy_trinh q
                         JOIN lenh_san_xuat l ON l.ma_san_pham=q.ma_san_pham
                         WHERE l.ma_lsx=? ORDER BY q.thu_tu""", (row["ma_lsx"],)).fetchall()]
            if row["ma_tram"] in route:
                later = route[route.index(row["ma_tram"]) + 1:]
                if later:
                    marks = ",".join("?" for _ in later)
                    started = conn.execute(f"SELECT 1 FROM nhat_ky_cong_doan WHERE ma_lsx=? AND ma_tram IN ({marks}) LIMIT 1",
                                            (row["ma_lsx"], *later)).fetchone()
                    if started:
                        raise ValueError("Không thể đưa phế phẩm về tái gia công vì công đoạn sau đã bắt đầu; hãy chọn Loại bỏ hoặc xử lý theo quy trình chất lượng riêng")
        if ma_loi and not conn.execute("SELECT 1 FROM ma_loi WHERE ma_loi=? AND ma_tram_phat_sinh=?", (ma_loi, row["ma_tram"])).fetchone():
            raise ValueError(f"Mã lỗi {ma_loi} không thuộc trạm {row['ma_tram']}")
        status = "Đã loại bỏ" if huong_xu_ly == "Loại bỏ" else "Chờ tái gia công"
        conn.execute("UPDATE phe_pham SET ma_loi=COALESCE(?,ma_loi),huong_xu_ly=?,trang_thai=?,ghi_chu=COALESCE(?,ghi_chu) WHERE id=?",
                     (ma_loi, huong_xu_ly, status, ghi_chu, int(scrap_id)))
        if huong_xu_ly == "Tái gia công":
            cur = conn.execute("""INSERT INTO tai_gia_cong(ma_phe_pham,ma_lsx,ma_tram,so_luong_ke_hoach,
                            trang_thai,ly_do,thoi_diem_tao) VALUES(?,?,?,?,'Chờ thực hiện',?,?)""",
                               (int(scrap_id), row["ma_lsx"], row["ma_tram"], int(row["so_luong"]), ghi_chu, stamp))
            return int(cur.lastrowid)
        return True


def rework_list(ma_lsx=None):
    sql = """SELECT r.id,r.ma_phe_pham,r.ma_lsx,r.ma_tram,t.ten_tram,r.so_luong_ke_hoach,
              r.so_luong_dat,r.so_luong_loi,r.trang_thai,r.ma_nv,n.ho_ten,r.ly_do,
              r.thoi_diem_tao,r.thoi_diem_bat_dau,r.thoi_diem_ket_thuc
              FROM tai_gia_cong r JOIN tram t ON t.ma_tram=r.ma_tram
              LEFT JOIN nhan_vien n ON n.ma_nv=r.ma_nv"""
    if ma_lsx:
        return query_df(sql + " WHERE r.ma_lsx=? ORDER BY r.id DESC", (ma_lsx,))
    return query_df(sql + " ORDER BY r.id DESC")


def start_rework(rework_id, ma_nv=None, ts=None):
    from db.database import transaction

    stamp = ts or now_str()
    with transaction() as conn:
        row = conn.execute("SELECT * FROM tai_gia_cong WHERE id=?", (int(rework_id),)).fetchone()
        if not row:
            raise ValueError(f"Không có phiếu tái gia công #{rework_id}")
        if row["trang_thai"] != "Chờ thực hiện":
            raise ValueError("Phiếu tái gia công không ở trạng thái Chờ thực hiện")
        if not ma_nv:
            raise ValueError("Phải chọn công nhân phụ trách tái gia công để bảo đảm truy xuất người thực hiện")
        skill = conn.execute("""SELECT 1 FROM nhan_vien n JOIN ky_nang k ON k.ma_nv=n.ma_nv
                              WHERE n.ma_nv=? AND n.vai_tro='công nhân' AND k.ma_tram=?""",
                             (ma_nv, row["ma_tram"])).fetchone()
        if not skill:
            raise ValueError(f"Nhân viên {ma_nv} không có kỹ năng tại {row['ma_tram']}")
        conn.execute("UPDATE tai_gia_cong SET trang_thai='Đang thực hiện',ma_nv=?,thoi_diem_bat_dau=? WHERE id=?",
                     (ma_nv, stamp, int(rework_id)))
    return True


def finish_rework(rework_id, so_dat, so_loi, ts=None):
    from db.database import transaction

    so_dat, so_loi = int(so_dat), int(so_loi)
    if so_dat < 0 or so_loi < 0:
        raise ValueError("Số lượng đạt/lỗi tái gia công không được âm")
    stamp = ts or now_str()
    with transaction() as conn:
        row = conn.execute("SELECT * FROM tai_gia_cong WHERE id=?", (int(rework_id),)).fetchone()
        if not row:
            raise ValueError(f"Không có phiếu tái gia công #{rework_id}")
        if row["trang_thai"] != "Đang thực hiện":
            raise ValueError("Chỉ kết thúc phiếu đang thực hiện")
        if so_dat + so_loi != int(row["so_luong_ke_hoach"]):
            raise ValueError(f"Tổng đạt + lỗi phải bằng số lượng tái gia công ({row['so_luong_ke_hoach']})")
        conn.execute("""UPDATE tai_gia_cong SET so_luong_dat=?,so_luong_loi=?,trang_thai='Hoàn thành',
                       thoi_diem_ket_thuc=? WHERE id=?""", (so_dat, so_loi, stamp, int(rework_id)))
        status = "Đã tái gia công" if so_dat > 0 else "Không thu hồi được"
        conn.execute("""UPDATE phe_pham SET so_luong_thu_hoi=?,so_luong_loi_tai_gia_cong=?,trang_thai=?
                       WHERE id=?""", (so_dat, so_loi, status, row["ma_phe_pham"]))
        order_state = conn.execute("SELECT trang_thai,ma_san_pham FROM lenh_san_xuat WHERE ma_lsx=?", (row["ma_lsx"],)).fetchone()
        last_station = conn.execute("SELECT ma_tram FROM quy_trinh WHERE ma_san_pham=? ORDER BY thu_tu DESC LIMIT 1", (order_state["ma_san_pham"],)).fetchone()
        if last_station and row["ma_tram"] == last_station["ma_tram"] and order_state["trang_thai"] == "Hoàn thành" and so_dat > 0:
            # Phế phẩm ở công đoạn cuối được thu hồi sau khi lệnh đã hoàn thành.
            conn.execute("UPDATE lenh_san_xuat SET so_luong_dat=so_luong_dat+?,so_luong_loi=MAX(0,so_luong_loi-?) WHERE ma_lsx=?",
                         (so_dat, so_dat, row["ma_lsx"]))
    return True


def scrap_summary():
    """Tổng hợp phế phẩm phát sinh, lượng thu hồi và lượng phế phẩm còn lại."""
    df = scrap_list()
    if df.empty:
        return pd.DataFrame(columns=["ma_tram", "ten_tram", "so_luong_phat_sinh", "so_luong_thu_hoi", "so_luong_phe_pham_con_lai"])
    return (df.groupby(["ma_tram", "ten_tram"], as_index=False)
            .agg(so_luong_phat_sinh=("so_luong", "sum"),
                 so_luong_thu_hoi=("so_luong_thu_hoi", "sum"),
                 so_luong_phe_pham_con_lai=("so_luong_phe_pham_con_lai", "sum")))
