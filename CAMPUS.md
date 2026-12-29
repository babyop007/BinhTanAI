# Bản đồ 3D Bệnh viện Đa khoa Bình Tân

Mở **Mô hình 3D** hoặc thêm `?view=map` sau địa chỉ gốc của ứng dụng. Chọn **Theo tuyến** để tự động chuyển tầng theo nhân vật. Chọn **Tổng thể** để xem các tòa nhà và **Trệt**, **Lầu 1**, **Lầu 2** để tạm dừng và xem từng mặt bằng. Bấm tên phòng trong danh sách để đổi đích.

## Bố trí ước tính dùng cho bản thử

Mô hình có 8 mốc ngoài trời và 20 địa điểm trong nhà. Các tuyến có đoạn trong nhà được đánh dấu **Mô phỏng**. Mục đích là minh họa cách tìm đường. Vị trí cửa, hành lang, thang máy, cầu nối và lối xe lăn trong mô hình chưa được đo tại bệnh viện. Khi đến viện cần theo biển hướng dẫn, phiếu khám và nhân viên.

| Tầng mô phỏng | Điểm trong mô hình |
|---|---|
| Trệt | Quầy tiếp nhận, Xét nghiệm, Nhà thuốc, Chẩn đoán hình ảnh |
| Lầu 1 | Khoa Khám bệnh, Nội khoa, Ngoại tổng hợp, Sản phụ khoa, Khám Nhi ngoại trú, Da liễu, Y học cổ truyền, Tai Mũi Họng, Mắt, Răng Hàm Mặt, Tiêm chủng, Chấn thương chỉnh hình, Ngoại tiết niệu, Nhi nội trú |
| Lầu 2 | Tổ Hồ sơ bệnh án, Phòng Tổ chức cán bộ |

Khu E được giả định ở khối phía sau, nối với khối chính bằng cầu ở lầu 1. Mỗi tầng cách nhau 4,1 m. Chiều dài các chặng tính theo tim lối mô phỏng đến cửa, bao gồm chuyển động thẳng đứng của thang máy. Ví dụ từ cổng chính đến Xét nghiệm khoảng 45 m, gồm 8 m đường bản đồ và 37 m lối mô phỏng. Từ cổng chính đến Khoa Khám bệnh khoảng 53 m.

`static/campus-layout.json` quy định vị trí phòng và lối đi dùng chung cho `indoor_routes.py` và mô hình Three.js. `simulation` chứa vị trí giả định của từng điểm. Các thuộc tính `where`, `floor` và `source` giữ thông tin công bố riêng để đối chiếu. Không ghi các vị trí giả định vào mạng đã duyệt.

## Những gì có căn cứ

| Dữ liệu | Thông tin dùng trong ứng dụng | Điều chưa xác nhận |
|---|---|---|
| [Khuôn viên](https://www.openstreetmap.org/way/458857428) và [khối chính](https://www.openstreetmap.org/relation/14479604) | Đường bao 5 công trình, 2 sân trong, 8 đường nội bộ, 2 đường bên ngoài | Tên và chiều cao của từng khối phụ, tình trạng lối đi hôm nay |
| [Ảnh mặt tiền](https://thanhnienviet.vn/benh-vien-da-khoa-binh-tan-doi-ten-giu-vung-hang-i-khang-dinh-cam-ket-vi-suc-khoe-cong-dong-209250828111049655.htm) | Mặt đứng, màu sắc, hướng lối vào, tham khảo cho Cổng 1 | Việc ghép Cổng 1 với nút 8096074104 và sân trước với khu A là suy luận từ ảnh và bản đồ |
| [Khoa Khám bệnh](https://www.bvbinhtan.vn/tin-tuc/83/gioi-thieu-khoa-kham-benh-benh-vien-quan-binh-tan) | Tòa A, lầu 1, Cổng 1. Chín chuyên khoa ngoại trú được gắn với nơi tiếp nhận | Tọa độ quầy tiếp nhận, cửa và số phòng của từng chuyên khoa |
| [Tiêm chủng](https://www.bvbinhtan.vn/tin-tuc/496/gioi-thieu-dich-vu-tiem-chung-tai-benh-vien-da-khoa-binh-tan) | Khu Khám bệnh Dịch vụ, khu A, lầu 1 | Vị trí cửa phòng và đường trong nhà |
| [Khoa Nhi](https://bvbinhtan.vn/tin-tuc/96/khoa-nhi) | Khu E, lầu 1. Tách riêng khỏi nơi đăng ký khám Nhi ngoại trú | Khối nào trên bản đồ là khu E |
| [Tổ Hồ sơ bệnh án](https://www.bvbinhtan.vn/hoi-dap-tra-loi/170) | Tòa chính, lầu 2 | Tọa độ phòng và lối tiếp cận |
| [Phòng Tổ chức cán bộ](https://bvbinhtan.vn/tin-tuc/104/phong-to-chuc-can-bo-ket-noi-ho-tro-vuon-xa) | Khu Hành chính, lầu 2 | Tọa độ khu và phòng |

Chưa có vị trí đủ căn cứ cho quầy tiếp nhận, Xét nghiệm, Chẩn đoán hình ảnh, Nhà thuốc, Chấn thương chỉnh hình và Ngoại tiết niệu. Các số phòng trong trao đổi cũ có thể thay đổi. Không dùng số phòng lịch sử để dẫn đường.

## Cách tính quãng đường

- Tệp `static/campus-osm.json` được chuyển từ [trích xuất OpenStreetMap](https://api.openstreetmap.org/api/0.6/map?bbox=106.6019,10.7630,106.60465,10.7659). © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright). Phần dữ liệu chuyển đổi được cung cấp theo cùng giấy phép. Từng mã đường và phiên bản được lưu trong tệp. Có thể tải trực tiếp dữ liệu này trong bảng hướng dẫn.
- `tools/build_campus.py` dùng tọa độ WGS84, lấy 10.76445° Bắc và 106.60323° Đông làm gốc. Trục x hướng đông, z hướng nam. Một đơn vị ngang ứng với một mét. Chiều cao, khoảng cách giữa các tầng khi tách lớp, bề rộng đường, mặt dựng, cây và kích thước người đi chỉ dùng để minh họa.
- `campus_atlas.py` chỉ nối những nút liền nhau trên cùng đường. Loại [cổng hạn chế tiếp cận](https://www.openstreetmap.org/node/6735777924). Tính đường ngắn nhất theo độ dài các đoạn liên tiếp của tim đường và làm tròn tổng tới mét. Các mốc như sân trước, sân sau và ngã rẽ là tên mô tả để đọc bản đồ.
- Ví dụ từ [cổng phía tây](https://www.openstreetmap.org/node/5769581821) đến [ngã rẽ trước khối chính](https://www.openstreetmap.org/node/5769581836) khoảng 68 m. Đây là ước tính trên đường nội bộ. Không có dữ liệu xác nhận vỉa hè, bậc, độ dốc, lối xe lăn hoặc khoảng cách đến cửa phòng.
- Ưu tiên các đoạn MongoDB đã duyệt có `verified=true` và `sample=false`. Đường xe lăn đã duyệt cần `wheelchair=true`. Nếu chưa có đường đã duyệt đến phòng, hệ thống tìm lối trong mặt bằng mô phỏng. `reason=simulation` và `estimated=true` cho biết độ dài `distance` là ước tính. `outdoorMeters` tính phần theo OpenStreetMap, `modelMeters` tính phần còn lại, trong đó `liftMeters` là di chuyển thẳng đứng. Chế độ xe lăn khi mô phỏng có `wheelchairVerified=false`. Nếu cả hai đầu ở ngoài trời và lối xe lăn chưa xác nhận, ứng dụng báo thiếu dữ liệu.
- A và B trên đường là mốc đầu và cuối. Màu xanh lá biểu thị đoạn đã đi. Đường xanh dương biểu thị đoạn phía trước. Khi đổi tầng, nhân vật đứng trong cabin và bản đồ tự hiện mặt bằng tiếp theo.

## Cập nhật sau khảo sát

Để xác nhận toàn tuyến cần bản vẽ từng tầng có tỷ lệ, tên các khối, vị trí cửa phòng, cổng, hành lang, cầu thang, thang máy, lối hạn chế và chiều dài các chặng đi bộ đã đo. Nên ghi ngày khảo sát, người phụ trách xác nhận, quy ước lầu và khả năng tiếp cận xe lăn. Kiểm tra ít nhất hai mốc định hướng cùng một khoảng cách độc lập trước khi ghép tầng vào hệ tọa độ ngoài trời. Không cần thông tin người bệnh.

Dùng `python -B -X utf8 tools/build_campus.py block.osm` để tái tạo dữ liệu sau khi kiểm tra phiên bản đường và cổng. Kiểm tra lại các mốc trong `campus_atlas.py`, cạnh mặt tiền trong `src/campusBuildings.js` và chạy `npm run build`. Khởi động lại ứng dụng để máy chủ và trình duyệt dùng chung phiên bản bản đồ.
