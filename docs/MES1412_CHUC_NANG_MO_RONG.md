# MES1412 – Hướng dẫn 3 chức năng mở rộng

## 1. Cảnh báo thiếu vật tư và giữ kho

### Nguyên tắc tính tồn

- `ton_hien_tai`: tổng tồn vật lý (`SUM(lo_vat_tu.so_luong_con)`).
- `ton_da_giu_cho_lenh`: lượng đang giữ riêng cho lệnh được chọn, trừ phần đã xuất.
- `ton_da_giu_khac`: lượng đang giữ cho các lệnh khác.
- `ton_kha_dung`: tồn vật lý trừ phần giữ cho lệnh khác; phần đã giữ riêng cho lệnh đang xem vẫn được tính là khả dụng đối với lệnh đó.
- `thieu`: phần nhu cầu BOM còn thiếu so với tồn khả dụng.

### Thao tác

1. Vào **Điều độ**, chọn lệnh đã lập lịch.
2. Kiểm tra bảng nhu cầu vật tư. Nếu có `thieu > 0`, xem mã vật tư cần bổ sung trước khi phát lệnh.
3. Nhấn **Giữ vật tư theo FIFO**. MES phân bổ từ các lô có ngày nhập sớm nhất và không trừ tồn vật lý.
4. Khi phát lệnh, MES tự kiểm tra và giữ bổ sung trong cùng giao dịch phát lệnh nếu chưa giữ trước đó.
5. Khi bắt đầu T1, MES trừ tồn vật lý, ghi giao dịch xuất kho và cập nhật lượng đã xuất trong phiếu giữ.
6. Khi hủy lệnh trước khi xuất, phần giữ còn lại được giải phóng.

### Bảng dữ liệu mới

`giu_kho_vat_tu`: mỗi dòng liên kết lệnh, lô vật tư, số lượng giữ, số lượng đã xuất, trạng thái và dấu thời gian. Trạng thái gồm `Đang giữ`, `Đã xuất`, `Đã giải phóng`.

## 2. QR Code theo dõi lệnh sản xuất

- Mở **Thực thi, WIP → QR Code theo dõi và truy xuất lệnh**.
- Chọn lệnh sản xuất; MES tạo hoặc lấy payload QR đã lưu và hiển thị mã.
- Tải ảnh PNG để in/dán vào phiếu hoặc kiện hàng.
- Dùng máy quét QR USB/Bluetooth cấu hình chế độ bàn phím, hoặc quét bằng điện thoại rồi dán chuỗi vào ô **Quét QR hoặc nhập mã lệnh**.
- Payload có dạng `MES1412|ORDER|<ma_lsx>`. MES xác thực mã lệnh trước khi hiển thị thông tin, lịch sử công đoạn, phế phẩm và phiếu tái gia công.

Ứng dụng hiện dùng máy quét ở chế độ bàn phím/paste; chưa tích hợp quét camera trực tiếp trong trình duyệt. QR chỉ chứa mã nhận diện lệnh, không chứa thông tin bí mật.

### Bảng dữ liệu mới

`qr_lenh_san_xuat`: lưu mỗi mã lệnh và payload QR tương ứng để mã QR ổn định qua các lần mở ứng dụng.

## 3. Quản lý phế phẩm và tái gia công

### Ghi nhận phế phẩm

- Khi người vận hành kết thúc công đoạn với `so_luong_loi > 0`, MES tự tạo bản ghi phế phẩm liên kết với nhật ký công đoạn.
- Trang **Chất lượng** cho phép QC ghi bổ sung lỗi phát hiện riêng; chỉ dùng cho số lượng chưa được tính trong nhật ký công đoạn để tránh ghi trùng.

### Phân loại và tái gia công

1. Trong **Chất lượng → Quản lý phế phẩm và tái gia công**, chọn phế phẩm `Chờ phân loại`.
2. Chọn mã lỗi phù hợp với trạm.
3. Chọn `Loại bỏ` hoặc `Tái gia công`.
4. Khi chọn `Tái gia công`, hệ thống tự tạo phiếu tái gia công với số lượng kế hoạch bằng lượng phế phẩm.
5. Chọn công nhân có kỹ năng tại trạm và bắt đầu phiếu.
6. Khi kết thúc, số lượng đạt + số lượng lỗi phải bằng đúng số lượng kế hoạch của phiếu.

### Luồng trả sản phẩm đã sửa

- Với T1–T4, phiếu tái gia công phải được hoàn tất trước khi trạm tiếp theo bắt đầu. Số lượng thu hồi được cộng vào đầu vào của trạm sau.
- Nếu công đoạn sau đã bắt đầu, MES không cho chuyển phế phẩm cũ sang tái gia công theo luồng chuẩn; cần chọn loại bỏ hoặc xử lý theo quy trình chất lượng riêng để tránh hồi tố sản lượng.
- Với T5, nếu tái gia công thành công sau khi lệnh đã hoàn thành, số lượng thu hồi được cộng lại vào thành phẩm đạt của lệnh.

### Bảng dữ liệu mới

- `phe_pham`: lưu lệnh, trạm, nhật ký nguồn (nếu có), mã lỗi, số lượng, lượng thu hồi, hướng xử lý và trạng thái.
- `tai_gia_cong`: lưu phiếu tái gia công, số lượng kế hoạch/đạt/lỗi, công nhân và thời điểm thực hiện.

## 4. Cập nhật CSDL cũ

Khi ứng dụng mở một `data/mes.db` đã tồn tại, `ui.sidebar()` chạy `db.init_db()`. Lệnh `CREATE TABLE IF NOT EXISTS` sẽ bổ sung bốn bảng mới mà không xóa các bảng giao dịch hiện có. Không cần bấm **Khởi tạo lại CSDL từ CSV** chỉ để thêm chức năng.

> Nút **Khởi tạo lại CSDL từ CSV** vẫn là thao tác reset: nó xóa dữ liệu giao dịch của phiên hiện tại và nạp lại dữ liệu nền. Hãy sao lưu trước khi dùng.

## 5. Kiểm thử

Bộ kiểm thử gốc vẫn được giữ. Các bài kiểm thử mở rộng xác nhận:

- Giữ kho FIFO, thao tác lặp không giữ trùng và một lệnh không thể giữ trùng lượng tồn đã dành cho lệnh khác.
- Hủy lệnh giải phóng phần giữ còn lại; phát lệnh tự giữ kho; bắt đầu T1 tiêu thụ phần đã giữ.
- QR payload ổn định, tạo được PNG và tra cứu được bằng mã lệnh/payload.
- Phế phẩm tự sinh từ nhật ký công đoạn, phân loại, lập phiếu tái gia công, trả lượng thu hồi về công đoạn kế tiếp và cập nhật thành phẩm khi tái gia công tại T5.
- Migration bổ sung bảng mới mà không xóa lệnh hiện có.

Chạy kiểm thử: `python -m pytest -q`.
