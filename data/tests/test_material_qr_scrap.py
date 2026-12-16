"""Kiểm thử tính năng giữ kho, QR Code, phế phẩm và tái gia công."""
import pytest

from db.database import fetch_one, query_df
from services import execution as X, planning as P, quality as Q
from services import qr_tracking as QR

T0 = "2026-11-09 08:00:00"


def scheduled_order(ma_dh="DH-2611-001"):
    ma_lsx = P.create_work_order(ma_dh, T0)
    plan, _ = P.schedule_orders("EDD", "2026-11-10")
    P.save_schedule(plan[plan.ma_lsx == ma_lsx])
    P.auto_assign(ma_lsx, "CA1", "2026-11-10")
    return ma_lsx


def released_order(ma_dh="DH-2611-001"):
    ma_lsx = scheduled_order(ma_dh)
    P.release_order(ma_lsx, T0)
    return ma_lsx


def test_material_reservation_is_fifo_idempotent_and_does_not_reduce_physical_stock(db):
    ma_lsx = scheduled_order()
    before = query_df("SELECT ma_vat_tu,SUM(so_luong_con) stock FROM lo_vat_tu GROUP BY ma_vat_tu")
    first = P.reserve_materials(ma_lsx, T0)
    second = P.reserve_materials(ma_lsx, T0)
    after = query_df("SELECT ma_vat_tu,SUM(so_luong_con) stock FROM lo_vat_tu GROUP BY ma_vat_tu")
    assert not first.empty
    assert len(first) == len(second)
    assert before.equals(after)  # giữ kho không trừ tồn vật lý
    assert set(first.trang_thai) == {"Đang giữ"}
    assert P.reserved_materials(ma_lsx).con_lai.sum() == pytest.approx(first.con_lai.sum())


def test_release_order_automatically_reserves_and_issue_consumes_reservations(db):
    ma_lsx = released_order()
    active = P.reserved_materials(ma_lsx)
    assert not active.empty
    assert set(active.trang_thai) == {"Đang giữ"}

    X.start_operation(ma_lsx, "T1", "2026-11-10 06:00:00")
    movements = query_df("SELECT ma_lo,so_luong FROM giao_dich_kho WHERE ma_lsx=? AND loai='xuất'", (ma_lsx,))
    reservations = P.reserved_materials(ma_lsx)
    assert not movements.empty
    assert set(reservations.trang_thai) == {"Đã xuất"}
    assert reservations.so_luong_da_xuat.sum() == pytest.approx(reservations.so_luong_giu.sum())


def test_cancel_order_releases_active_material_holds(db):
    ma_lsx = scheduled_order()
    P.reserve_materials(ma_lsx, T0)
    P.change_status(ma_lsx, P.DA_HUY, T0)
    rows = P.reserved_materials(ma_lsx)
    assert set(rows.trang_thai) == {"Đã giải phóng"}
    assert rows.con_lai.sum() > 0


def test_reservation_shortage_is_atomic(db):
    ma_lsx = scheduled_order()
    # Làm cạn một loại vật tư để kiểm tra không giữ dở dang các vật tư trước đó.
    query_df("SELECT ma_vat_tu FROM bom WHERE ma_san_pham='SP-001' ORDER BY ma_vat_tu")
    from db.database import transaction
    with transaction() as conn:
        conn.execute("UPDATE lo_vat_tu SET so_luong_con=0 WHERE ma_vat_tu='VT-001'")
    with pytest.raises(ValueError, match="Không đủ vật tư"):
        P.reserve_materials(ma_lsx, T0)
    assert P.reserved_materials(ma_lsx).empty


def test_qr_code_payload_png_and_lookup(db):
    ma_lsx = P.create_work_order("DH-2611-001", T0)
    payload = QR.get_order_qr_payload(ma_lsx)
    assert payload == f"MES1412|ORDER|{ma_lsx}"
    assert QR.get_order_qr_payload(ma_lsx) == payload
    png = QR.generate_order_qr_png(ma_lsx)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert QR.parse_order_qr_payload(payload) == ma_lsx
    assert QR.parse_order_qr_payload(ma_lsx) == ma_lsx
    with pytest.raises(ValueError):
        QR.parse_order_qr_payload("MES1412|ITEM|UNKNOWN")


def test_operation_defect_creates_scrap_and_rework_recovers_quantity(db):
    ma_lsx = released_order()
    log_id = X.start_operation(ma_lsx, "T1", "2026-11-10 06:00:00")
    X.finish_operation(log_id, 59, 1, "2026-11-10 08:00:00")

    scraps = Q.scrap_list(ma_lsx)
    assert len(scraps) == 1
    scrap = scraps.iloc[0]
    assert int(scrap.so_luong) == 1
    assert scrap.huong_xu_ly == "Chờ phân loại"
    assert int(scrap.ma_nhat_ky) == log_id

    ticket_id = Q.classify_scrap(int(scrap.id), None, "Tái gia công", "Có thể sửa mép giấy")
    assert isinstance(ticket_id, int)
    assert Q.rework_list(ma_lsx).iloc[0].trang_thai == "Chờ thực hiện"
    # Không được đẩy bán thành phẩm sang T2 khi T1 còn phế phẩm chưa xử lý.
    with pytest.raises(ValueError, match="Cần hoàn tất phiếu tái gia công"):
        X.start_operation(ma_lsx, "T2", "2026-11-10 08:05:00")

    assigned_worker = fetch_one("SELECT ma_nv FROM phan_cong WHERE ma_lsx=? AND ma_tram='T1'", (ma_lsx,))["ma_nv"]
    Q.start_rework(ticket_id, assigned_worker, "2026-11-10 08:10:00")
    with pytest.raises(ValueError, match="phải bằng"):
        Q.finish_rework(ticket_id, 0, 0, "2026-11-10 08:20:00")
    Q.finish_rework(ticket_id, 1, 0, "2026-11-10 08:20:00")

    final_scrap = Q.scrap_list(ma_lsx).iloc[0]
    assert int(final_scrap.so_luong_thu_hoi) == 1
    assert int(final_scrap.so_luong_phe_pham_con_lai) == 0
    assert final_scrap.trang_thai == "Đã tái gia công"
    assert X.input_quantity(ma_lsx, "T2") == 60  # 59 đạt ở T1 + 1 thu hồi từ tái gia công
    assert X.start_operation(ma_lsx, "T2", "2026-11-10 08:30:00")


def test_manual_scrap_can_be_classified_as_discarded(db):
    ma_lsx = P.create_work_order("DH-2611-001", T0)
    scrap_id = Q.record_scrap(ma_lsx, "T1", 2, ghi_chu="Lỗi phát hiện khi kiểm tra bổ sung")
    assert Q.classify_scrap(scrap_id, None, "Loại bỏ") is True
    row = Q.scrap_list(ma_lsx).iloc[0]
    assert row.huong_xu_ly == "Loại bỏ"
    assert row.trang_thai == "Đã loại bỏ"


def test_rework_at_final_station_updates_completed_order_output(db):
    ma_lsx = released_order()
    timestamps = [
        ("T1", "2026-11-10 06:00:00", "2026-11-10 07:00:00", 60, 0),
        ("T2", "2026-11-10 07:00:00", "2026-11-10 08:00:00", 60, 0),
        ("T3", "2026-11-10 08:00:00", "2026-11-10 09:00:00", 60, 0),
        ("T4", "2026-11-10 09:00:00", "2026-11-10 10:00:00", 60, 0),
        ("T5", "2026-11-10 10:00:00", "2026-11-10 11:00:00", 58, 2),
    ]
    for station, start, end, good, bad in timestamps:
        log_id = X.start_operation(ma_lsx, station, start)
        X.finish_operation(log_id, good, bad, end)
    order = fetch_one("SELECT trang_thai,so_luong_dat,so_luong_loi FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,))
    assert order["trang_thai"] == P.HOAN_THANH
    assert order["so_luong_dat"] == 58 and order["so_luong_loi"] == 2

    scrap = Q.scrap_list(ma_lsx).iloc[0]
    ticket = Q.classify_scrap(int(scrap.id), None, "Tái gia công")
    worker = fetch_one("SELECT ma_nv FROM phan_cong WHERE ma_lsx=? AND ma_tram='T5'", (ma_lsx,))["ma_nv"]
    Q.start_rework(ticket, worker, "2026-11-10 11:10:00")
    Q.finish_rework(ticket, 2, 0, "2026-11-10 11:30:00")
    order = fetch_one("SELECT so_luong_dat,so_luong_loi FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,))
    assert order["so_luong_dat"] == 60 and order["so_luong_loi"] == 0


def test_two_orders_cannot_reserve_the_same_available_stock_twice(db):
    first_order = scheduled_order("DH-2611-001")
    second_order = scheduled_order("DH-2611-002")
    # Chỉ để lại đúng lượng VT-001 cho lệnh đầu tiên.
    need_first = float(P.material_requirements(first_order).set_index("ma_vat_tu").loc["VT-001", "can"])
    from db.database import transaction
    with transaction() as conn:
        conn.execute("UPDATE lo_vat_tu SET so_luong_con=0 WHERE ma_vat_tu='VT-001'")
        lot = conn.execute("SELECT ma_lo FROM lo_vat_tu WHERE ma_vat_tu='VT-001' ORDER BY ngay_nhap,ma_lo LIMIT 1").fetchone()[0]
        conn.execute("UPDATE lo_vat_tu SET so_luong_con=? WHERE ma_lo=?", (need_first, lot))

    P.reserve_materials(first_order, T0)
    with pytest.raises(ValueError, match="Không đủ vật tư"):
        P.reserve_materials(second_order, T0)
    assert P.reserved_materials(first_order).query("ma_vat_tu == 'VT-001'").con_lai.sum() == pytest.approx(need_first)
    assert P.reserved_materials(second_order).empty


def test_existing_database_migration_preserves_orders_and_adds_new_tables(db):
    from db.database import init_db
    ma_lsx = P.create_work_order("DH-2611-001", T0)
    init_db()
    assert fetch_one("SELECT ma_lsx FROM lenh_san_xuat WHERE ma_lsx=?", (ma_lsx,)) is not None
    tables = query_df("SELECT name FROM sqlite_master WHERE type='table'")
    found = set(tables.name)
    assert {"giu_kho_vat_tu", "qr_lenh_san_xuat", "phe_pham", "tai_gia_cong"} <= found


def test_rework_cannot_be_created_after_downstream_station_has_started(db):
    ma_lsx = released_order()
    log1 = X.start_operation(ma_lsx, "T1", "2026-11-10 06:00:00")
    X.finish_operation(log1, 59, 1, "2026-11-10 07:00:00")
    X.start_operation(ma_lsx, "T2", "2026-11-10 07:05:00")
    scrap = Q.scrap_list(ma_lsx).iloc[0]
    with pytest.raises(ValueError, match="công đoạn sau đã bắt đầu"):
        Q.classify_scrap(int(scrap.id), None, "Tái gia công")


def test_full_cd07_kb0_flow_with_reserved_inventory_completes_all_orders(db):
    from db.database import transaction
    from simulator import station_sim as S

    for ma_dh in query_df("SELECT ma_dh FROM don_hang ORDER BY ma_dh").ma_dh:
        P.create_work_order(ma_dh, T0)
    plan, _ = P.schedule_orders("EDD", "2026-11-10")
    P.save_schedule(plan)
    for ma_lsx in query_df("SELECT ma_lsx FROM lenh_san_xuat ORDER BY uu_tien").ma_lsx:
        P.auto_assign(ma_lsx, "CA1", "2026-11-10")
        P.release_order(ma_lsx, T0)
    events = S.simulate_released("2026-11-10 06:00:00", seed=1)
    assert len(events) == 8
    assert query_df("SELECT ma_lsx FROM lenh_san_xuat WHERE trang_thai=?", (P.HOAN_THANH,)).shape[0] == 8
    assert int(query_df("SELECT COUNT(*) n FROM lo_vat_tu WHERE so_luong_con<0").n.iloc[0]) == 0
    assert set(P.reserved_materials().trang_thai) == {"Đã xuất"}
