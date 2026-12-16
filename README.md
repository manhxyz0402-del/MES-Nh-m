# MES giả định – Xưởng sản xuất thùng carton sóng (CD07)

Dự án thực hành học phần ME6182 – Hệ thống vận hành sản xuất. Ứng dụng sử dụng Python, SQLite, pandas, Streamlit và Plotly, theo kiến trúc 4 lớp trong tài liệu hướng dẫn MES.

## 1. Dây chuyền sản xuất CD07

T1 – Tạo sóng → T2 – In flexo → T3 – Cắt bế → T4 – Dán thùng → T5 – Bó kiện.

Dữ liệu nền có 3 sản phẩm, 5 trạm, 5 thiết bị, danh mục vật tư, BOM, quy trình, SOP, đơn hàng, nhân lực, mã lỗi và nguyên nhân dừng máy. Dữ liệu gốc ở `data/csv/` được lấy từ bộ CD07. Các giá trị có ghi chú giả định trong workbook vẫn cần kiểm chứng trước khi dùng cho vận hành thực tế.

Tại T2 – In flexo, thời gian chuẩn bị 45 phút được tính khi bắt đầu mã sản phẩm đầu tiên hoặc khi đổi mã sản phẩm; hai lô liên tiếp cùng mã sản phẩm không lặp lại thời gian đổi mã.

## 2. Cài đặt trên Windows

Cài Python 3.11 trở lên, mở thư mục dự án bằng VS Code, sau đó chạy trong Terminal:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest -q
streamlit run app.py
```

Mở trình duyệt tại `http://localhost:8501`. Lần chạy đầu, MES tự tạo `data/mes.db` từ 17 tệp CSV dữ liệu nền.

## 3. Các trang chức năng

- **M1 – Dữ liệu nền:** xem, thêm, sửa, xóa dữ liệu nền; CRUD hỗ trợ cả khóa đơn và khóa ghép; kiểm tra quy trình, BOM, nhân lực và tồn kho khả dụng sau giữ kho.
- **M2 – Điều độ:** tạo lệnh, quản lý trạng thái, so sánh FIFO/EDD/SPT, lập lịch flow-shop, biểu đồ Gantt, tính nhu cầu BOM, cảnh báo thiếu vật tư, giữ kho theo FIFO, phân công theo kỹ năng và phát lệnh.
- **M3–M4 – Thực thi, WIP:** xuất vật tư theo FIFO từ các lô đã giữ, ghi bắt đầu/kết thúc công đoạn, giám sát WIP, tạo/tải QR Code, tra cứu QR, mô phỏng và truy xuất xuôi/ngược.
- **M5 – Chất lượng:** ghi phiếu QC, biểu đồ Pareto có đường tích lũy 80%, tỷ lệ lỗi theo trạm, cảnh báo ngưỡng 5%, quản lý phế phẩm, phân loại loại bỏ/tái gia công và theo dõi lượng thu hồi.
- **M6 – Thiết bị, OEE:** ghi sự cố dừng máy, lập và hoàn thành phiếu bảo trì, tổng hợp dừng máy, tính A–P–Q–OEE.
- **M7 – Dashboard:** KPI, lệnh theo trạng thái, tỷ lệ lỗi theo trạm, OEE, kết quả từng lệnh và báo cáo ERP gồm lượng tiêu hao theo từng mã vật tư.

## 4. Phân quyền

Theo Bảng 6.13 của tài liệu hướng dẫn: Quản trị hệ thống chỉ vào Dữ liệu nền; Kế hoạch viên vào Điều độ; Tổ trưởng ca vào Điều độ, Thực thi/WIP và Thiết bị/OEE; Công nhân vận hành vào Thực thi/WIP; Nhân viên QC vào Chất lượng; Quản đốc xem được tất cả. Vai trò mặc định được đặt là **Quản đốc** để thuận tiện kiểm tra cả sáu trang. Đổi vai trò ở thanh bên để thử phân quyền chuyên môn; khi đang ở vai trò khác, dùng nút **Chuyển nhanh sang Quản đốc** để quay lại chế độ xem toàn bộ.

## 5. Kiểm thử

```powershell
pytest -q
```

Bộ kiểm thử gốc `KT-01…KT-11` và các kiểm thử mở rộng (29 ca tổng cộng tại bản đóng gói này) được lưu trong `tests/`. Môi trường đóng gói không chứa cơ sở dữ liệu giao dịch đang chạy; CSDL được tạo tại máy người dùng khi mở ứng dụng lần đầu.

## 6. Cấu trúc dự án

| Thư mục/tệp | Trách nhiệm |
|---|---|
| `app.py`, `pages/`, `ui.py` | Trang chủ, 6 trang giao diện và phân quyền |
| `services/` | Logic nghiệp vụ M1–M7 |
| `db/schema.sql`, `db/database.py` | 29 bảng SQLite và lớp truy cập dữ liệu |
| `data/csv/` | 17 bảng dữ liệu nền CD07 |
| `simulator/` | Mô phỏng sự kiện sản xuất tại 5 trạm |
| `tests/` | 11 kiểm thử gốc và 18 kiểm thử mở rộng |
| `docs/` | Tài liệu hướng dẫn, workbook CD07 và ghi chú triển khai |

Xem `docs/HUONG_DAN_CHAY_VA_PHAN_QUYEN.md` để biết hướng dẫn thao tác từng phân hệ.


## 7. Dữ liệu cập nhật ngày 14/12/2026

Đã nhập ghi chú nguồn từ `docs/dinh_muc_vat_tu.docx` và `docs/quy_trinh_cong_doan.docx` vào các cột `nguon_tham_khao` của BOM, quy trình và vật tư. Các định mức/thời gian vẫn được đánh dấu là giả định theo chính tài liệu nguồn. Xem `docs/DOI_CHIEU_DU_LIEU_MOI.md` để biết chi tiết và cảnh báo VT-004 cần nhóm xác nhận.


## Chức năng mở rộng MES1412

- **Giữ kho vật tư:** kiểm tra khả dụng sau khi trừ lượng đang giữ cho các lệnh khác; giữ theo FIFO, tự giải phóng khi hủy lệnh và tiêu thụ phần đã giữ khi bắt đầu T1. Lượng giữ không làm giảm tồn vật lý trước khi xuất.
- **QR Code lệnh:** tạo/tải QR PNG với payload `MES1412|ORDER|<ma_lsx>`. Có thể dùng máy quét QR USB/Bluetooth ở chế độ bàn phím hoặc dán chuỗi đã quét vào trang Thực thi, WIP.
- **Phế phẩm và tái gia công:** số lỗi ghi ở cuối công đoạn tự sinh bản ghi phế phẩm; trang Chất lượng cho phép phân loại loại bỏ/tái gia công, lập phiếu, bắt đầu và kết thúc tái gia công, theo dõi số lượng thu hồi. Với T1–T4, tái gia công phải hoàn thành trước khi chạy trạm tiếp theo để cộng số lượng thu hồi vào đầu vào.

### Migration CSDL

Khi mở ứng dụng với `data/mes.db` cũ, thanh điều hướng chạy `db.init_db()` để bổ sung các bảng `giu_kho_vat_tu`, `qr_lenh_san_xuat`, `phe_pham`, `tai_gia_cong` bằng `CREATE TABLE IF NOT EXISTS`. Migration này không xóa các bảng giao dịch hiện có.


> **Lưu ý CSDL:** Bản ZIP sạch không kèm `data/mes.db` để tránh dùng nhầm SQLite cũ (ví dụ dữ liệu trục bậc). Khi chạy lần đầu, ứng dụng tự tạo CSDL từ các CSV CD07 trong `data/csv/`. Nếu dùng thư mục cũ, sao lưu và khởi tạo lại CSDL từ CSV theo `docs/HUONG_DAN_KHAC_PHUC_SAI_DU_LIEU.md`.
