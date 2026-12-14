# SOP-T1-01 – Tạo sóng carton (DỰ THẢO)

**Trạng thái:** Dự thảo học tập; chưa được nhà máy/QA phê duyệt. Không thay thế hướng dẫn vận hành và an toàn của OEM.

## Mục tiêu
Theo dõi việc tạo tấm carton sóng theo cấu trúc lớp đã được xác nhận trên lệnh sản xuất.

## Đầu vào cần kiểm tra
- Mã lệnh, mã sản phẩm, cấu trúc 3/5 lớp và bản vẽ/đặc tính được duyệt.
- Mã cuộn giấy, định lượng theo COA/TDS, chiều rộng cuộn và tình trạng cuộn.
- Keo sóng đúng mã/TDS, tình trạng pha chế và thông số được người có thẩm quyền duyệt.
- Máy tạo sóng, che chắn, liên động và tình trạng bảo trì theo manual OEM.

## Các bước ghi nhận MES
1. Đối chiếu lệnh và vật tư; quét/ghi mã lô giấy, keo.
2. Ghi thời điểm bắt đầu T1 và người được phân công.
3. Kiểm tra mẫu đầu ca/lô theo control plan đã duyệt: cấu trúc lớp, độ bám dính, độ bục/ECT nếu được yêu cầu.
4. Ghi số lượng đạt/lỗi và mã lỗi; chỉ kết thúc công đoạn sau khi xác nhận sản lượng.
5. Nếu dừng máy, ghi đúng D-01…D-06 và thời điểm bắt đầu/kết thúc.

## Điểm kiểm soát
Không tự đặt giới hạn chấp nhận. Dùng bản vẽ/spec và phương pháp thử được QA phê duyệt; tham khảo ISO 2759, ISO 3037 và ISO 187 theo tài liệu nguồn của dự án.

## An toàn
Thực hiện theo manual OEM, quy trình lockout/tagout và hướng dẫn an toàn tại nhà máy; không thao tác trên trục/lô khi máy đang chuyển động.
