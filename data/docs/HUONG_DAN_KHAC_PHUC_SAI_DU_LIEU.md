# Khắc phục dữ liệu nền không khớp CSV

## Vì sao dữ liệu hiển thị khác?
MES đọc dữ liệu từ SQLite tại `data/mes.db`. Các tệp trong `data/csv/` chỉ được nạp khi tạo CSDL lần đầu hoặc khi người quản trị chọn **Khởi tạo lại CSDL từ CSV**. Nếu `mes.db` cũ vẫn còn, giao diện tiếp tục hiển thị dữ liệu cũ dù CSV đã là dữ liệu carton CD07.

## Cách đồng bộ an toàn
1. Dừng Streamlit.
2. Sao lưu `data/mes.db` ra một nơi khác, ví dụ `mes_backup_before_reload.db`.
3. Mở MES, chọn vai trò **Quản trị hệ thống**.
4. Nhấn **Khởi tạo lại CSDL từ CSV**.
5. Vào Dữ liệu nền, chọn bảng `san_pham`; kiểm tra SP-001 đến SP-003 là các sản phẩm thùng carton.

**Cảnh báo:** Khởi tạo lại CSDL sẽ xóa toàn bộ dữ liệu giao dịch hiện có (lệnh sản xuất, phân công, nhật ký công đoạn, phiếu QC, dừng máy, giữ kho, QR, phế phẩm và tái gia công). Chỉ thực hiện sau khi sao lưu nếu cần giữ lại.

## Đối chiếu dữ liệu mẫu
- `data/csv/san_pham.csv`: dữ liệu thùng carton CD07.
- `data/mes.db`: không được đóng gói kèm trong bản ZIP sạch; sẽ tự tạo từ CSV khi chạy lần đầu.
