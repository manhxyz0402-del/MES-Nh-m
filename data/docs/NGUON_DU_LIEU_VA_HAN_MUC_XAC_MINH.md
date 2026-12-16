# Nguồn dữ liệu và các điểm còn cần xác minh – MES CD07

**Mục đích:** làm rõ bản ghi nào có tài liệu kỹ thuật tham chiếu và bản ghi nào vẫn là dữ liệu mô phỏng. Việc có một URL trong `nguon_tham_khao` **không đồng nghĩa** thông số vận hành của xưởng đã được xác nhận.

## 1. Nguồn kỹ thuật đã tra cứu

| Nhóm dữ liệu | Nguồn | Phần có thể dùng làm căn cứ | Không thể suy ra từ nguồn đó |
|---|---|---|---|
| Giấy kraft 150 g/m² | [Stora Enso – AvantKraft Brown, TDS](https://www.storaenso.com/-/media/documents/download-center/documents/product-specifications/paperboard-materials/avantkraft-brown.pdf) | Tài liệu nhà sản xuất có cấp định lượng 150 g/m² và các phép thử vật liệu giấy. | Không chứng minh xưởng đang mua đúng nhãn hàng, cấp giấy hoặc lô đó; không chứng minh khối lượng giấy/thùng trong BOM. |
| Keo sóng nền tinh bột | [Cargill – Corrugating glue systems](https://www.cargill.com/bioindustrial/paper-and-packaging/corrugating-glues) | Cấu trúc/hệ keo tinh bột sử dụng trong ngành carton sóng. | Không xác nhận công thức, tỷ lệ pha, độ nhớt hoặc lượng keo/thùng của xưởng. |
| Mực flexo gốc nước | [DaiColor – Water-based Flexo Inks](https://www.daicolor.co.jp/english/business/gravure/pdf/Water-based%20Flexo%20Inks.pdf) | Ứng dụng mực flexo gốc nước cho giấy và carton sóng. | Không xác nhận mã mực, màu, định mức hoặc nhà cung cấp thực tế. |
| Dây đai PP | [Signode – PP Strand brochure](https://www.signode.com/Signode/media/Signode/Strapping/ID_8498_PP-Strand_-ENG_MKT_BROC.pdf) | Danh mục kích thước dây PP và ứng dụng bó kiện/carton. | Không xác nhận chiều rộng, độ dày, lực căng và tiêu hao dây đang dùng. |
| Tạo sóng | [Fosber – Products](https://www.fosbergroup.com/en/products/) | Dòng máy corrugator, single facer và giải pháp dây chuyền carton sóng; trang hãng nêu S/LINE 370/420 m/min. | Không xác nhận nhà máy có máy Fosber, cấu hình cụ thể, công suất điện hoặc thời gian chuẩn trên từng sản phẩm. |
| In flexo | [BOBST – FLEXO 160-VISION](https://www.bobst.com/na/en/products/flexo-post-printing/flexo-160-vision) | Máy in flexo cho carton sóng; thông số hãng công bố tối đa 6.500 tờ/giờ tùy vật liệu/cấu hình. | Không xác nhận máy 2 màu tại xưởng hoặc chu kỳ in mỗi thùng của CD07. |
| Cắt bế | [BOBST – EXPERTCUT 1.6  1.6 PR brochure](https://www.bobst.com/content/dam/bobstdam/machinery/corrugated-board/brochures/BUPC_EXPERTCUT%201.6%20I%201.6%20PR_EN_070526.pdf.coredownload.pdf) | Dòng máy bế cho carton sóng. | Không xác nhận model, tốc độ/công suất của thiết bị hiện hữu tại xưởng. |
| Dán thùng | [PTS Vietnam – ZXJ-2800](https://pts-vietnam.com/en/san-pham/semi-automatic-carton-folder-gluer/) | Trang nhà cung cấp nêu model ZXJ-2800, 2,2 kW, 60 tờ/phút, carton 3/5 lớp. | Không xác nhận xưởng mua model này hoặc năng suất ổn định theo sản phẩm/ca. |
| Bó kiện | [MOSCA – SoniXs Inline SP](https://www.mosca.com/en/Produkte/Umreifungsmaschinen/Umreifungsmaschinen/productdetail/sonixs-inline-sp-5947) | Máy đai bó carton; trang hãng nêu dây PP và thông số ứng dụng. | Không xác nhận cấu hình thực tế, số dây/kiện hoặc thời gian bó kiện trong xưởng. |

## 2. Tiêu chuẩn/phương pháp kiểm tra tham chiếu

- [ISO 2759:2014](https://www.iso.org/standard/61488.html): phương pháp xác định độ bục của giấy bìa; ISO cho biết bản này đã được rà soát/xác nhận năm 2025. Đây là **phương pháp thử**, không tự quy định mức đạt 7 kgf/cm² của dự án.
- [ISO 3037:2022](https://www.iso.org/standard/80310.html): phương pháp xác định khả năng chịu nén cạnh (ECT) của tấm carton sóng.
- [ISO 13655:2017](https://www.iso.org/standard/65430.html): đo phổ và tính màu cho hình ảnh in trong ngành đồ họa, có phạm vi ứng dụng flexography. Đây là phương pháp đo, không tự quy định ngưỡng ΔE ≤ 2.
- [ISO 187:2022](https://www.iso.org/standard/80311.html): điều hòa mẫu giấy/bìa trong môi trường chuẩn trước khi thử.
- [ISO 186:2002](https://www.iso.org/standard/34233.html): lấy mẫu đại diện giấy/bìa để đánh giá chất lượng lô; trang ISO ghi bản này đã được xác nhận năm 2023 và đang có bản dự thảo thay thế phát triển.

Các giá trị ngưỡng trong `tieu_chuan_kiem_tra.csv` hiện vẫn là **mục tiêu QC mô phỏng**. Giới hạn chấp nhận phải được QA/QC và khách hàng phê duyệt bằng bản vẽ/spec/đơn hàng; không được trích ngưỡng từ phần mô tả phương pháp thử.

## 3. Dữ liệu nào đã được xử lý trong bản này

1. Đã thêm cột `nguon_tham_khao` vào toàn bộ 17 bảng dữ liệu nền trong CSV và SQLite.
2. Các khách hàng/nhà cung cấp có tên doanh nghiệp thật nhưng chưa có bằng chứng quan hệ đã được đổi thành tên mẫu ẩn danh. Số điện thoại/người liên hệ/lead-time/điểm đánh giá không có chứng từ đã để trống.
3. Nhân sự được giữ dưới dạng mã và tên mô phỏng, không sử dụng tên người thật; giá trị `vai_tro = công nhân` được giữ nguyên cho bộ lọc phân công.
4. Mã chứng chỉ lô mẫu được đổi tiền tố `DEMO-` để không bị hiểu nhầm là chứng chỉ thật.
5. Các model thiết bị trong `thiet_bi.csv` là **catalog candidate** để minh họa công nghệ, không phải khẳng định xưởng đã lắp các model đó. Chu kỳ bảo trì và công suất không có trong tài liệu tham chiếu đã để trống.
6. BOM, thời gian chuẩn, thời gian chuẩn bị, đơn hàng, tồn kho/lô, lịch ca, ngưỡng QC và tần suất lỗi/dừng máy vẫn là tham số mô phỏng nếu chưa có phiếu cân, time study, báo giá, đơn hàng, phiếu kho, bản vẽ hoặc hồ sơ QC thực tế.
7. Đã tạo 5 SOP dạng **DỰ THẢO** trong `docs/sop/`; không phải SOP đã được phê duyệt hoặc hướng dẫn an toàn được nhà sản xuất chứng nhận.

## 4. Hồ sơ nhóm cần thu thập để thay dữ liệu mô phỏng

| Bảng/tệp | Hồ sơ cần có | Cách cập nhật |
|---|---|---|
| `san_pham.csv` | Bản vẽ khách hàng duyệt, kích thước khai triển, định lượng giấy từng lớp, phiếu cân mẫu | Chốt kích thước, khối lượng và mã bản vẽ; dẫn số bản vẽ/ngày duyệt vào `nguon_tham_khao`. |
| `bom.csv` | Bản vẽ bế, định lượng giấy, hệ số sóng, cân nguyên liệu theo lô thử, lượng keo/mực/dây thực tiêu hao | Cân tối thiểu nhiều mẫu; tách hao hụt setup khỏi tiêu hao chuẩn; ghi ngày/biên bản đo. |
| `quy_trinh.csv` | Phiếu bấm giờ từng công đoạn theo mã hàng, máy, ca; số chu kỳ hợp lệ; setup/changeover | Ghi rõ cỡ mẫu, thời gian chuẩn và nguồn phiếu time study; tách thời gian máy chạy và dừng. |
| `thiet_bi.csv` | Ảnh nameplate, model, catalogue/manual, kW, lịch bảo dưỡng OEM | Thay catalog candidate bằng model thực tế; không điền chu kỳ bảo trì nếu chưa có manual/khuyến cáo OEM. |
| `vat_tu.csv`, `lo_vat_tu.csv` | TDS/SDS, báo giá, phiếu nhập kho, COA/COC, số lô và số lượng thực tế | Điền đúng mã hàng/nhà cung cấp/lô; không dùng mã `DEMO-CQ-*` làm chứng từ. |
| `nha_cung_cap.csv`, `khach_hang.csv` | Khảo sát được phép sử dụng, báo giá, hợp đồng/đơn hàng, biên bản liên hệ | Ghi đúng pháp nhân và thông tin được phép lưu; không tự lấy thông tin người liên hệ từ Internet. |
| `nhan_vien.csv`, `ky_nang.csv` | Danh sách nhân sự do đơn vị cho phép, hồ sơ đào tạo/đánh giá kỹ năng | Có thể tiếp tục ẩn danh bằng mã NV; xác minh vai trò, ca và tay nghề từng trạm. Bảo toàn 2 mức 3/trạm theo yêu cầu đề bài. |
| `tieu_chuan_kiem_tra.csv` | Tiêu chuẩn khách hàng, bản vẽ, kế hoạch kiểm soát chất lượng, phương pháp đo | Tách phương pháp đo khỏi giới hạn chấp nhận; phê duyệt ngưỡng/tần suất trước khi sản xuất. |
| `nguyen_nhan_dung.csv` và simulator | Nhật ký downtime thực tế và quy ước phân loại tổn thất OEE | Giữ mã D-01…D-06; hiệu chỉnh xác suất/thời lượng mô phỏng từ dữ liệu đủ đại diện. |

## 5. Quy ước trạng thái nguồn trong CSV

- `THAM CHIẾU...`: có tài liệu/catalog/tiêu chuẩn tham khảo nhưng vẫn cần xác nhận phù hợp với cấu hình nhà máy.
- `CHƯA XÁC MINH...`: dữ liệu mô phỏng hoặc chưa có hồ sơ nguồn nội bộ.
- `DỮ LIỆU MÔ PHỎNG...`: chỉ dùng để chạy demo/kiểm thử, không phải giao dịch thật.

**Không xóa trạng thái cảnh báo này cho đến khi nhóm thay bằng bằng chứng thực tế.** Trang M1 có mục “Kiểm tra nguồn tham khảo” và cho phép tải báo cáo CSV các dòng còn cần xác minh.
