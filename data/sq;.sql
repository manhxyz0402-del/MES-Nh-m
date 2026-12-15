SELECT d.ma_dh, d.ma_san_pham, d.so_luong,
       d.so_luong * q.tong_thoi_gian AS tong_phut_san_xuat
FROM don_hang d
JOIN (
    SELECT ma_san_pham, SUM(thoi_gian_chuan_phut) AS tong_thoi_gian
    FROM quy_trinh
    GROUP BY ma_san_pham
) q ON q.ma_san_pham = d.ma_san_pham
ORDER BY d.ma_dh;