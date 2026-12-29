"""Public source registry. Historical rooms are deliberately not destinations."""
BASE="https://www.bvbinhtan.vn/"
CONTACT=BASE+'lien-he'
APPT='https://youmed.vn/dat-kham/benh-vien/benh-vien-binh-tan'
OUT=BASE+'tin-tuc/83/gioi-thieu-khoa-kham-benh-benh-vien-quan-binh-tan'
NHI='https://bvbinhtan.vn/tin-tuc/96/khoa-nhi'
INS='https://bvbinhtan.vn/tin-tuc/99/dang-ky-kham-chua-benh-bang-can-cuoc-cong-dan-gan-chip-nhanh-hon-tien-hon-hai-long-hon'
VAX=BASE+'tin-tuc/496/gioi-thieu-dich-vu-tiem-chung-tai-benh-vien-da-khoa-binh-tan'
ADDR="809 Hương Lộ 2, phường Bình Trị Đông, TP.HCM"
MAP="https://www.google.com/maps/search/?api=1&query=Benh+vien+Da+khoa+Binh+Tan+809+Huong+Lo+2+TPHCM"
CALL=['Gọi CSKH · 028 6679 6256','tel:02866796256']
BOOK=['Mở YouMed để đặt khám',APPT]
VCALL=['Gọi đặt tiêm · 028 3754 1785','tel:02837541785']
DEPTS=dict(general="Khoa Khám bệnh",internal="Nội khoa",surgery="Ngoại tổng hợp",ob="Sản phụ khoa",pedi="Khám Nhi ngoại trú",pediWard="Khoa Nhi nội trú",derm="Da liễu",tcm="Y học cổ truyền",ent="Tai Mũi Họng",eye="Mắt",dental="Răng Hàm Mặt",vaccine="Tiêm chủng",lab="Xét nghiệm",imaging="Chẩn đoán hình ảnh",pharmacy="Nhà thuốc",ortho="Chấn thương chỉnh hình",urology="Ngoại tiết niệu")
def place(d):
    label=DEPTS.get(d,DEPTS['general'])
    where="Cổng 1  →  Tòa A  →  Lầu 1"
    text="Bài giới thiệu Khoa Khám bệnh ngày 03/05/2024 ghi nhận điểm tiếp nhận ngoại trú này. Hãy hỏi bàn hướng dẫn tại cổng để xác nhận vị trí hôm nay. Đến đúng số phòng in trên phiếu khám."
    src=OUT
    if d=='pediWard':
        where='Khu E  →  Lầu 1'
        text='Vị trí Khoa Nhi theo giới thiệu ngày 04/05/2024. Xác nhận với nhân viên trước khi lên khoa. Nếu đến đăng ký khám cho bé, chọn Khám Nhi ngoại trú.'
        src=NHI
    elif d=='pedi':
        text+=' Khoa điều trị Nhi và nơi đăng ký ngoại trú có thể ở hai khu khác nhau.'
    elif d=='vaccine':
        where='Khu A  →  Lầu 1  →  Khu Khám bệnh Dịch vụ'
        text='Theo bài ngày 15/05/2026, phòng tiêm hoạt động thứ Hai đến thứ Sáu, 6h–16h. Gọi xác nhận trước khi đến.'
        src=VAX
    elif d in ['lab','imaging','pharmacy','ortho','urology']:
        where='Cần xác nhận tại quầy'
        text='Chưa có sơ đồ được duyệt cho điểm này. Xem vị trí trên phiếu hoặc nhờ nhân viên tại quầy kiểm tra trước khi di chuyển.'
        src=CONTACT
    elif d=='surgery':
        text+=" Các số phòng được nhắc trong phần hỏi đáp cũ có thể đã thay đổi."
    return dict(id=d,title=label,where=where,description=text,source=src)
STEPS={
 'first':('Khám lần đầu',['Hỏi bàn hướng dẫn về nơi đăng ký khám và giấy tờ cần xuất trình.','Đăng ký chuyên khoa tại nơi tiếp nhận, nhận phiếu và kiểm tra thông tin.','Đến phòng trên phiếu, theo dõi lượt gọi.','Nếu có chỉ định, hỏi vị trí thực hiện và thời điểm quay lại phòng khám.','Xác nhận thủ tục thanh toán, nhận thuốc nếu có và giữ giấy hẹn.']),
 'insurance':('Khám BHYT',['Đến khu đăng ký BHYT. Chuẩn bị căn cước gắn chip hoặc VNeID theo hướng dẫn của bệnh viện.','Nếu chưa tra được thông tin, xuất trình thẻ BHYT và giấy tờ có ảnh để nhân viên kiểm tra.','Xác nhận chuyên khoa và số phòng trên phiếu đăng ký.','Theo dõi số thứ tự và thực hiện hướng dẫn của nhân viên.']),
 'book':('Đặt khám qua YouMed',['Kiểm tra đúng Bệnh viện Đa khoa Bình Tân trên YouMed.','Chọn dịch vụ và khung giờ còn nhận trên hệ thống đặt khám.','Hoàn tất các bước trên YouMed. Kiểm tra trạng thái xác nhận trước khi đi.','Khi tới nơi, đưa phiếu hẹn cho nhân viên để xác nhận phòng khám.']),
 'follow':('Tái khám',['Kiểm tra ngày, giờ và phòng trên giấy hẹn.','Mang giấy hẹn và hồ sơ liên quan đến nơi tiếp nhận.','Xác nhận phòng và số thứ tự hiện tại trước khi đến phòng.']),
 'lab':('Có phiếu chỉ định',['Kiểm tra tên dịch vụ, địa điểm và yêu cầu chuẩn bị trên phiếu.','Hỏi người cấp phiếu về thủ tục và nơi thực hiện nếu thiếu thông tin.','Xác nhận cách nhận kết quả và thời điểm quay lại bác sĩ.']),
 'med':('Nhận thuốc',['Kiểm tra quầy được hướng dẫn trên đơn hoặc phiếu.','Xác nhận đã hoàn tất thủ tục cần thiết tại quầy.','Đối chiếu thông tin trên đơn với dược sĩ và hỏi lại nếu chưa rõ.']),
 'vaccine':('Đăng ký tiêm chủng',['Gọi số đặt tiêm để xác nhận lịch và giấy tờ cần mang.','Xác nhận vị trí phòng tiêm tại Khu Khám bệnh Dịch vụ.','Thực hiện theo hướng dẫn tại điểm tiêm.'])}
from workflows import extra
STEPS.update({k:(v[0],list(v[1:])) for k,v in extra.items()})
GUIDES=[('Tiếp nhận BHYT','Hướng dẫn công khai 06/05/2024. Đối chiếu thông tin BHYT tại khu đăng ký. Nếu không tra được trên căn cước, hướng dẫn xuất trình thẻ BHYT và giấy tờ có ảnh. Xác nhận quy định hiện hành trước khi áp dụng.',INS),('Phân luồng khám Nhi','Xác định mục đích đến khám ngoại trú hay đến khoa điều trị. Kiểm tra phiếu và xác nhận điểm tiếp nhận hiện hành với khoa.','https://bvbinhtan.vn/tin-tuc/96/khoa-nhi'),('Hỗ trợ đặt khám','Hướng dẫn người bệnh tự đăng ký trên YouMed, kiểm tra đúng cơ sở và trạng thái lịch. Không xác nhận thay hệ thống đặt hẹn.',APPT),('Hướng dẫn tiêm chủng','Dùng số đặt lịch tiêm ngừa 028 3754 1785. Đối chiếu giờ tiếp nhận trước khi hướng dẫn người bệnh đến khu khám dịch vụ.',VAX),('Chuyển yêu cầu đến CSKH','Khi chưa có thông tin hoặc vị trí chưa được xác minh, kết nối người bệnh đến chăm sóc khách hàng 028 6679 6256.',CONTACT)]
