"""M3 - WIP, xuất vật tư, truy xuất; M4 - nhật ký công đoạn."""
from db.database import fetch_one, query_df, transaction
from services import planning as P
from services.common import now_str


def stations_in_order(ma_san_pham):
    return list(query_df("SELECT ma_tram FROM quy_trinh WHERE ma_san_pham=? ORDER BY thu_tu",(ma_san_pham,)).ma_tram)


def next_station(ma_lsx):
    lsx=fetch_one("SELECT ma_san_pham FROM lenh_san_xuat WHERE ma_lsx=?",(ma_lsx,))
    if not lsx: raise ValueError(f"Không có lệnh {ma_lsx}")
    done=set(query_df("SELECT ma_tram FROM nhat_ky_cong_doan WHERE ma_lsx=? AND thoi_diem_ket_thuc IS NOT NULL",(ma_lsx,)).ma_tram)
    for s in stations_in_order(lsx["ma_san_pham"]):
        if s not in done: return s
    return None


def input_quantity(ma_lsx,ma_tram):
    lsx=fetch_one("SELECT ma_san_pham,so_luong_ke_hoach FROM lenh_san_xuat WHERE ma_lsx=?",(ma_lsx,))
    if not lsx: raise ValueError(f"Không có lệnh {ma_lsx}")
    route=stations_in_order(lsx["ma_san_pham"])
    if ma_tram not in route: raise ValueError(f"Trạm {ma_tram} không thuộc quy trình")
    i=route.index(ma_tram)
    if i==0: return int(lsx["so_luong_ke_hoach"])
    prev=fetch_one("SELECT so_luong_dat FROM nhat_ky_cong_doan WHERE ma_lsx=? AND ma_tram=? AND thoi_diem_ket_thuc IS NOT NULL ORDER BY id DESC LIMIT 1",(ma_lsx,route[i-1]))
    base_good = int(prev["so_luong_dat"]) if prev else 0
    recovered = fetch_one("SELECT COALESCE(SUM(so_luong_thu_hoi),0) qty FROM phe_pham WHERE ma_lsx=? AND ma_tram=?", (ma_lsx, route[i-1]))
    return base_good + int(recovered["qty"] if recovered else 0)


def issue_material(ma_lsx, ts, conn):
    """Xuất vật tư FIFO; ưu tiên các lô đã giữ cho lệnh và ghi giảm giữ kho."""
    order = conn.execute("SELECT ma_san_pham,so_luong_ke_hoach FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)).fetchone()
    if not order:
        raise ValueError(f"Không có lệnh {ma_lsx}")
    bom = conn.execute("SELECT ma_vat_tu,dinh_muc,ty_le_hao_hut_pct FROM bom WHERE ma_san_pham=? ORDER BY ma_vat_tu", (order["ma_san_pham"],)).fetchall()
    if not bom:
        raise ValueError("Sản phẩm chưa có định mức BOM")
    # Bổ sung giữ kho nếu lệnh được phát từ phiên bản CSDL cũ chưa có reservation.
    P.reserve_materials(ma_lsx, ts, conn)
    primary_lot = None
    for item in bom:
        ma_vat_tu = item["ma_vat_tu"]
        need = float(item["dinh_muc"]) * (1 + float(item["ty_le_hao_hut_pct"] or 0) / 100) * int(order["so_luong_ke_hoach"])
        reservations = conn.execute("""SELECT g.id,g.ma_lo,g.so_luong_giu-g.so_luong_da_xuat AS con_lai,l.so_luong_con
                                     FROM giu_kho_vat_tu g JOIN lo_vat_tu l ON l.ma_lo=g.ma_lo
                                     WHERE g.ma_lsx=? AND g.ma_vat_tu=? AND g.trang_thai='Đang giữ'
                                     ORDER BY l.ngay_nhap,g.ma_lo""", (ma_lsx, ma_vat_tu)).fetchall()
        reserved = sum(float(r["con_lai"]) for r in reservations)
        if reserved + 1e-8 < need:
            raise ValueError(f"Giữ kho cho {ma_vat_tu} chưa đủ: cần {need:.3f}, đã giữ {reserved:.3f}")
        remaining = need
        for reservation in reservations:
            if remaining <= 1e-8:
                break
            take = min(remaining, float(reservation["con_lai"]))
            if take <= 0:
                continue
            # Dung sai nhỏ cho số thực (BOM có thể sinh số thập phân tuần hoàn).
            # Không để sai số 1e-7 làm từ chối lô đã được giữ đủ; tồn không âm.
            cur = conn.execute("""UPDATE lo_vat_tu
                               SET so_luong_con=MAX(0,so_luong_con-?)
                               WHERE ma_lo=? AND so_luong_con+0.000001>=?""",
                               (take, reservation["ma_lo"], take))
            if cur.rowcount != 1:
                raise ValueError(f"Tồn vật lý lô {reservation['ma_lo']} không đủ để xuất")
            conn.execute("""UPDATE giu_kho_vat_tu SET so_luong_da_xuat=so_luong_da_xuat+?,
                           trang_thai=CASE WHEN so_luong_giu-(so_luong_da_xuat+?)<=0.00000001 THEN 'Đã xuất' ELSE 'Đang giữ' END,
                           thoi_diem_cap_nhat=? WHERE id=?""", (take, take, ts, reservation["id"]))
            conn.execute("INSERT INTO giao_dich_kho(ma_lo,loai,so_luong,ma_lsx,thoi_diem) VALUES(?,'xuất',?,?,?)",
                         (reservation["ma_lo"], take, ma_lsx, ts))
            if ma_vat_tu == "VT-001" and primary_lot is None:
                primary_lot = reservation["ma_lo"]
            remaining -= take
        if remaining > 1e-7:
            raise ValueError(f"Không thể xuất đủ vật tư {ma_vat_tu}; còn thiếu {remaining:.3f}")
    return primary_lot


def start_operation(ma_lsx,ma_tram,ts=None,ma_nv=None):
    stamp=ts or now_str()
    with transaction() as c:
        order=c.execute("SELECT * FROM lenh_san_xuat WHERE ma_lsx=?",(ma_lsx,)).fetchone()
        if not order: raise ValueError(f"Không có lệnh {ma_lsx}")
        if order["trang_thai"] not in (P.DA_PHAT_LENH,P.DANG_SX): raise ValueError("Lệnh chưa được phát hoặc không ở trạng thái sản xuất")
        expected=next_station(ma_lsx)
        if expected is None: raise ValueError("Lệnh đã hoàn thành toàn bộ công đoạn")
        if ma_tram!=expected: raise ValueError(f"Sai thứ tự công đoạn: lệnh phải thực hiện tại {expected}")
        route = stations_in_order(order["ma_san_pham"])
        expected_index = route.index(expected)
        if expected_index > 0:
            previous_station = route[expected_index - 1]
            pending_scrap = c.execute("""SELECT id,trang_thai FROM phe_pham
                                     WHERE ma_lsx=? AND ma_tram=? AND trang_thai='Chờ tái gia công'""",
                                      (ma_lsx, previous_station)).fetchall()
            if pending_scrap:
                ids = ", ".join(str(row["id"]) for row in pending_scrap)
                raise ValueError(f"Cần hoàn tất phiếu tái gia công phế phẩm tại {previous_station} trước khi chạy {expected}. Mã phế phẩm: {ids}")
        active=c.execute("SELECT id FROM nhat_ky_cong_doan WHERE ma_lsx=? AND ma_tram=? AND thoi_diem_ket_thuc IS NULL",(ma_lsx,ma_tram)).fetchone()
        if active: raise ValueError("Công đoạn này đang được thực hiện")
        if ma_nv is None:
            a=c.execute("SELECT ma_nv FROM phan_cong WHERE ma_lsx=? AND ma_tram=?",(ma_lsx,ma_tram)).fetchone()
            ma_nv=a["ma_nv"] if a else None
        lot=None
        if ma_tram==stations_in_order(order["ma_san_pham"])[0] and not c.execute("SELECT 1 FROM giao_dich_kho WHERE ma_lsx=? AND loai='xuất'",(ma_lsx,)).fetchone():
            lot=issue_material(ma_lsx,stamp,c)
        if order["trang_thai"]==P.DA_PHAT_LENH: P.change_status(ma_lsx,P.DANG_SX,stamp,c)
        cur=c.execute("INSERT INTO nhat_ky_cong_doan(ma_lsx,ma_tram,ma_nv,ma_lo_vat_tu,thoi_diem_bat_dau) VALUES(?,?,?,?,?)",
                      (ma_lsx,ma_tram,ma_nv,lot,stamp))
        return cur.lastrowid


def finish_operation(log_id, so_dat, so_loi, ts=None):
    stamp = ts or now_str()
    so_dat, so_loi = int(so_dat), int(so_loi)
    if so_dat < 0 or so_loi < 0:
        raise ValueError("Số lượng đạt/lỗi không được âm")
    log = fetch_one("SELECT * FROM nhat_ky_cong_doan WHERE id=?", (log_id,))
    if log is None or log["thoi_diem_ket_thuc"] is not None:
        raise ValueError("Nhật ký không tồn tại hoặc đã kết thúc")
    if stamp < log["thoi_diem_bat_dau"]:
        raise ValueError("Thời điểm kết thúc trước thời điểm bắt đầu")
    qty = input_quantity(log["ma_lsx"], log["ma_tram"])
    if so_dat + so_loi > qty:
        raise ValueError(f"Số đạt + số lỗi phải từ 0 đến {qty}")
    with transaction() as c:
        c.execute("UPDATE nhat_ky_cong_doan SET thoi_diem_ket_thuc=?,so_luong_dat=?,so_luong_loi=? WHERE id=?",
                  (stamp, so_dat, so_loi, log_id))
        if so_loi > 0:
            c.execute("""INSERT OR IGNORE INTO phe_pham(ma_lsx,ma_tram,ma_nhat_ky,so_luong,
                          nguon_ghi_nhan,huong_xu_ly,trang_thai,ghi_chu,thoi_diem)
                          VALUES(?,?,?,?,?,'Chờ phân loại','Chờ phân loại',?,?)""",
                      (log["ma_lsx"], log["ma_tram"], log_id, so_loi, "Công đoạn",
                       f"Tự ghi nhận từ nhật ký công đoạn #{log_id}", stamp))
    # Chỉ khi đã xong trạm cuối mới chốt sản lượng thành phẩm và tổng phế phẩm qua mọi trạm.
    if next_station(log["ma_lsx"]) is None:
        with transaction() as c:
            total_bad = c.execute("SELECT COALESCE(SUM(so_luong_loi),0) FROM nhat_ky_cong_doan WHERE ma_lsx=?",
                                  (log["ma_lsx"],)).fetchone()[0]
            total_recovered = c.execute("SELECT COALESCE(SUM(so_luong_thu_hoi),0) FROM phe_pham WHERE ma_lsx=?",
                                        (log["ma_lsx"],)).fetchone()[0]
            net_bad = max(0, int(total_bad) - int(total_recovered))
            c.execute("UPDATE lenh_san_xuat SET so_luong_dat=?,so_luong_loi=? WHERE ma_lsx=?",
                      (so_dat, net_bad, log["ma_lsx"]))
            P.change_status(log["ma_lsx"], P.HOAN_THANH, stamp, c)
    return True


def wip_status():
    df=query_df("""SELECT l.ma_lsx,l.ma_dh,l.ma_san_pham,l.so_luong_ke_hoach,l.trang_thai,
                 l.so_luong_dat,l.so_luong_loi FROM lenh_san_xuat l
                 WHERE l.trang_thai IN (?,?,?) ORDER BY l.uu_tien,l.ma_lsx""",(P.DA_PHAT_LENH,P.DANG_SX,P.TAM_DUNG))
    if df.empty: df["tram_hien_tai"]=[]; df["so_tram_da_qua"]=[]; return df
    def current_step(ma_lsx):
        pending = fetch_one("SELECT ma_tram FROM phe_pham WHERE ma_lsx=? AND trang_thai='Chờ tái gia công' ORDER BY id LIMIT 1", (ma_lsx,))
        return f"Tái gia công {pending['ma_tram']}" if pending else next_station(ma_lsx)
    df["tram_hien_tai"]=df.ma_lsx.map(current_step)
    df["so_tram_da_qua"]=df.ma_lsx.map(lambda m:int(query_df("SELECT COUNT(*) n FROM nhat_ky_cong_doan WHERE ma_lsx=? AND thoi_diem_ket_thuc IS NOT NULL",(m,)).n.iloc[0]))
    return df


def trace_order(ma_lsx):
    """Hồ sơ truy xuất xuôi của một lệnh, gồm 5 nhóm dữ liệu liên quan."""
    if not fetch_one("SELECT 1 ok FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)):
        raise ValueError(f"Không có lệnh {ma_lsx}")
    return {
        "cong_doan": query_df("""SELECT n.id,n.ma_tram,t.ten_tram,n.ma_nv,v.ho_ten,
                               n.thoi_diem_bat_dau,n.thoi_diem_ket_thuc,
                               n.so_luong_dat,n.so_luong_loi,n.ma_lo_vat_tu
                               FROM nhat_ky_cong_doan n
                               JOIN tram t ON t.ma_tram=n.ma_tram
                               LEFT JOIN nhan_vien v ON v.ma_nv=n.ma_nv
                               WHERE n.ma_lsx=? ORDER BY n.id""", (ma_lsx,)),
        "vat_tu": query_df("""SELECT g.ma_lo,l.ma_vat_tu,v.ten_vat_tu,l.ma_ncc,n.ten_ncc,
                            g.so_luong,g.thoi_diem
                            FROM giao_dich_kho g
                            JOIN lo_vat_tu l ON l.ma_lo=g.ma_lo
                            JOIN vat_tu v ON v.ma_vat_tu=l.ma_vat_tu
                            LEFT JOIN nha_cung_cap n ON n.ma_ncc=l.ma_ncc
                            WHERE g.ma_lsx=? ORDER BY g.thoi_diem,g.id""", (ma_lsx,)),
        "kiem_tra": query_df("""SELECT q.id,q.ma_tram,t.ten_tram,q.thoi_diem,q.so_mau,q.so_dat,
                              q.ma_loi,m.ten_loi,q.so_luong_loi,q.ket_luan,q.ma_nv_qc
                              FROM kiem_tra_chat_luong q
                              JOIN tram t ON t.ma_tram=q.ma_tram
                              LEFT JOIN ma_loi m ON m.ma_loi=q.ma_loi
                              WHERE q.ma_lsx=? ORDER BY q.thoi_diem""", (ma_lsx,)),
        "dung_may": query_df("""SELECT d.id,d.ma_tb,t.ten_tb,d.thoi_diem_bat_dau,
                              d.thoi_diem_ket_thuc,d.ma_nguyen_nhan,n.ten,d.ghi_chu
                              FROM dung_may d JOIN thiet_bi t ON t.ma_tb=d.ma_tb
                              LEFT JOIN nguyen_nhan_dung n ON n.ma_nguyen_nhan=d.ma_nguyen_nhan
                              WHERE d.ma_lsx=? ORDER BY d.thoi_diem_bat_dau""", (ma_lsx,)),
        "trang_thai": query_df("""SELECT id,tu_trang_thai,den_trang_thai,thoi_diem
                                 FROM lich_su_trang_thai WHERE ma_lsx=? ORDER BY thoi_diem,id""", (ma_lsx,)),
    }


def trace_lot(ma_lo):
    return query_df("""SELECT g.ma_lo,g.ma_lsx,l.ma_dh,l.ma_san_pham,s.ten_san_pham,d.ma_kh,k.ten_kh,
                    g.so_luong,g.thoi_diem FROM giao_dich_kho g JOIN lenh_san_xuat l ON l.ma_lsx=g.ma_lsx
                    JOIN san_pham s ON s.ma_san_pham=l.ma_san_pham JOIN don_hang d ON d.ma_dh=l.ma_dh
                    JOIN khach_hang k ON k.ma_kh=d.ma_kh WHERE g.ma_lo=? AND g.loai='xuất' ORDER BY g.thoi_diem""",(ma_lo,))
