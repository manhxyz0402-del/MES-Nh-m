"""M2 Kho vật tư: kiểm tra đủ vật tư, giữ chỗ khi phát lệnh, nhả giữ chỗ khi bắt đầu sản xuất.

Luồng:
  release_order  -> check_order + shortage_message (chặn nếu thiếu) -> reserve (ghi giu_vat_tu)
  start_operation (trạm đầu) -> release_reservation (xóa giu_vat_tu) -> xuất kho FIFO thật
"""
from db.database import query_df
from services.common import now_str


def _requirements(ma_lsx, conn):
    """Nhu cầu vật tư của lệnh = định mức x (1 + hao hụt) x số lượng kế hoạch."""
    return conn.execute(
        """SELECT b.ma_vat_tu,
                  ROUND(b.dinh_muc * (1 + COALESCE(b.ty_le_hao_hut_pct, 0) / 100.0)
                        * l.so_luong_ke_hoach, 3) AS can
           FROM lenh_san_xuat l JOIN bom b ON b.ma_san_pham = l.ma_san_pham
           WHERE l.ma_lsx = ?""", (ma_lsx,)).fetchall()


def check_order(ma_lsx):
    """Đối chiếu nhu cầu với tồn khả dụng (tồn kho trừ phần các lệnh KHÁC đã giữ).

    Trả về DataFrame: ma_vat_tu, ten_vat_tu, don_vi, can, ton, da_giu, kha_dung, thieu.
    """
    df = query_df(
        """SELECT b.ma_vat_tu, v.ten_vat_tu, b.don_vi,
                  ROUND(b.dinh_muc * (1 + COALESCE(b.ty_le_hao_hut_pct, 0) / 100.0)
                        * l.so_luong_ke_hoach, 3) AS can,
                  (SELECT COALESCE(SUM(x.so_luong_con), 0) FROM lo_vat_tu x
                    WHERE x.ma_vat_tu = b.ma_vat_tu) AS ton,
                  (SELECT COALESCE(SUM(g.so_luong), 0) FROM giu_vat_tu g
                    WHERE g.ma_vat_tu = b.ma_vat_tu AND g.ma_lsx <> l.ma_lsx) AS da_giu
           FROM lenh_san_xuat l
           JOIN bom b ON b.ma_san_pham = l.ma_san_pham
           JOIN vat_tu v ON v.ma_vat_tu = b.ma_vat_tu
           WHERE l.ma_lsx = ?
           ORDER BY b.ma_vat_tu""", (ma_lsx,))
    df["kha_dung"] = (df["ton"] - df["da_giu"]).clip(lower=0).round(3)
    df["thieu"] = (df["can"] - df["kha_dung"]).clip(lower=0).round(3)
    return df


def shortage_message(check_df):
    """Chuỗi mô tả vật tư thiếu; chuỗi rỗng nếu đủ."""
    if check_df is None or check_df.empty:
        return ""
    short = check_df[check_df["thieu"] > 1e-9]
    if short.empty:
        return ""
    parts = [f"{r.ma_vat_tu} thiếu {r.thieu:g} {r.don_vi} (cần {r.can:g}, khả dụng {r.kha_dung:g})"
             for r in short.itertuples()]
    return "Không đủ vật tư để phát lệnh: " + "; ".join(parts)


def reserve(ma_lsx, conn, ts=None):
    """Giữ vật tư cho lệnh (ghi giu_vat_tu). Chạy trong transaction của người gọi."""
    ts = ts or now_str()
    for r in _requirements(ma_lsx, conn):
        conn.execute(
            "INSERT OR REPLACE INTO giu_vat_tu (ma_lsx, ma_vat_tu, so_luong, thoi_diem)"
            " VALUES (?, ?, ?, ?)", (ma_lsx, r["ma_vat_tu"], r["can"], ts))


def release_reservation(ma_lsx, conn):
    """Nhả phần vật tư đã giữ của lệnh (trước khi xuất kho thật hoặc khi hủy lệnh)."""
    conn.execute("DELETE FROM giu_vat_tu WHERE ma_lsx = ?", (ma_lsx,))


def reserved_for(ma_lsx):
    """Danh sách vật tư đang giữ cho một lệnh."""
    return query_df("SELECT ma_vat_tu, so_luong, thoi_diem FROM giu_vat_tu WHERE ma_lsx = ?"
                    " ORDER BY ma_vat_tu", (ma_lsx,))


def stock_summary():
    """Tồn kho theo vật tư: tồn, đang giữ, khả dụng, tồn tối thiểu, cờ dưới mức tối thiểu."""
    df = query_df(
        """SELECT v.ma_vat_tu, v.ten_vat_tu, v.don_vi, v.ton_toi_thieu,
                  (SELECT COALESCE(SUM(l.so_luong_con), 0) FROM lo_vat_tu l
                    WHERE l.ma_vat_tu = v.ma_vat_tu) AS ton,
                  (SELECT COALESCE(SUM(g.so_luong), 0) FROM giu_vat_tu g
                    WHERE g.ma_vat_tu = v.ma_vat_tu) AS dang_giu
           FROM vat_tu v ORDER BY v.ma_vat_tu""")
    df["kha_dung"] = (df["ton"] - df["dang_giu"]).clip(lower=0).round(3)
    df["duoi_toi_thieu"] = df["kha_dung"] < df["ton_toi_thieu"]
    return df