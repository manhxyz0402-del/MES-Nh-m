"""M2 - Lệnh sản xuất, điều độ flow-shop, phân công và phát lệnh."""
import pandas as pd
from db.database import fetch_one, query_df, transaction
from services.common import due_in_work_minutes, now_str, to_dt, to_str, work_minutes_to_dt

MOI_TAO, DA_LAP_LICH, DA_PHAT_LENH = "Mới tạo", "Đã lập lịch", "Đã phát lệnh"
DANG_SX, TAM_DUNG, HOAN_THANH, DA_DONG, DA_HUY = ("Đang sản xuất", "Tạm dừng", "Hoàn thành", "Đã đóng", "Đã hủy")
TRANSITIONS = {
    MOI_TAO: {DA_LAP_LICH, DA_HUY}, DA_LAP_LICH: {DA_PHAT_LENH, DA_HUY, DA_LAP_LICH},
    DA_PHAT_LENH: {DANG_SX}, DANG_SX: {TAM_DUNG, HOAN_THANH}, TAM_DUNG: {DANG_SX},
    HOAN_THANH: {DA_DONG}, DA_DONG: set(), DA_HUY: set(),
}
RULES = {"FIFO": "Đến trước làm trước (ngày đặt)", "EDD": "Hạn giao sớm nhất trước", "SPT": "Thời gian gia công ngắn nhất trước"}


def can_transition(cur, new): return new in TRANSITIONS.get(cur, set())


def change_status(ma_lsx, new, ts=None, conn=None):
    own = conn is None
    if own:
        with transaction() as c:
            return change_status(ma_lsx, new, ts, c)
    row = conn.execute("SELECT trang_thai FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)).fetchone()
    if row is None: raise ValueError(f"Không có lệnh {ma_lsx}")
    cur = row["trang_thai"]
    if not can_transition(cur, new): raise ValueError(f"Không thể chuyển trạng thái từ '{cur}' sang '{new}'")
    stamp = ts or now_str()
    conn.execute("UPDATE lenh_san_xuat SET trang_thai=? WHERE ma_lsx=?", (new, ma_lsx))
    conn.execute("INSERT INTO lich_su_trang_thai(ma_lsx,tu_trang_thai,den_trang_thai,thoi_diem) VALUES(?,?,?,?)",
                 (ma_lsx, cur, new, stamp))
    if new == DA_HUY:
        conn.execute("""UPDATE giu_kho_vat_tu SET trang_thai='Đã giải phóng', thoi_diem_cap_nhat=?
                        WHERE ma_lsx=? AND trang_thai='Đang giữ'""", (stamp, ma_lsx))
    return new


def new_order_code(day, conn):
    prefix = f"LSX-{to_dt(day):%y%m%d}-"
    n = conn.execute("SELECT COUNT(*) FROM lenh_san_xuat WHERE ma_lsx LIKE ?", (prefix + "%",)).fetchone()[0]
    return f"{prefix}{n+1:02d}"


def create_work_order(ma_dh, ts=None):
    stamp = ts or now_str()
    with transaction() as c:
        order = c.execute("SELECT * FROM don_hang WHERE ma_dh=?", (ma_dh,)).fetchone()
        if order is None: raise ValueError(f"Không tìm thấy đơn hàng {ma_dh}")
        if order["trang_thai"] != "mới": raise ValueError("Đơn hàng đã được lập lệnh hoặc không ở trạng thái mới")
        code = new_order_code(stamp, c)
        c.execute("""INSERT INTO lenh_san_xuat(ma_lsx,ma_dh,ma_san_pham,so_luong_ke_hoach,
                     so_luong_dat,so_luong_loi,trang_thai,ngay_tao) VALUES(?,?,?,?,0,0,?,?)""",
                  (code, ma_dh, order["ma_san_pham"], order["so_luong"], MOI_TAO, stamp))
        c.execute("UPDATE don_hang SET trang_thai='đã lập lệnh' WHERE ma_dh=?", (ma_dh,))
        c.execute("INSERT INTO lich_su_trang_thai(ma_lsx,tu_trang_thai,den_trang_thai,thoi_diem) VALUES(?,?,?,?)",
                  (code, None, MOI_TAO, stamp))
    return code


def get_routing(ma_san_pham):
    return query_df("SELECT * FROM quy_trinh WHERE ma_san_pham=? ORDER BY thu_tu", (ma_san_pham,))


def material_requirements(ma_lsx, conn=None):
    """Nhu cầu BOM, tồn vật lý, lượng đã giữ và tồn khả dụng riêng cho lệnh."""
    order = fetch_one("SELECT ma_san_pham,so_luong_ke_hoach FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,))
    if not order:
        raise ValueError(f"Không có lệnh {ma_lsx}")
    sql = """SELECT b.ma_vat_tu,v.ten_vat_tu,b.don_vi,b.dinh_muc,b.ty_le_hao_hut_pct,
                    COALESCE(SUM(l.so_luong_con),0) AS ton_hien_tai,
                    COALESCE((SELECT SUM(g.so_luong_giu-g.so_luong_da_xuat)
                              FROM giu_kho_vat_tu g WHERE g.ma_vat_tu=b.ma_vat_tu
                                AND g.ma_lsx=? AND g.trang_thai='Đang giữ'),0) AS ton_da_giu_cho_lenh,
                    COALESCE((SELECT SUM(g.so_luong_giu-g.so_luong_da_xuat)
                              FROM giu_kho_vat_tu g WHERE g.ma_vat_tu=b.ma_vat_tu
                                AND g.ma_lsx<>? AND g.trang_thai='Đang giữ'),0) AS ton_da_giu_khac
             FROM bom b JOIN vat_tu v ON v.ma_vat_tu=b.ma_vat_tu
             LEFT JOIN lo_vat_tu l ON l.ma_vat_tu=b.ma_vat_tu
             WHERE b.ma_san_pham=?
             GROUP BY b.ma_vat_tu,v.ten_vat_tu,b.don_vi,b.dinh_muc,b.ty_le_hao_hut_pct
             ORDER BY b.ma_vat_tu"""
    if conn is None:
        df = query_df(sql, (ma_lsx, ma_lsx, order["ma_san_pham"]))
    else:
        import pandas as pd
        df = pd.read_sql_query(sql, conn, params=(ma_lsx, ma_lsx, order["ma_san_pham"]))
    if df.empty:
        raise ValueError("Sản phẩm chưa có định mức BOM")
    df["so_luong_ke_hoach"] = int(order["so_luong_ke_hoach"])
    df["can"] = df["dinh_muc"] * (1 + df["ty_le_hao_hut_pct"] / 100) * df["so_luong_ke_hoach"]
    df["ton_da_giu"] = df["ton_da_giu_cho_lenh"] + df["ton_da_giu_khac"]
    df["ton_kha_dung"] = (df["ton_hien_tai"] - df["ton_da_giu_khac"]).clip(lower=0)
    # Tồn khả dụng cho lệnh bao gồm phần đã giữ riêng cho chính lệnh đó.
    df["ton"] = df["ton_kha_dung"]
    df["can_giu"] = (df["can"] - df["ton_da_giu_cho_lenh"]).clip(lower=0)
    df["thieu"] = (df["can"] - df["ton_kha_dung"]).clip(lower=0).round(3)
    df["du"] = df["thieu"] <= 1e-9
    return df


def reserve_materials(ma_lsx, ts=None, conn=None):
    """Giữ vật tư theo FIFO, không trừ tồn vật lý và không lấy phần đã giữ của lệnh khác."""
    if conn is None:
        with transaction() as c:
            return reserve_materials(ma_lsx, ts, c)
    order = conn.execute("SELECT ma_san_pham,so_luong_ke_hoach,trang_thai FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)).fetchone()
    if not order:
        raise ValueError(f"Không có lệnh {ma_lsx}")
    if order["trang_thai"] not in (MOI_TAO, DA_LAP_LICH, DA_PHAT_LENH, DANG_SX):
        raise ValueError("Không thể giữ vật tư ở trạng thái hiện tại")
    bom = conn.execute("SELECT ma_vat_tu,dinh_muc,ty_le_hao_hut_pct FROM bom WHERE ma_san_pham=? ORDER BY ma_vat_tu", (order["ma_san_pham"],)).fetchall()
    if not bom:
        raise ValueError("Sản phẩm chưa có định mức BOM")
    stamp = ts or now_str()
    allocations = []
    shortages = []
    for item in bom:
        need = float(item["dinh_muc"]) * (1 + float(item["ty_le_hao_hut_pct"] or 0) / 100) * int(order["so_luong_ke_hoach"])
        held = conn.execute("""SELECT COALESCE(SUM(so_luong_giu-so_luong_da_xuat),0)
                               FROM giu_kho_vat_tu WHERE ma_lsx=? AND ma_vat_tu=? AND trang_thai='Đang giữ'""",
                            (ma_lsx, item["ma_vat_tu"])).fetchone()[0]
        remain = max(0.0, need - float(held or 0))
        lots = conn.execute("""SELECT l.ma_lo,l.so_luong_con,
                              l.so_luong_con-COALESCE((SELECT SUM(g.so_luong_giu-g.so_luong_da_xuat)
                                FROM giu_kho_vat_tu g WHERE g.ma_lo=l.ma_lo AND g.trang_thai='Đang giữ'),0) AS kha_dung
                              FROM lo_vat_tu l WHERE l.ma_vat_tu=? AND l.so_luong_con>0
                              ORDER BY l.ngay_nhap,l.ma_lo""", (item["ma_vat_tu"],)).fetchall()
        available = sum(max(0.0, float(x["kha_dung"])) for x in lots)
        if available + 1e-8 < remain:
            shortages.append((item["ma_vat_tu"], remain, available))
            continue
        to_allocate = remain
        for lot in lots:
            take = min(to_allocate, max(0.0, float(lot["kha_dung"])))
            if take > 1e-9:
                allocations.append((item["ma_vat_tu"], lot["ma_lo"], take))
                to_allocate -= take
            if to_allocate <= 1e-8:
                break
    if shortages:
        detail = ", ".join(f"{code} cần giữ {need:.3f}, khả dụng {avail:.3f}" for code, need, avail in shortages)
        raise ValueError("Không đủ vật tư để giữ kho: " + detail)
    for ma_vat_tu, ma_lo, qty in allocations:
        existing = conn.execute("SELECT id,trang_thai FROM giu_kho_vat_tu WHERE ma_lsx=? AND ma_lo=?", (ma_lsx, ma_lo)).fetchone()
        if existing and existing["trang_thai"] == "Đang giữ":
            conn.execute("""UPDATE giu_kho_vat_tu SET so_luong_giu=so_luong_giu+?, thoi_diem_cap_nhat=? WHERE id=?""",
                         (qty, stamp, existing["id"]))
        elif existing and existing["trang_thai"] == "Đã giải phóng":
            conn.execute("""UPDATE giu_kho_vat_tu SET so_luong_giu=?,so_luong_da_xuat=0,trang_thai='Đang giữ',
                           thoi_diem_giu=?,thoi_diem_cap_nhat=? WHERE id=?""", (qty, stamp, stamp, existing["id"]))
        else:
            conn.execute("""INSERT INTO giu_kho_vat_tu(ma_lsx,ma_lo,ma_vat_tu,so_luong_giu,so_luong_da_xuat,
                           trang_thai,thoi_diem_giu,thoi_diem_cap_nhat) VALUES(?,?,?,?,0,'Đang giữ',?,?)""",
                         (ma_lsx, ma_lo, ma_vat_tu, qty, stamp, stamp))
    return pd.DataFrame(conn.execute("""SELECT g.id,g.ma_lsx,g.ma_vat_tu,v.ten_vat_tu,g.ma_lo,
                       g.so_luong_giu,g.so_luong_da_xuat,g.so_luong_giu-g.so_luong_da_xuat AS con_lai,
                       g.trang_thai,g.thoi_diem_giu
                       FROM giu_kho_vat_tu g JOIN vat_tu v ON v.ma_vat_tu=g.ma_vat_tu
                       WHERE g.ma_lsx=? ORDER BY g.ma_vat_tu,g.ma_lo""", (ma_lsx,)).fetchall(),
                       columns=["id","ma_lsx","ma_vat_tu","ten_vat_tu","ma_lo","so_luong_giu","so_luong_da_xuat","con_lai","trang_thai","thoi_diem_giu"])


def release_material_reservations(ma_lsx, ts=None, conn=None):
    """Giải phóng phần vật tư còn giữ khi hủy lệnh."""
    if conn is None:
        with transaction() as c:
            return release_material_reservations(ma_lsx, ts, c)
    stamp = ts or now_str()
    cur = conn.execute("""UPDATE giu_kho_vat_tu SET trang_thai='Đã giải phóng',thoi_diem_cap_nhat=?
                          WHERE ma_lsx=? AND trang_thai='Đang giữ'""", (stamp, ma_lsx))
    return cur.rowcount


def reserved_materials(ma_lsx=None):
    sql = """SELECT g.id,g.ma_lsx,g.ma_vat_tu,v.ten_vat_tu,g.ma_lo,l.ngay_nhap,
              g.so_luong_giu,g.so_luong_da_xuat,g.so_luong_giu-g.so_luong_da_xuat AS con_lai,
              g.trang_thai,g.thoi_diem_giu
              FROM giu_kho_vat_tu g JOIN vat_tu v ON v.ma_vat_tu=g.ma_vat_tu
              JOIN lo_vat_tu l ON l.ma_lo=g.ma_lo"""
    if ma_lsx:
        return query_df(sql + " WHERE g.ma_lsx=? ORDER BY g.ma_vat_tu,l.ngay_nhap,g.ma_lo", (ma_lsx,))
    return query_df(sql + " ORDER BY g.ma_lsx,g.ma_vat_tu,l.ngay_nhap,g.ma_lo")


def _orders_for_schedule(orders=None):
    if orders is None:
        return query_df("SELECT l.*,d.ngay_dat,d.ngay_giao FROM lenh_san_xuat l JOIN don_hang d ON d.ma_dh=l.ma_dh WHERE l.trang_thai IN (?,?)",
                        (MOI_TAO, DA_LAP_LICH))
    if isinstance(orders, pd.DataFrame):
        if orders.empty: return orders.copy()
        if "ngay_giao" not in orders.columns or "ngay_dat" not in orders.columns:
            ids = orders["ma_lsx"].tolist()
            marks = ",".join("?" for _ in ids)
            return query_df(f"SELECT l.*,d.ngay_dat,d.ngay_giao FROM lenh_san_xuat l JOIN don_hang d ON d.ma_dh=l.ma_dh WHERE l.ma_lsx IN ({marks})", tuple(ids))
        return orders.copy()
    raise TypeError("orders phải là DataFrame hoặc None")


def schedule_orders(rule, start_day, orders=None):
    if rule not in RULES: raise ValueError("Quy tắc phải là FIFO, EDD hoặc SPT")
    jobs = _orders_for_schedule(orders)
    if jobs.empty:
        return pd.DataFrame(columns=["ma_lsx","ma_tram","thu_tu","start_min","end_min","bat_dau","ket_thuc"]), pd.DataFrame()
    jobs = jobs.copy()
    route_cache = {p: get_routing(p) for p in jobs.ma_san_pham.unique()}
    jobs["tong_phut"] = jobs.apply(lambda r: float((route_cache[r.ma_san_pham].thoi_gian_chuan_bi_phut.fillna(0) + route_cache[r.ma_san_pham].thoi_gian_chuan_phut * int(r.so_luong_ke_hoach)).sum()), axis=1)
    if rule == "FIFO": jobs = jobs.sort_values(["ngay_dat","ma_lsx"])
    elif rule == "EDD": jobs = jobs.sort_values(["ngay_giao","ma_lsx"])
    else: jobs = jobs.sort_values(["tong_phut","ma_lsx"])
    station_free, plan_rows, summary_rows = {}, [], []
    previous_product = {}  # lưu mã sản phẩm gần nhất tại từng trạm để xử lý đổi mã/lô
    for priority, job in enumerate(jobs.itertuples(index=False), 1):
        prev_end = 0.0
        for r in route_cache[job.ma_san_pham].itertuples(index=False):
            st = max(prev_end, station_free.get(r.ma_tram, 0.0))
            setup = float(r.thoi_gian_chuan_bi_phut or 0)
            # Riêng máy in flexo: 45 phút chuẩn bị khi đổi mã sản phẩm/màu in;
            # nếu hai lô liên tiếp cùng mã thì không lặp lại thời gian đổi màu.
            if r.ma_tram == "T2" and "in flexo" in str(r.ten_cong_doan).lower():
                if previous_product.get(r.ma_tram) == job.ma_san_pham:
                    setup = 0.0
                previous_product[r.ma_tram] = job.ma_san_pham
            duration = setup + int(job.so_luong_ke_hoach) * float(r.thoi_gian_chuan_phut)
            en = st + duration
            station_free[r.ma_tram] = en
            plan_rows.append({"ma_lsx":job.ma_lsx,"ma_dh":job.ma_dh,"ma_san_pham":job.ma_san_pham,
                              "ma_tram":r.ma_tram,"ten_cong_doan":r.ten_cong_doan,"thu_tu":priority,
                              "thu_tu_cong_doan":r.thu_tu,"uu_tien":priority,"start_min":st,"end_min":en,
                              "bat_dau":to_str(work_minutes_to_dt(start_day, st)),
                              "ket_thuc":to_str(work_minutes_to_dt(start_day, en))})
            prev_end = en
        due = due_in_work_minutes(start_day, job.ngay_giao)
        summary_rows.append({"thu_tu":priority,"ma_lsx":job.ma_lsx,"ma_dh":job.ma_dh,"ma_san_pham":job.ma_san_pham,
                             "uu_tien":priority,"hoan_thanh":to_str(work_minutes_to_dt(start_day, prev_end)),
                             "thoi_diem_hoan_thanh":to_str(work_minutes_to_dt(start_day, prev_end)),
                             "han_giao":job.ngay_giao,"hoan_thanh_phut":prev_end,
                             "han_giao_phut":due,"tre_phut":max(0.0,prev_end-due),"tong_phut":job.tong_phut})
    return pd.DataFrame(plan_rows), pd.DataFrame(summary_rows)


def compare_rules(start_day):
    rows=[]
    for rule in ("FIFO","EDD","SPT"):
        plan, summary=schedule_orders(rule,start_day)
        rows.append({"quy_tac":rule,"makespan_phut":float(plan.end_min.max()) if not plan.empty else 0,
                     "tong_tre_phut":float(summary.tre_phut.sum()) if not summary.empty else 0,
                     "so_lenh_tre":int((summary.tre_phut>0).sum()) if not summary.empty else 0})
    return pd.DataFrame(rows)


def save_schedule(plan):
    if plan is None or plan.empty: raise ValueError("Chưa có lịch để lưu")
    with transaction() as c:
        for ma_lsx,g in plan.groupby("ma_lsx"):
            first=g.sort_values("thu_tu_cong_doan").iloc[0]
            c.execute("UPDATE lenh_san_xuat SET uu_tien=?,bat_dau_kh=?,ket_thuc_kh=? WHERE ma_lsx=?",
                      (int(first.get("uu_tien",1)),str(g.bat_dau.min()),str(g.ket_thuc.max()),ma_lsx))
            change_status(ma_lsx,DA_LAP_LICH,conn=c)


def eligible_workers(ma_tram, ma_ca=None):
    sql="""SELECT n.ma_nv,n.ho_ten,n.ma_ca,k.muc_thanh_thao FROM nhan_vien n JOIN ky_nang k ON k.ma_nv=n.ma_nv
           WHERE k.ma_tram=? AND n.vai_tro='công nhân'"""
    params=[ma_tram]
    if ma_ca: sql += " AND n.ma_ca=?"; params.append(ma_ca)
    return query_df(sql+" ORDER BY k.muc_thanh_thao DESC,n.ma_nv",tuple(params))


def assign_worker(ma_lsx,ma_tram,ma_nv,ma_ca,ngay):
    order=fetch_one("SELECT trang_thai FROM lenh_san_xuat WHERE ma_lsx=?",(ma_lsx,))
    if not order: raise ValueError(f"Không có lệnh {ma_lsx}")
    if order["trang_thai"] not in (MOI_TAO,DA_LAP_LICH): raise ValueError("Chỉ phân công khi lệnh chưa phát")
    skill=fetch_one("SELECT 1 ok FROM ky_nang k JOIN nhan_vien n ON n.ma_nv=k.ma_nv WHERE k.ma_nv=? AND k.ma_tram=? AND n.ma_ca=? AND n.vai_tro='công nhân'",(ma_nv,ma_tram,ma_ca))
    if not skill: raise ValueError(f"Nhân viên {ma_nv} không có kỹ năng hoặc không thuộc ca {ma_ca} tại {ma_tram}")
    with transaction() as c:
        c.execute("INSERT OR REPLACE INTO phan_cong(ma_lsx,ma_tram,ma_nv,ma_ca,ngay) VALUES(?,?,?,?,?)",(ma_lsx,ma_tram,ma_nv,ma_ca,str(ngay)[:10]))
    return True


def auto_assign(ma_lsx,ma_ca,ngay):
    order=fetch_one("SELECT ma_san_pham FROM lenh_san_xuat WHERE ma_lsx=?",(ma_lsx,))
    if not order: raise ValueError(f"Không có lệnh {ma_lsx}")
    route=get_routing(order["ma_san_pham"])
    chosen=[]
    for station in route.ma_tram:
        workers=eligible_workers(station,ma_ca)
        if workers.empty: raise ValueError(f"Không có công nhân có kỹ năng tại {station}, ca {ma_ca}")
        chosen.append((station,workers.iloc[0].ma_nv))
    for station,nv in chosen: assign_worker(ma_lsx,station,nv,ma_ca,ngay)
    return pd.DataFrame(chosen,columns=["ma_tram","ma_nv"])


def release_order(ma_lsx, ts=None):
    """Phát lệnh sau khi kiểm tra phân công; tự giữ kho nếu người dùng chưa giữ trước."""
    stamp = ts or now_str()
    with transaction() as c:
        order = c.execute("SELECT * FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)).fetchone()
        if not order:
            raise ValueError(f"Không có lệnh {ma_lsx}")
        if order["trang_thai"] != DA_LAP_LICH:
            raise ValueError("Chỉ phát lệnh đã lập lịch")
        expected = len(get_routing(order["ma_san_pham"]))
        assigned = c.execute("SELECT COUNT(*) FROM phan_cong WHERE ma_lsx=?", (ma_lsx,)).fetchone()[0]
        if assigned < expected:
            raise ValueError(f"Còn {expected-assigned} trạm chưa phân công công nhân")
        # Giữ kho theo FIFO trong cùng giao dịch phát lệnh để tránh giữ kho dở dang.
        reserve_materials(ma_lsx, stamp, c)
        change_status(ma_lsx, DA_PHAT_LENH, stamp, c)
    return True
