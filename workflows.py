# Danh sách câu hỏi gợi ý dùng để chuẩn bị, không phải quy định của bệnh viện.
extra={
 'service':('Khám dịch vụ','Hỏi quầy về chuyên khoa, thời gian nhận và đơn giá hiện hành.','Xác nhận khoản thanh toán và lấy phiếu đúng loại dịch vụ.','Đến nơi ghi trên phiếu và theo dõi lượt gọi.'),
 'request':('Khám theo yêu cầu','Hỏi bệnh viện có tiếp nhận yêu cầu cụ thể của bạn hay không.','Kiểm tra giờ khám, giá và địa điểm trước khi xác nhận.','Giữ thông tin đặt hẹn để đối chiếu tại quầy.'),
 'health':('Khám sức khỏe','Xác định mục đích và mẫu giấy khám cần dùng.','Liên hệ bệnh viện hỏi gói khám, ảnh và giấy tờ cần chuẩn bị.','Hỏi quầy về các điểm khám và nơi nhận giấy kết quả.'),
 'ultra':('Siêu âm','Kiểm tra loại siêu âm trên phiếu.','Hỏi nhân viên về hướng dẫn chuẩn bị riêng và phòng thực hiện.','Xác nhận nơi nhận kết quả và nơi gặp lại bác sĩ.'),
 'xray':('X-quang','Đối chiếu phiếu chỉ định với nhân viên.','Hỏi số phòng và chờ gọi tại nơi được hướng dẫn.','Xác nhận cách chuyển kết quả về phòng khám.'),
 'ct':('Chụp CT','Hỏi nơi cấp chỉ định về khả năng tiếp nhận và lịch thực hiện.','Xác nhận các yêu cầu chuẩn bị với nhân viên chuyên môn.','Kiểm tra giấy hẹn và nơi nhận kết quả.'),
 'scope':('Nội soi','Kiểm tra tên dịch vụ trên phiếu.','Liên hệ nơi thực hiện để nhận hướng dẫn chuẩn bị và lịch hẹn cụ thể.','Xác nhận địa điểm và cách nhận kết quả.'),
 'results':('Nhận kết quả','Kiểm tra thời gian và nơi trả kết quả trên phiếu hẹn.','Hỏi nhân viên nếu chưa rõ giấy tờ cần xuất trình.','Hỏi kết quả đã được chuyển đến bác sĩ chưa và có cần quay lại phòng khám không.'),
 'pay':('Thanh toán viện phí','Xin bảng kê tại nơi tiếp nhận.','Đối chiếu số tiền và phương thức thanh toán được chấp nhận.','Giữ hóa đơn và kiểm tra còn thủ tục nào cần hoàn tất.'),
 'buy':('Mua thuốc dịch vụ','Đối chiếu đơn với dược sĩ tại nhà thuốc.','Xác nhận giá trước khi thanh toán.','Kiểm tra thuốc được giao và hỏi lại dược sĩ khi chưa rõ.'),
 'admit':('Nhập viện','Mang chỉ định đến điểm tiếp nhận do nhân viên hướng dẫn.','Hỏi về hồ sơ, tạm ứng và khoa tiếp nhận.','Xác nhận điểm đến và người tiếp nhận tại khoa.'),
 'discharge':('Xuất viện','Hỏi điều dưỡng về hồ sơ cần nhận và các khoản cần thanh toán.','Đối chiếu thông tin trên giấy ra viện và nhận các giấy tờ kèm theo.','Hỏi lại bác sĩ về hướng dẫn sau ra viện và lịch tái khám.'),
 'transfer':('Chuyển cơ sở khám','Trao đổi với bác sĩ về phương án chuyển cơ sở.','Hỏi nơi nhận giấy tờ và xác nhận cơ sở tiếp nhận.','Đối chiếu hồ sơ, thời điểm và phương tiện theo hướng dẫn của bệnh viện.'),
 'paper':('Xin giấy tờ y tế','Nêu tên giấy tờ cần xin với quầy tiếp nhận.','Hỏi bộ phận phụ trách, giấy tờ chứng minh và thời hạn giải quyết.','Giữ phiếu hẹn nếu có.'),
 'copy':('Sao lục hồ sơ bệnh án','Liên hệ bệnh viện để hỏi điều kiện và thẩm quyền nhận hồ sơ.','Xác nhận mẫu yêu cầu, giấy tờ cần xuất trình và chi phí.','Chỉ nộp hồ sơ qua kênh được bệnh viện chỉ định.'),
 'visit':('Thăm bệnh','Xác nhận khoa điều trị với thân nhân.','Gọi hỏi khung giờ thăm và quy định của khoa.','Đến bàn trực để được hướng dẫn trước khi vào.'),
 'support':('Công tác xã hội','Nêu nhu cầu hỗ trợ với CSKH.','Hỏi điểm liên hệ công tác xã hội, giờ tiếp nhận và hồ sơ cần chuẩn bị.','Chỉ chia sẻ hồ sơ với người phụ trách qua kênh chính thức.'),
 'feedback':('Góp ý, phản ánh','Ghi lại thời gian, địa điểm và vấn đề cần phản ánh.','Liên hệ CSKH hoặc đường dây nóng trên trang liên hệ bệnh viện.','Hỏi cách theo dõi tiến độ giải quyết.')
}
PATTERNS={'service':'kham dich vu','request':'theo yeu cau','health':'kham suc khoe','ultra':'sieu am','xray':'x quang|xquang','ct':'chup ct','scope':'noi soi','results':'nhan ket qua|tra ket qua','pay':'thanh toan','buy':'mua thuoc','med':'lay thuoc|nhan thuoc','admit':'nhap vien','discharge':'xuat vien|ra vien','transfer':'chuyen tuyen|chuyen co so','copy':'sao luc|sao benh an','paper':'xin giay','visit':'tham benh','support':'cong tac xa hoi','feedback':'gop y|phan anh','lab':'xet nghiem|lay mau','follow':'tai kham'}
