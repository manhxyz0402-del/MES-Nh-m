# Hướng dẫn chạy và sử dụng MES CD07

## 1. Cài đặt và mở phần mềm

1. Giải nén gói `MES_CD07_Thung_carton_song_hoan_chinh.zip`.
2. Mở thư mục `MES_CD07_Thung_carton_song` bằng VS Code.
3. Mở Terminal tại thư mục gốc và chạy:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest -q
streamlit run app.py
```

4. Mở địa chỉ `http://localhost:8501` trên trình duyệt.
5. Ở thanh bên trái, chọn vai trò đăng nhập.

Lần khởi chạy mới, vai trò mặc định là **Quản đốc** để có thể kiểm tra toàn bộ các phân hệ.
Nếu phiên Streamlit đang giữ vai trò cũ, hãy đổi trực tiếp trong ô “Vai trò đăng nhập”.

## 2. Phân quyền đúng theo tài liệu thực hành

| Vai trò | Trang được phép truy cập |
|---|---|
| Quản trị hệ thống | Dữ liệu nền |
| Kế hoạch viên | Điều độ |
| Tổ trưởng ca | Điều độ; Thực thi, WIP; Thiết bị, OEE |
| Công nhân vận hành | Thực thi, WIP |
| Nhân viên QC | Chất lượng |
| Quản đốc | Tất cả các trang |

Vì vậy, nếu đang chọn **Quản trị hệ thống** rồi bấm **Điều độ**, trang sẽ thông báo không đủ quyền. Đây là hoạt động đúng theo bảng phân quyền; chọn **Quản đốc** để xem tất cả trang, hoặc chọn đúng vai trò chuyên môn để thử phân quyền.

## 3. Trình tự chạy thử luồng MES

1. **Dữ liệu nền:** kiểm tra sản phẩm, BOM, quy trình, nhân lực, danh mục vật tư và tồn kho.
2. **Điều độ:** tạo lệnh từ đơn hàng mới, so sánh FIFO/EDD/SPT, lập lịch, phân công công nhân theo kỹ năng và phát lệnh.
3. **Thực thi, WIP:** chạy mô phỏng hoặc ghi nhận bắt đầu/kết thúc từng công đoạn; theo dõi WIP và truy xuất theo lệnh/lô vật tư.
4. **Chất lượng:** ghi phiếu QC, theo dõi Pareto mã lỗi, tỷ lệ lỗi theo trạm và cảnh báo ngưỡng 5%.
5. **Thiết bị, OEE:** ghi sự cố dừng máy, lập/đóng phiếu bảo trì, xem A–P–Q–OEE và thời gian dừng.
6. **Dashboard:** xem KPI, trạng thái lệnh, tỷ lệ lỗi, OEE, kết quả từng lệnh và xuất báo cáo tiêu hao vật tư dạng CSV cho ERP.

## 4. Khôi phục dữ liệu mẫu

Chọn vai trò **Quản trị hệ thống**, bấm **Khởi tạo lại CSDL từ CSV** ở thanh bên. Thao tác này xóa dữ liệu giao dịch hiện tại và nạp lại dữ liệu nền CD07 từ `data/csv/`. Chỉ dùng khi muốn bắt đầu lại phiên thực hành.

## 5. Kiểm thử

Chạy `pytest -q` tại thư mục gốc. Bộ kiểm thử gốc KT-01…KT-11 được giữ nguyên; các kiểm thử mở rộng kiểm tra truy xuất 5 nhóm dữ liệu, phiếu bảo trì, KPI và CRUD theo khóa ghép.


**Mẹo:** Vai trò mặc định là Quản đốc. Khi đã chọn vai trò chuyên môn, nhấn **Chuyển nhanh sang Quản đốc** trên thanh bên để mở lại toàn bộ sáu trang.


## 6. Chức năng mở rộng MES1412

### 6.1. Cảnh báo thiếu vật tư và giữ kho

- Trong **Điều độ → Phân công và phát lệnh**, chọn lệnh để xem nhu cầu BOM, tồn vật lý, tồn đã giữ cho lệnh, lượng giữ cho lệnh khác và tồn khả dụng.
- Nhấn **Giữ vật tư theo FIFO** để phân bổ lô nhập trước; thao tác giữ kho không trừ tồn vật lý.
- Khi phát lệnh, MES tự giữ bổ sung nếu chưa giữ trước đó. Khi bắt đầu T1, MES xuất vật tư từ các lô đã giữ và ghi giao dịch kho. Khi hủy lệnh, phần giữ còn lại được giải phóng.

### 6.2. QR Code lệnh sản xuất

- Mở **Thực thi, WIP → QR Code theo dõi và truy xuất lệnh**, chọn lệnh và tải ảnh PNG.
- Payload QR có dạng `MES1412|ORDER|<ma_lsx>`. Dùng máy quét QR USB/Bluetooth cấu hình kiểu bàn phím hoặc quét bằng điện thoại rồi dán chuỗi vào ô tra cứu.
- MES kiểm tra mã lệnh và hiển thị thông tin lệnh cùng nhật ký công đoạn.

### 6.3. Phế phẩm và tái gia công

- Khi kết thúc công đoạn với số lượng lỗi lớn hơn 0, MES tự tạo một dòng phế phẩm liên kết nhật ký công đoạn.
- Vào **Chất lượng → Quản lý phế phẩm và tái gia công** để chọn mã lỗi và hướng xử lý **Loại bỏ** hoặc **Tái gia công**. Chọn tái gia công sẽ tự tạo phiếu.
- Nhập công nhân có kỹ năng phù hợp, bắt đầu phiếu và nhập kết quả; tổng đạt + lỗi phải bằng số lượng kế hoạch tái gia công.
- Số lượng đạt sau tái gia công được tính là lượng thu hồi. Đối với T1–T4, MES cộng lượng thu hồi vào đầu vào của trạm kế tiếp; vì vậy phiếu tái gia công phải hoàn tất trước khi trạm sau bắt đầu. Với T5, lượng thu hồi sau khi lệnh hoàn thành được cộng vào thành phẩm đạt.

### 6.4. Cập nhật CSDL cũ

Khi mở ứng dụng với `data/mes.db` đã có, `ui.sidebar()` gọi `db.init_db()` để tạo các bảng mới nếu chưa tồn tại: `giu_kho_vat_tu`, `qr_lenh_san_xuat`, `phe_pham`, `tai_gia_cong`. Việc này không xóa các giao dịch cũ. Chỉ sử dụng nút **Khởi tạo lại CSDL từ CSV** nếu chủ động muốn xóa dữ liệu giao dịch và nạp lại dữ liệu mẫu.
