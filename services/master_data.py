"""M1 Dữ liệu nền: kiểm tra tính hợp lệ và tồn kho."""
import pandas as pd

from db.database import query_df



def get_stock():
    """Tồn kho hiện tại của từng vật tư = tổng so_luong_con các lô; đánh dấu dưới mức tối thiểu."""
    df = query_df("""
        SELECT v.ma_vat_tu, v.ten_vat_tu, v.don_vi, v.ton_toi_thieu,
               COALESCE(SUM(l.so_luong_con), 0) AS ton_hien_tai
        FROM vat_tu v
        LEFT JOIN lo_vat_tu l ON l.ma_vat_tu = v.ma_vat_tu
        GROUP BY v.ma_vat_tu
        ORDER BY v.ma_vat_tu""")
    df["duoi_muc_toi_thieu"] = df["ton_hien_tai"] < df["ton_toi_thieu"]
    return df

def get_stock_pandas():
    """Cách tính tồn kho dùng pandas thay vì SQL GROUP BY."""
    import pandas as pd
    vt = query_df("SELECT ma_vat_tu, ten_vat_tu, don_vi, ton_toi_thieu FROM vat_tu")
    lo = query_df("SELECT ma_vat_tu, so_luong_con FROM lo_vat_tu")
    merged = vt.merge(lo, on="ma_vat_tu", how="left")
    ton = merged.groupby("ma_vat_tu", as_index=False)["so_luong_con"].sum()
    ton["so_luong_con"] = ton["so_luong_con"].fillna(0)
    result = vt.merge(ton, on="ma_vat_tu")
    result = result.rename(columns={"so_luong_con": "ton_hien_tai"})
    result["duoi_muc_toi_thieu"] = result["ton_hien_tai"] < result["ton_toi_thieu"]
    return result.sort_values("ma_vat_tu").reset_index(drop=True)

def validate_master_data():
    import pandas as pd
    issues = []
    n_tram = query_df("SELECT COUNT(*) n FROM tram")["n"][0]

    # (1) Quy trình: mỗi sản phẩm phải có đủ số công đoạn
    for r in query_df("""
        SELECT s.ma_san_pham, COUNT(q.thu_tu) n
        FROM san_pham s
        LEFT JOIN quy_trinh q ON q.ma_san_pham = s.ma_san_pham
        GROUP BY s.ma_san_pham""").itertuples():
        if r.n == 0:
            issues.append(("Quy trình", r.ma_san_pham, "Sản phẩm chưa có quy trình công nghệ"))
        elif r.n != n_tram:
            issues.append(("Quy trình", r.ma_san_pham,
                           f"Quy trình có {r.n} công đoạn, dây chuyền có {n_tram} trạm"))

    # (2) BOM: mỗi sản phẩm phải có ít nhất 1 định mức vật tư
    for r in query_df("""
        SELECT s.ma_san_pham FROM san_pham s
        WHERE NOT EXISTS (SELECT 1 FROM bom b WHERE b.ma_san_pham = s.ma_san_pham)
        """).itertuples():
        issues.append(("BOM", r.ma_san_pham, "Sản phẩm chưa có định mức vật tư"))

    # (3) Nhân lực: mỗi trạm phải có người thành thạo mức >= 2
    for r in query_df("""
        SELECT t.ma_tram FROM tram t
        WHERE NOT EXISTS (SELECT 1 FROM ky_nang k
                          WHERE k.ma_tram = t.ma_tram AND k.muc_thanh_thao >= 2)
        """).itertuples():
        issues.append(("Nhân lực", r.ma_tram, "Không có công nhân thành thạo (mức 2 trở lên)"))

    # (4) Tồn kho: dùng lại get_stock
    for r in get_stock().itertuples():
        if r.duoi_muc_toi_thieu:
            issues.append(("Tồn kho", r.ma_vat_tu,
                           f"Tồn {r.ton_hien_tai:g} dưới mức tối thiểu {r.ton_toi_thieu:g}"))

    return pd.DataFrame(issues, columns=["nhom", "doi_tuong", "van_de"])