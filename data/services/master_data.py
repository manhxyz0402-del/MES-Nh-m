"""M1 - Dữ liệu nền: tồn kho và kiểm tra tính hợp lệ."""
import pandas as pd
from db.database import query_df


def get_stock():
    """Tồn vật lý, lượng đang giữ cho lệnh và tồn khả dụng thực tế."""
    df = query_df("""
        SELECT v.ma_vat_tu, v.ten_vat_tu, v.don_vi, v.ton_toi_thieu,
               COALESCE(SUM(l.so_luong_con), 0) AS ton_hien_tai,
               COALESCE((SELECT SUM(g.so_luong_giu-g.so_luong_da_xuat)
                         FROM giu_kho_vat_tu g
                         WHERE g.ma_vat_tu=v.ma_vat_tu AND g.trang_thai='Đang giữ'),0) AS ton_da_giu
        FROM vat_tu v LEFT JOIN lo_vat_tu l ON l.ma_vat_tu = v.ma_vat_tu
        GROUP BY v.ma_vat_tu, v.ten_vat_tu, v.don_vi, v.ton_toi_thieu
        ORDER BY v.ma_vat_tu
    """)
    df["ton_kha_dung"] = (df["ton_hien_tai"] - df["ton_da_giu"]).clip(lower=0)
    df["duoi_muc_toi_thieu"] = df["ton_kha_dung"] < df["ton_toi_thieu"]
    return df


def validate_master_data():
    issues = []
    n_tram = int(query_df("SELECT COUNT(*) n FROM tram")["n"].iloc[0])
    for r in query_df("""SELECT s.ma_san_pham, COUNT(q.thu_tu) n
                         FROM san_pham s LEFT JOIN quy_trinh q ON q.ma_san_pham=s.ma_san_pham
                         GROUP BY s.ma_san_pham""").itertuples(index=False):
        if r.n == 0:
            issues.append(("Quy trình", r.ma_san_pham, "Sản phẩm chưa có quy trình công nghệ"))
        elif r.n != n_tram:
            issues.append(("Quy trình", r.ma_san_pham,
                           f"Quy trình có {r.n} công đoạn, dây chuyền có {n_tram} trạm"))
    for r in query_df("""SELECT s.ma_san_pham FROM san_pham s
                         WHERE NOT EXISTS (SELECT 1 FROM bom b WHERE b.ma_san_pham=s.ma_san_pham)""").itertuples(index=False):
        issues.append(("BOM", r.ma_san_pham, "Sản phẩm chưa có định mức vật tư"))
    for r in query_df("""SELECT t.ma_tram FROM tram t WHERE NOT EXISTS
                         (SELECT 1 FROM ky_nang k WHERE k.ma_tram=t.ma_tram AND k.muc_thanh_thao>=2)""").itertuples(index=False):
        issues.append(("Nhân lực", r.ma_tram, "Không có công nhân thành thạo (mức 2 trở lên)"))
    for r in get_stock().itertuples(index=False):
        if r.duoi_muc_toi_thieu:
            issues.append(("Tồn kho", r.ma_vat_tu,
                           f"Tồn {r.ton_hien_tai:g} dưới mức tối thiểu {r.ton_toi_thieu:g}"))
    return pd.DataFrame(issues, columns=["nhom", "doi_tuong", "van_de"])
