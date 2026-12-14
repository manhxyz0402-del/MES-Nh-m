"""Kiểm thử bổ sung cho giao diện và tiện ích được hoàn thiện thêm."""
import os

from db.database import query_df
from services import equipment as E, execution as X, kpi as K, planning as P


def test_trace_order_contains_five_history_groups(db):
    ma_lsx = P.create_work_order("DH-2611-001", "2026-11-09 08:00:00")
    trace = X.trace_order(ma_lsx)
    assert set(trace) == {"cong_doan", "vat_tu", "kiem_tra", "dung_may", "trang_thai"}
    assert len(trace["trang_thai"]) == 1


def test_maintenance_schedule_and_completion(db):
    code = E.schedule_maintenance("TB-01", "Định kỳ", "2026-12-20", "Bảo trì cụm lô tạo sóng")
    rows = E.maintenance_list()
    assert code in rows.ma_phieu.tolist()
    assert rows.loc[rows.ma_phieu == code, "trang_thai"].iloc[0] == "Chưa thực hiện"
    assert E.complete_maintenance(code, "2026-12-20") is True
    rows = E.maintenance_list()
    assert rows.loc[rows.ma_phieu == code, "trang_thai"].iloc[0] == "Đã thực hiện"


def test_erp_report_exports_order_results_and_consumption(db, tmp_path):
    path = tmp_path / "erp_report.csv"
    result = K.export_erp_report(str(path))
    assert os.path.exists(path)
    assert result == str(path)
    data = query_df("SELECT name FROM sqlite_master WHERE type='table' AND name='lenh_san_xuat'")
    assert not data.empty


def test_kpi_is_safe_when_no_order_has_finished(db):
    values = K.kpi_summary()
    assert values["giao_dung_han"] is None
    assert values["lead_time_trung_binh"] is None


def test_master_data_crud_supports_composite_keys(db):
    from db import database as D
    before = query_df("SELECT dinh_muc FROM bom WHERE ma_san_pham=? AND ma_vat_tu=?", ("SP-001", "VT-001"))
    old_value = float(before.dinh_muc.iloc[0])
    D.update_row("bom", ["ma_san_pham", "ma_vat_tu"], ("SP-001", "VT-001"), {"dinh_muc": old_value + 0.01})
    after = query_df("SELECT dinh_muc FROM bom WHERE ma_san_pham=? AND ma_vat_tu=?", ("SP-001", "VT-001"))
    assert float(after.dinh_muc.iloc[0]) == old_value + 0.01
    D.update_row("bom", ["ma_san_pham", "ma_vat_tu"], ("SP-001", "VT-001"), {"dinh_muc": old_value})


def test_erp_report_has_one_row_per_completed_order_and_material_columns(db, tmp_path):
    from services import execution as X
    ma_lsx = P.create_work_order("DH-2611-001", "2026-11-09 08:00:00")
    plan, _ = P.schedule_orders("EDD", "2026-11-10")
    P.save_schedule(plan[plan.ma_lsx == ma_lsx])
    P.auto_assign(ma_lsx, "CA1", "2026-11-10")
    P.release_order(ma_lsx, "2026-11-09 09:00:00")
    quantity = 60
    cursor = "2026-11-10 06:00:00"
    for station in ["T1", "T2", "T3", "T4", "T5"]:
        log_id = X.start_operation(ma_lsx, station, cursor)
        from datetime import datetime, timedelta
        end = datetime.strptime(cursor, "%Y-%m-%d %H:%M:%S") + timedelta(minutes=60)
        end_text = end.strftime("%Y-%m-%d %H:%M:%S")
        X.finish_operation(log_id, quantity, 0, end_text)
        cursor = end_text
    output = tmp_path / "erp_full.csv"
    K.export_erp_report(str(output))
    import pandas as pd
    report = pd.read_csv(output)
    assert report.shape[0] == 1
    assert report.loc[0, "ma_lsx"] == ma_lsx
    assert "VT-001" in report.columns
    assert float(report.loc[0, "VT-001"]) > 0
