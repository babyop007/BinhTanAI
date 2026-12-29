# Bình Tân AI · V1.0 · Bản chạy thử cục bộ

Ứng dụng minh họa cho Bệnh viện Đa khoa Bình Tân. Chưa được bệnh viện nghiệm thu. Chỉ dùng dữ liệu công khai hoặc dữ liệu giả lập. Không nhập thông tin cá nhân, bệnh án hoặc tài liệu nội bộ thật. Các nút gọi điện và liên kết bên ngoài là kênh thật.

## Mở trên Windows

1. Nếu nhận tệp ZIP, giải nén toàn bộ thư mục trước. Nhấp đúp **MO-BINH-TAN.cmd** trong thư mục BinhTanAI. Giữ cửa sổ máy chủ mở khi sử dụng.
2. Mở `MO-BINH-TAN.cmd` để tìm phiên có Rattle tự chặn. Trình mở lần lượt kiểm tra các cổng 8765 đến 8768 trên máy. Dùng địa chỉ hiện trong cửa sổ máy chủ. Chọn **Mô hình 3D** hoặc mở `/?view=map` trên cùng cổng.
3. Thử “Khoa Nhi ở đâu?”, chọn “Khám Nhi ngoại trú” rồi hỏi tiếp “Đặt lịch”. Thử “Khám BHYT cần giấy tờ gì?” và đánh dấu các bước.
4. Để xem phần dành cho nhân viên, mở **TAI-KHOAN.cmd** trên máy chủ. Mật khẩu ngẫu nhiên của staff (nhân viên) và admin (quản trị) được tạo trong lần khởi động đầu. Chọn Nhân viên trong menu, chọn vai trò, nhập mật khẩu tương ứng. Đăng xuất khi đổi người dùng.
5. Dừng dịch vụ bằng Ctrl+C trong cửa sổ máy chủ. Mở lại bằng tệp ở bước 1.

Bản này dành cho Windows x64. Máy hiện tại dùng Python 3.12. Trên máy mới, tạo môi trường Python riêng, cài bằng `python -m pip install -r requirements.txt` rồi chạy `python -X utf8 run.py`. Giao diện đã biên dịch, chỉ khi sửa React mới cần `npm ci` và `npm run build`.

## Các tính năng mới trong bản này

### Gửi liên tiếp nhiều câu hỏi

Khi khởi động, máy chủ nạp mô hình tìm kiếm cục bộ và lập chỉ mục tài liệu đã công bố. Người dùng có thể phải chờ thêm vài giây trước khi mở trang lần đầu. Không có câu hỏi nào được gửi đến Gemini trong bước này.

Khi nhiều người hỏi cùng lúc, chatbot gom truy vấn từ điển và ghi thống kê theo nhóm nhỏ trong khoảng 1,5 mili giây. Mỗi lượt có kết quả Rattle riêng. Ứng dụng tra từ điển MongoDB khi cần hiểu thuật ngữ hoặc phân biệt chỉ số cá nhân. Dữ liệu tham khảo công khai được dùng chung tối đa 0,5 giây. Cập nhật tài liệu qua ứng dụng sẽ xóa bản tạm tương ứng ngay trên máy chủ đó. Điểm tìm kiếm được dùng lại tối đa 3 giây cho cùng câu và cùng chỉ mục công khai. Véc-tơ của tối đa 256 đoạn tài liệu công khai được dùng lại khi tiêu đề, từ khóa và nội dung giống hệt nhau. Ứng dụng không lưu câu hỏi hay lịch sử hội thoại trong bộ nhớ đệm này.

Bạn có thể gửi câu tiếp theo ngay khi câu trước đang được tra cứu. Mỗi câu hiện riêng với trạng thái **Đang chờ trả lời** hoặc **Đang tra cứu**. Trợ lý xử lý lần lượt để hiểu câu hỏi nối tiếp. Ví dụ, bạn có thể gửi “CĐHA là gì?” rồi gửi ngay “Ở đâu?”. Những câu có từ khóa cấp cứu được chuyển đến máy chủ ngay.

Nếu mất kết nối hoặc một lượt tra cứu kéo dài quá 25 giây, các lượt sau vẫn tiếp tục. Chọn **Gửi lại** bên dưới câu bị lỗi để thử lại câu đó. Nếu câu có thông tin cá nhân, hãy nhập lại sau khi loại bỏ thông tin này. Chọn **Cuộc trò chuyện mới** để xóa lịch sử trên màn hình và hủy hàng chờ. Tải lại trang cũng xóa cuộc trò chuyện.

Kiểm thử hàng chờ bằng `node --test test_chat_queue.mjs`.

### Các tính năng khác

- [Mở chế độ kiosk](http://127.0.0.1:8765/?kiosk=1) để chỉ xem dữ liệu công khai và tự làm mới sau hai phút không tương tác. Đây chỉ là chế độ giao diện thử, chưa khóa máy Windows hoặc các trang khác. Khi triển khai công cộng cần tài khoản máy tính riêng, chính sách kiosk và kiểm soát máy chủ.
- Trong trò chuyện, thử “Tui đi khám BHYT cần mang gì, ở đâu và mấy giờ?”. Đánh dấu bước đầu rồi hỏi “Bước tiếp theo?”. Trợ lý sử dụng các dấu tích của bạn, không tự kiểm tra tiến độ ở HIS.
- Mở **Tài liệu công khai → Hỏi tài liệu** hoặc **Đối chiếu với tài liệu bằng AI** dưới câu trả lời. Thử “Đặt lịch khám trên YouMed”. MiniLM truy xuất trong phạm vi cho phép. Qwen2.5 1.5B chạy bằng llama.cpp trên CPU, sinh các mã câu để ứng dụng hiển thị nguyên văn đoạn nguồn. Đoạn trích có thể thiếu ngữ cảnh. Không dùng kết quả làm kết luận y khoa. Có thể bật tắt Qwen tại Quản trị. Lần chạy có thể mất vài chục giây. Dữ liệu đầu vào tạm được ghi trên máy và xóa sau khi suy luận.
- Trong **Đặt lịch khám**, chọn ngày dự kiến rồi mở **Nhắc lịch cá nhân** để tải tệp ICS theo giờ Việt Nam. Nhập tệp vào ứng dụng lịch. Tệp này không phải phiếu hẹn. Thông báo do ứng dụng lịch của bạn quản lý.
- Trong **Mô hình 3D**, chọn hai điểm, đổi chiều, đọc lộ trình và chọn lầu. Mở mục QR để lưu và in QR theo điểm xuất phát. Có thể đọc mã từ ảnh hoặc camera nếu trình duyệt cho phép. Mã chỉ có ý nghĩa trong đúng sơ đồ nguồn. Chế độ xe lăn có minh họa đi thang máy. Kiểm tra nhãn mô phỏng trước khi sử dụng.
- Quản trị viên có thể tải mẫu JSON trong mục sơ đồ, sửa và nhập lại. Mỗi điểm cần id duy nhất, label, tọa độ x, z tính bằng mét và floor, với 0 là trệt. Đoạn nối khai báo a, b, kind (walk, ramp, lift, stairs), meters và tùy chọn hint, reverseHint. Dữ liệu nhập hiển thị thử dạng mạng 3D trong phiên quản trị, không tự thay sơ đồ ngoài.
- Mục **Lịch và dịch vụ** cho phép lọc theo ngày và khoa. Trong quản trị, tải khung CSV, điền dữ liệu được phép công khai, kiểm tra rồi duyệt bảng. Lịch chỉ có hiệu lực trong ngày khai báo. Mỗi lần duyệt thay cả bảng ở máy này. Sao lưu trước khi thay đổi. Chưa có thông tin được nhập thì ứng dụng dẫn tới [công khai giá của bệnh viện](https://bvbinhtan.vn/danh-muc/15) hoặc kênh đặt khám. Không suy ra số chỗ trống.
- Để phân quyền, tạo tài khoản tại **Quản trị → Tài khoản và phân quyền theo khoa**. Ghi lại mật khẩu được cấp một lần. Đăng nhập bằng chọn **Tài khoản khoa**. Cấp quyền bằng phần **Phạm vi** của tài liệu. Xem lại phạm vi trước khi duyệt. Chuyển nhóm, khóa hoặc cấp lại mật khẩu sẽ thu hồi phiên. Có thể đổi mật khẩu tại trang Tài liệu khi đã đăng nhập. Tệp first-login.txt chỉ giữ mật khẩu khởi tạo.
- Để sửa hành trình, thêm tài liệu, chọn loại Hành trình tương ứng, mỗi dòng một bước, đặt phạm vi công khai và chọn ngày hết hạn. Khi hết hạn sẽ quay về các bước tham khảo. Xem thống kê theo ngày, 7 ngày, 30 ngày hoặc 365 ngày trong Quản trị.

## Phần người bệnh

- **Trò chuyện** phân loại theo quy tắc tiếng Việt, gợi ý tài liệu đã duyệt theo từ khóa và MiniLM. Câu trả lời hành chính dùng mẫu có kiểm soát. Không tự chẩn đoán, kê đơn hoặc tra hồ sơ. Cảnh báo theo từ khóa có thể bỏ sót tình huống khẩn cấp. Không dùng chatbot để phân loại cấp cứu.
- **Đặt lịch khám** dẫn tới [YouMed](https://youmed.vn/dat-kham/benh-vien/benh-vien-binh-tan) hoặc số đặt tiêm từ [trang liên hệ bệnh viện](https://www.bvbinhtan.vn/lien-he). Chọn ngày ở đây chỉ để chuẩn bị. Dòng “Thử đặt, đổi và hủy lịch giả lập” dùng giờ mẫu trong tab. Không có giao dịch, giữ chỗ, thanh toán, nhắc hẹn hay xác nhận thật trong chatbot.
- **Tìm khoa, phòng** gồm 17 mục, có cả dịch vụ. QR chứa chỉ dẫn bằng văn bản. QR định vị của sơ đồ 3D là loại khác, xem bên dưới. Vị trí Khoa Khám bệnh và Khoa Nhi lấy từ bài viết 2024. Chỉ xem như mốc tham khảo. Những điểm chưa xác minh được hướng dẫn hỏi tại quầy. Không suy ra số phòng từ câu hỏi cũ.
- **Hành trình khám** gồm 25 danh sách chuẩn bị tham khảo, không phải 25 quy trình chính thức. Tiến độ, hội thoại và lịch mẫu giữ trong bộ nhớ trang. Tạo cuộc trò chuyện mới hoặc tải lại trang để xóa.
- **Mô hình 3D** mở khuôn viên dựng từ OpenStreetMap với 28 mục tra cứu, gồm 8 mốc ngoài trời. [Đối chiếu nguồn và phạm vi đo](CAMPUS.md). Nút **Mở tệp khảo sát / bản thử** mở riêng bản thử hai tầng và công cụ nhập sơ đồ cho quản trị viên. Cả hai chế độ dùng Three.js. Nếu thiết bị thiếu WebGL, bạn vẫn xem được các chặng bằng chữ.
- **Giọng nói** tùy thuộc trình duyệt và giọng tiếng Việt đã cài. Trình duyệt có thể dùng dịch vụ bên ngoài. Chỉ bật khi chấp nhận điều này. Không đọc thông tin cá nhân.

## Phần nhân viên và quản trị

- Kho nhân viên có 5 bài tham khảo từ thông tin công khai. Lọc theo chữ hoặc chọn **Tìm theo ý nghĩa**. Mô hình MiniLM ONNX chạy trên CPU khi có các thư viện cần thiết. Không gọi Claude trong khi sử dụng. Nếu mô hình không tải được, ứng dụng dùng từ khóa. Các đề xuất cần người đọc đối chiếu nguồn. Giới hạn tìm theo nghĩa ở 300 tài liệu gần nhất và 1.800 ký tự đầu mỗi tài liệu.
- Tài khoản admin được nhập TXT UTF-8, DOCX, PDF hoặc XLSX. Bảng tính dùng trang đầu, cột A là title, cột B là body. Dưới 6 MB, tối đa 100 mục, mỗi mục 6.000 ký tự. PDF có trang ảnh có thể dùng OCR cục bộ. Phải rà soát lỗi nhận dạng, nhất là dấu tiếng Việt và số phòng. Chỉ nhập tệp tin cậy. Tất cả bản nhập là nháp nội bộ.
- Mở mục, chọn **Phạm vi**, ghi nguồn và hạn dùng rồi chọn **Đã duyệt** và lưu. Nháp, mục lưu trữ hoặc hết hạn sẽ không được truy xuất. Chọn loại cập nhật vị trí để thay thông tin một điểm. Vị trí mới cần hạn dùng và phạm vi công khai. Sau khi hết hạn, trang quay về thông tin tham khảo ban đầu. Sửa bản đã phát hành thành nháp sẽ ẩn bản đó khỏi tra cứu. Lịch sử hiển thị các phiên bản cũ. Trạng thái Lưu trữ giữ lại thông tin, không xóa vật lý.
- Trình quản trị có thống kê, phản hồi, lịch sử thao tác, xuất Excel và in qua trình duyệt. Không lưu nguyên văn câu hỏi trong cơ sở dữ liệu thống kê. Phiên đăng nhập có thời hạn 4 giờ. Có quyền chung và quyền theo nhóm. Việc cấp quyền khoa dùng danh mục khoa và dịch vụ của bản thử. Người có quyền truy cập tài khoản Windows có thể đọc cơ sở dữ liệu, bản sao lưu và tệp khởi tạo. Không dùng trên máy dùng chung có dữ liệu thật.
- Thư mục dữ liệu là %LOCALAPPDATA%\BinhTanAI. Chọn **Sao lưu** để tạo tệp tại đây. Muốn khôi phục, dừng dịch vụ rồi chạy `python backup_restore.py` để liệt kê bản sao, sau đó `python backup_restore.py backup-YYYYMMDD-HHMMSS.sqlite3` với tên thật. Ứng dụng sao lưu trạng thái cũ trước khi khôi phục.

## Giới hạn dữ liệu và phục hồi

Phần thân tài liệu nội bộ và bản ghi lịch sử tài liệu được bảo vệ với Windows DPAPI theo tài khoản Windows. Tên tài liệu, siêu dữ liệu, tệp mật khẩu ban đầu, nháp bảng công khai và bản sao lưu từ phiên bản cũ có thể đọc được trên đĩa. Bản DB nâng cấp chỉ nên phục hồi trên máy và tài khoản gốc. Không chia sẻ thư mục dữ liệu. Bộ ZIP không chứa DB hay mật khẩu. Bản này không đủ điều kiện để xử lý dữ liệu sức khỏe thật.

## Nguồn cần xác nhận trước khi dùng thực tế

- [Khoa Khám bệnh, 03/05/2024](https://www.bvbinhtan.vn/tin-tuc/83/gioi-thieu-khoa-kham-benh-benh-vien-quan-binh-tan)
- [Khoa Nhi, 04/05/2024](https://bvbinhtan.vn/tin-tuc/96/khoa-nhi)
- [Đăng ký BHYT, 06/05/2024](https://bvbinhtan.vn/tin-tuc/99/dang-ky-kham-chua-benh-bang-can-cuoc-cong-dan-gan-chip-nhanh-hon-tien-hon-hai-long-hon)
- [Phòng tiêm chủng, 15/05/2026](https://www.bvbinhtan.vn/tin-tuc/496/gioi-thieu-dich-vu-tiem-chung-tai-benh-vien-da-khoa-binh-tan)

## Kỹ thuật và giới hạn

React, FastAPI, MongoDB và Three.js. Mã chia theo chức năng trong src, catalog.py, workflows.py, router.py, assistant_local.py, knowledge.py, semantic.py, importer.py, ocr_local.py và app.py. Tệp mô hình và giấy phép trong models. Claude Code được dùng trong quá trình phát triển cho định tuyến, nhập tài liệu, xuất lịch iCalendar và tìm đường. Mã được rà soát, chỉnh sửa và kiểm thử cục bộ.

Chạy `python -B -X utf8 -m unittest test_app test_full -v` để kiểm thử với cơ sở dữ liệu tạm. Chạy thêm node test_browser.mjs để thử tạo lịch và tìm đường. 1.000 biến thể được sinh từ 10 ý định, không đo độ chính xác trên câu hỏi của người bệnh thật. Chưa kiểm thử tải nhiều người, vận hành dài hạn hoặc giọng nói thực tế. Phiên bản này chỉ phục vụ thử nghiệm trên một máy.

Chưa có dữ liệu lịch, giá trực tiếp, tài khoản bệnh viện, bản đồ khảo sát, quy trình nội bộ đã ký duyệt, API HIS/LIS/PACS, Zalo, dịch vụ gửi nhắc lịch tự động hay giao dịch YouMed. Đã tích hợp Qwen để chọn trích dẫn, phân quyền tài liệu theo nhóm và bảo vệ nội dung nội bộ bằng Windows DPAPI. Chưa có hạ tầng sản xuất, đồng bộ đa thiết bị, mã hóa toàn bộ cơ sở dữ liệu hoặc nghiệm thu an toàn. Phải giải quyết các điều kiện này trước khi xem xét vận hành bằng dữ liệu thật.

## Cấu hình và kiểm chứng phản hồi

- **Kho tri thức MongoDB**: mặc định `mongodb://127.0.0.1:27017`, DB `binhtan_ai`. Nếu cổng chưa mở, app tự chạy `runtime/mongodb/bin/mongod.exe` với dbpath trong thư mục dữ liệu (`%LOCALAPPDATA%\BinhTanAI\mongo-data`). Đổi bằng biến `BVBT_MONGO_URL`, `BVBT_MONGO_DB`, `BVBT_MONGOD_BIN`.
- **Lược đồ 6 bộ sưu tập** có `$jsonSchema` kiểm tra đủ cột: `kb` (id,title,content,keywords,audience,sourceLabel,sourceHref,sample,updated), `procedures` (id,title,stepsTotal,approved,updated), `edges` (id,from,to,meters,wheelchair,instruction,verified,sample,updated), `events` (occurredAt,day,mode,intent,resolved,latencyMs), `unanswered` (questionHash,day,mode,intent,count,lastAt), `meta` (name,value).
- **Dữ liệu mẫu**: 8 mục tri thức (đều gắn nhãn "Dữ liệu mẫu (chưa được bệnh viện phê duyệt)"), 25 quy trình, 6 tuyến đường mẫu; tự nạp khi khởi động hoặc bấm "Nạp/bù dữ liệu mẫu" trong tab Quản trị.
- **Gemini Decision** dùng `gemini-3.1-flash-lite` mặc định. Ứng dụng đọc `GEMINI_API_KEY` hoặc `GOOGLE_API_KEY` nếu có. Với thiết lập Claude Desk, tệp trống `%LOCALAPPDATA%\BinhTanAI\gemini-claude-desk.enabled` cho phép tài khoản Windows hiện tại đọc khóa DPAPI đang có của Claude Desk. Xóa tệp trống để ngắt liên kết. Không chép khóa vào mã, ảnh hoặc nhật ký. Đổi mô hình bằng `BVBT_GEMINI_MODEL`.
- Với câu hành chính viết tắt hoặc có phủ định, ứng dụng nhận biết các chủ đề giờ tiếp nhận, chi phí, đặt lịch, liên hệ, bảo hiểm và thủ tục khám lần đầu. Gemini chỉ nhận cụm từ và nhãn định sẵn của yêu cầu đang hỏi và chủ đề bị loại. Khi cần chọn tài liệu, Gemini chỉ nhận từ khóa và tên mục hành chính trong danh sách cho phép. Mỗi quyết định được dùng lại tối đa 5 phút cho cùng nhóm chủ đề. Lúc API lỗi, ứng dụng tiếp tục xử lý bằng dữ liệu tại máy. Câu có hai lựa chọn chưa rõ được hỏi lại.
- Khi chỉ đường, có thể nhắn “à nhầm, qua Xét nghiệm nhé”, “đổi điểm đi sang Cổng Tây” hoặc “từ đó tới Nhà thuốc”. Lượt sau chỉ dùng mã điểm trong phiên. Khoảng cách và vị trí phòng trên mô hình vẫn là ước tính.
- **Rattle** đối chiếu ý định, tên khoa, định nghĩa, đoạn trích, tuyến đường và những mẫu thủ tục được hỗ trợ. Nếu sai, ứng dụng dựng lại một lần tại máy từ dữ liệu mới và kiểm tra lại. Nếu hai tài liệu cùng tiêu đề chuẩn hóa, cùng mức ưu tiên có nội dung khác nhau, ứng dụng chặn câu trả lời và đề nghị xác nhận tại quầy. Bản ghi bổ sung của quản trị viên được ưu tiên hơn bản mẫu cùng tiêu đề. Ứng dụng không tự ghi đè tài liệu gốc. Khi chỉ có một nguồn, một lỗi ngay trong nguồn đó vẫn có thể lọt qua.
- Cả hai API chat trả về `rattle.action` với giá trị `pass`, `repair` hoặc `block`. Trường `rattle.factScope` cho biết nhóm dữ liệu đã đối chiếu. Giá trị `none` áp dụng khi chỉ kiểm tra an toàn và cấu trúc, ví dụ câu hỏi làm rõ. Trường `rattle.initialIssues` chỉ có tên lỗi. Quản trị viên có thể kiểm tra một câu hoặc chạy bộ kiểm thử trong mục **Kiểm chứng AI**.
- **Lean 4** kiểm chứng quy tắc lịch hẹn trong `lean/Policy.lean` và 128 tổ hợp quyết định Rattle trong `lean/Evidence.lean`. Tệp thực thi nằm trong `%LOCALAPPDATA%\Programs\BinhTanAI\lean-4.37.1-windows\bin`. Có thể chỉ định `BVBT_LEAN_BIN` hoặc dùng Lean trong PATH. Nếu thiếu Lean hoặc bảng quyết định không hợp lệ, chỉ cho qua câu đạt ngay lần đầu. Mục **Chạy Lean 4** kiểm tra lại ngay. Chứng minh này áp dụng cho logic quyết định. Độ chính xác thực tế phụ thuộc vào nguồn và các phép đối chiếu.

### Đã gộp Codex và Claude thành một bản (mongoDB đầy đủ)

- `/claude-ai` chuyển về giao diện React tại `/`. Địa chỉ hiển thị trong cửa sổ máy chủ.
- Cả `/api/chat` và `/api/claude/chat` dùng `claude_ai.answer_query`. Xem trạng thái tại `/api/claude/verify/status`. Trạng thái `configured` cho biết đã đọc được cấu hình. Xem `lastDecision` để biết lần gọi Gemini gần nhất và `lean.verified` để kiểm tra kết quả Lean.
- **Mọi dữ liệu Codex nằm trong MongoDB `binhtan_ai`** (không còn đọc/ghi SQLite): `users`, `memberships`, `records`, `history`, `codex_events`, `audit`, `preferences` cùng với `kb`, `procedures`, `edges`, `events`, `unanswered`, `meta`. Tự động di chuyển từ `local.sqlite3` một lần (đánh dấu `meta.codex-migrated`), sau đó SQLite chỉ còn là bản sao lưu.
- **Giao diện hợp nhất**: mục "Kiểm chứng AI" (chỉ quản trị) trong thanh điều hướng gồm Rattle, kho tri thức, quy trình, tuyến đường, thống kê 30 ngày, tích hợp/OCR, tự xác nhận lịch, bộ kiểm thử Rattle và Lean 4. Các trang Trò chuyện, Đặt lịch, Hành trình, Mô hình 3D, Lịch và dịch vụ, Tài liệu, Quản trị giữ nguyên và đều dùng MongoDB.
- **Sao lưu**: `/api/backup` ghi `backup-<thời gian>.json` (MongoDB extended JSON) vào thư mục dữ liệu; khôi phục bằng `backup_restore.py`.

## Lớp dữ liệu hướng dẫn khoa, vị trí và chỉ đường (MongoDB)

### Từ nơi đang đứng đến khoa cần tìm

Nhập “Tôi đang đứng ở cổng phía tây, muốn đến Khoa Khám bệnh” hoặc gửi hai tin “Tôi đang ở nhà thuốc” và “Tôi muốn đến khoa Mắt”. Trợ lý dùng vị trí bạn cung cấp. Nếu thiếu một điểm hoặc có nhiều cách hiểu, hãy chọn gợi ý hoặc nhập rõ hơn, chẳng hạn “Khoa Nhi nội trú”. Bấm **Cuộc trò chuyện mới** để xóa ngữ cảnh.

- Trên mô hình, A và B là đầu và cuối đoạn có tọa độ. Xem tên mốc trên đường vì tuyến ngoài sân có thể chưa đến cửa phòng. Đường màu xanh dương chỉ phần sắp đi, màu xanh lá chỉ phần đã đi. Mỗi chặng có hướng dẫn và số mét. Thanh trượt cho phép tua mô phỏng.
- Bấm **Mở rộng 3D** để đổi hai điểm, đảo chiều, nghe chỉ dẫn hoặc chọn **Lối xe lăn**. Bạn cũng có thể mở **Tìm khoa, phòng**, chọn một khoa, bấm **Chỉ đường 3D** rồi chọn điểm xuất phát hoặc quét QR của sơ đồ.
- Mô hình có 8 mốc ngoài trời trên mạng đường OSM và 20 điểm trong nhà. Các vị trí phòng, hành lang, 4 lối vào, thang máy và cầu nối khu E được ước tính để thử nghiệm. Chọn **Theo tuyến** để tự động đổi tầng. Bấm **Trệt**, **Lầu 1**, **Lầu 2** để xem phòng và đổi điểm đến. Đường mô phỏng chưa được đo tại hiện trường.

Hai API trò chuyện và tính tuyến ưu tiên đường xác nhận từ MongoDB với `verified=true` và `sample=false`. Chế độ xe lăn lọc thêm `wheelchair=true`. Khi chưa có tuyến đã xác nhận, có thể xem tuyến mô phỏng theo mặt bằng trong `static/campus-layout.json`. Độ dài trên màn hình gồm cả phần di chuyển thẳng đứng của thang máy. Sơ đồ khảo sát nhập từ tệp chỉ có hiệu lực trong phiên xem riêng. Mã QR của mỗi bản đồ chỉ dùng cho chính bản đồ đó.

Kiểm thử bằng `python -B -X utf8 -m unittest test_wayfinding -v` và `node --test test_trip.mjs`. Bộ kiểm tra API dùng một cơ sở dữ liệu MongoDB thử tách riêng.

### Tra nghĩa ngay trong mục Trò chuyện

| Câu hỏi mẫu | Cách trợ lý trả lời |
| --- | --- |
| BHYT là gì? | Giải thích chữ viết tắt và gợi ý cách hỏi về giấy tờ. |
| Khám BHYT cần giấy tờ gì? | Hiển thị quy trình đăng ký như trước. |
| Phân biệt nội trú và ngoại trú | Giải thích từng hình thức trong cùng một câu trả lời. |
| Giải thích từng từ trong huyết áp | Tách “huyết” và “áp”. |
| ĐTĐ là gì? | Hỏi lại để phân biệt đái tháo đường và điện tâm đồ. |
| ĐTĐ trong tim mạch là gì? | Dùng ngữ cảnh tim mạch để giải thích điện tâm đồ. |
| CĐHA là gì? Sau đó hỏi “Ở đâu?” ở lượt tiếp theo | Giữ thông tin khoa cho lượt tiếp theo. |

Từ điển dùng thử chỉ giải nghĩa trong phạm vi bệnh viện. Người dùng nên giữ dấu tiếng Việt để phân biệt “mẫu” và “máu”. Những cụm chưa có nghĩa phù hợp cần được làm rõ. Từ điển chưa được bệnh viện phê duyệt, không dùng để chẩn đoán, đọc kết quả cá nhân hay quyết định điều trị.

### Quản lý dữ liệu từ điển

Ứng dụng tự nạp 200 mục công khai thuộc 11 nhóm vào `binhtan_ai.terms` khi khởi động. Bộ từ ban đầu gồm 522 cách gọi khác và 79 dạng viết tắt. Mỗi mục có tên chính, nghĩa, nguồn và có thể kèm từ gợi ngữ cảnh, ví dụ, liên kết với khoa, quy trình hoặc nhóm triệu chứng. Chỉ nhập nội dung phù hợp để hiển thị cho mọi người, kể cả khách chưa đăng nhập.

- `term_data.py` chứa bộ từ ban đầu. Mỗi nghĩa dùng một `id` riêng. `claude_store.seed_terms` chỉ thêm mục chưa có. Mốc `terms-v1` trong `meta` tránh nạp lặp.
- `term_lookup.py` tìm theo cụm từ và dấu từ câu gốc. Hai API `/api/chat` và `/api/claude/chat` cùng trả về `intent=definition` khi giải nghĩa hoặc `intent=clarify` khi cần hỏi lại. Các mục được giải thích có `terms` kèm nguồn. Tra từ trực tiếp không cần chạy Gemini.
- Khi chỉnh sửa MongoDB, đặt `enabled=false` để ẩn một nghĩa khỏi từ điển. Thay đổi `definition` có hiệu lực ở lượt tra tiếp theo. Nếu đổi `term`, `aliases` hoặc `abbreviations`, tính lại `keys` bằng `term_data.index_keys(doc)` và lưu cùng lượt. Chỉ đặt `routeAs` khi cần chuyển một cách nói sang câu lệnh sẵn có của trợ lý.
- Một số nguồn đối chiếu gồm [BHXH Việt Nam](https://baohiemxahoi.gov.vn/tintuc/Pages/linh-vuc-bao-hiem-y-te.aspx?CateID=169&ItemID=25285), [Luật Khám bệnh, chữa bệnh, điều 69 và 76–78](https://datafiles.chinhphu.vn/cpp/files/vbpq/2023/01/15-qh.signed.pdf), [WHO Việt Nam](https://www.who.int/vietnam/vi/health-topics/diabetes/diabetes) và [MedlinePlus](https://medlineplus.gov/lab-tests/). Các giải nghĩa do dự án biên soạn có nhãn tham khảo riêng.
- Chạy `python -B -X utf8 -m unittest test_terms -v` để kiểm thử trên MongoDB tạm. Bộ thử dùng câu hỏi giả lập và tự xóa cơ sở dữ liệu riêng sau khi hoàn thành.

### Hướng dẫn đến khoa

Ngoài `kb`, `procedures`, `edges`, chatbot tra trực tiếp 3 collection mới trong MongoDB `binhtan_ai` (nguồn `clinic_layers.py`, seed một lần qua meta `layers-v1`/`layers-v2`):

- `conditions` (34): bệnh/triệu chứng → mức ưu tiên (routine/priority/emergency), khoa tiếp nhận, các bước nên làm, giấy tờ, dấu hiệu cần cấp cứu.
- `departments` (17): khoa → vai trò, vị trí (mẫu), điểm đến, cách đăng ký, giờ (mẫu), giấy tờ, dịch vụ.
- `locations` (19): cổng, quầy tiếp nhận, từng khoa → alias, loại, vị trí, ghi chú.
- `edges` chứa cả đường mẫu để kiểm thử và đường khảo sát do quản trị viên nhập. Mọi cạnh `sample=true` đều bị loại khỏi chức năng chỉ đường.

Khi hỏi triệu chứng hoặc về khoa, chatbot chỉ đính kèm đường đi nếu có đủ đoạn đã duyệt. Yêu cầu chỉ đường dùng `handledBy=atlas`. Câu hỏi danh sách theo lầu dùng `handledBy=directory`. Thông tin vị trí công bố ở `campus_atlas.py` được ghép với tên gọi trong MongoDB. Xem [phạm vi dữ liệu bản đồ](CAMPUS.md).
