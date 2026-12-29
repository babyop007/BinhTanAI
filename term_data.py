"""Từ điển công khai dùng thử tại bệnh viện. Một nghĩa riêng cho mỗi id ổn định.

Alias cùng nghĩa được tách khỏi cụm thường đi kèm (cues) và từ chuyển tiếp
vào luồng hội thoại (routeAs). Không suy ra chẩn đoán từ một thuật ngữ.
"""
from __future__ import annotations

from catalog import DEPTS, STEPS
from clinic_layers import fold

LOCAL = ("Bảng từ ngữ Bình Tân AI · tham khảo", "")
LAW = ("Luật Khám bệnh, chữa bệnh 15/2023/QH15",
       "https://datafiles.chinhphu.vn/cpp/files/vbpq/2023/01/15-qh.signed.pdf")
INS = ("Bảo hiểm xã hội Việt Nam", "https://baohiemxahoi.gov.vn/tintuc/Pages/linh-vuc-bao-hiem-y-te.aspx?CateID=169&ItemID=25285")
WHO_DM = ("WHO Việt Nam", "https://www.who.int/vietnam/vi/health-topics/diabetes/diabetes")
MED = "https://medlineplus.gov/"
LAB = "lab-tests/how-to-understand-your-lab-results/"
CBC = "lab-tests/complete-blood-count-cbc/"
MAX_WORDS = 10


def _split(text):
    return [x.strip() for x in text.split("|") if x.strip()]


def index_keys(doc):
    """Chạy lại khi quản trị viên sửa tên, tên gọi khác hoặc viết tắt."""
    keys = {fold(v) for v in [doc["term"], *doc["aliases"], *doc["abbreviations"]]}
    if "" in keys or any(len(key.split()) > MAX_WORDS for key in keys):
        raise ValueError(f'Cụm từ không hợp lệ ở {doc["id"]}')
    return sorted(keys)


def entries():
    rows = []

    def add(uid, term, meaning, aliases="", abbr="", *, cues="", dept="", condition="",
            flow="", route="", example="", source=LOCAL):
        label, href = ("MedlinePlus · NLM", MED + source) if isinstance(source, str) else source
        if dept and dept not in DEPTS or flow and flow not in STEPS:
            raise ValueError(uid)
        doc = dict(id=uid, kind=kind, term=term, definition=meaning, aliases=_split(aliases),
                   abbreviations=_split(abbr), cues=_split(cues), dept=dept, flow=flow,
                   condition="cond-" + condition if condition else "", routeAs=route,
                   example=example, sourceLabel=label, sourceHref=href, sample=True, enabled=True)
        doc["keys"] = index_keys(doc)
        rows.append(doc)

    kind = "insurance"
    add("bao-hiem", "Bảo hiểm", "Cơ chế chia sẻ chi phí cho các rủi ro trong phạm vi đã xác định. Trong câu hỏi về khám bệnh, bạn có thể ghi rõ loại bảo hiểm đang dùng.",
        example="Bảo hiểm y tế thường viết tắt là BHYT.")
    add("ma-bhyt", "Mã số bảo hiểm y tế", "Dãy ký tự dùng để tra cứu thông tin tham gia bảo hiểm y tế. Không gửi mã cá nhân vào chat.",
        "mã thẻ BHYT|mã BHYT|mã số BHYT|số thẻ BHYT|mã bảo hiểm y tế|mã thẻ bảo hiểm y tế", flow="insurance", source=INS)
    add("bhyt", "Bảo hiểm y tế", "Hình thức bảo hiểm hỗ trợ chi phí khám, chữa bệnh trong phạm vi quyền lợi của người tham gia.",
        "bảo hiểm y tế nhà nước|bảo hiểm sức khỏe nhà nước", "BHYT|BH YT|B.H.Y.T|BHYTe|BYHT", flow="insurance", route="BHYT",
        example="Khám BHYT là khám có sử dụng thông tin bảo hiểm y tế.", source=INS)
    add("the-bhyt", "Thẻ bảo hiểm y tế", "Thẻ chứa thông tin tham gia BHYT để cơ sở khám chữa bệnh tra cứu và đối chiếu.",
        "thẻ BHYT|thẻ bảo hiểm", flow="insurance", route="thẻ BHYT", source=INS)
    add("bhxh", "Bảo hiểm xã hội", "Tên chế độ bảo hiểm xã hội. Trong cụm “cơ quan BHXH”, đây là tên gọi của cơ quan quản lý bảo hiểm.", abbr="BHXH", source=INS)
    add("quyen-loi", "Quyền lợi BHYT", "Các chi phí và dịch vụ có thể được quỹ bảo hiểm y tế chi trả theo điều kiện áp dụng. Hãy hỏi quầy BHYT về trường hợp cụ thể.",
        "quyền lợi bảo hiểm y tế|phạm vi hưởng BHYT", flow="insurance")
    add("dong-chi-tra", "Đồng chi trả", "Phần chi phí trong phạm vi bảo hiểm mà người tham gia cùng thanh toán với quỹ BHYT.",
        "cùng chi trả|đồng chi trả BHYT|cùng chi trả BHYT", flow="insurance",
        source=("Bảo hiểm xã hội Việt Nam", "https://baohiemxahoi.gov.vn/chuyen-trang-bhxh-bhyt/tu-van-hoi-dap/Pages/default.aspx?ItemID=31101"))
    add("vssid", "VssID", "Ứng dụng Bảo hiểm xã hội số để xem thông tin tham gia bảo hiểm.", "BHXH số|bảo hiểm xã hội số", source=INS)
    add("vneid", "VNeID", "Ứng dụng định danh điện tử của Việt Nam. Thông tin tích hợp có thể dùng để đối chiếu khi làm thủ tục.",
        "VN eid|ứng dụng định danh điện tử|định danh điện tử", source=INS)

    kind = "document"
    add("ma-benh-nhan", "Mã người bệnh", "Mã cơ sở y tế dùng để liên kết các thông tin của cùng một người bệnh. Không chia sẻ mã này trong chat.",
        "mã bệnh nhân|mã số bệnh nhân|mã BN|mã NB|mã số người bệnh")
    add("phieu-hen-kq", "Phiếu hẹn trả kết quả", "Giấy ghi thời điểm hoặc nơi nhận kết quả sau khi làm dịch vụ.",
        "phiếu hẹn kết quả|phiếu hẹn lấy kết quả|giấy hẹn trả kết quả|giấy hẹn lấy kết quả", flow="results")
    add("cccd", "Căn cước công dân", "Giấy tờ nhận diện cá nhân, thường được nhắc đến khi làm thủ tục tiếp nhận.",
        "thẻ căn cước công dân|căn cước công dân gắn chip|CCCD gắn chip", "CCCD|C.C.C.D", source=INS)
    add("can-cuoc", "Căn cước", "Giấy tờ dùng để xác định danh tính của một người.", "thẻ căn cước|căn cước gắn chip", source=INS)
    add("giay-to", "Giấy tờ tùy thân", "Giấy tờ dùng để chứng minh danh tính, ví dụ thẻ căn cước.", "giấy tờ nhân thân|giấy tờ chứng minh nhân thân", "GTTT", source=INS)
    add("ho-so", "Hồ sơ", "Tập hợp giấy tờ hoặc dữ liệu liên quan đến một người hay một việc.",
        example="Hồ sơ đăng ký khám có thể có nhiều phiếu khác nhau.")
    add("benh-an", "Hồ sơ bệnh án", "Tài liệu giấy hoặc điện tử ghi thông tin về quá trình khám, chăm sóc và điều trị của người bệnh.",
        "bệnh án|hồ sơ y tế|hồ sơ khám bệnh", "HSBA", flow="copy", source=LAW)
    add("benh-an-dien-tu", "Bệnh án điện tử", "Hồ sơ bệnh án được lập, lưu và cập nhật trên hệ thống điện tử.",
        "hồ sơ bệnh án điện tử|electronic medical record", "EMR|BAĐT", source=LAW)
    add("tom-tat", "Bản tóm tắt hồ sơ bệnh án", "Văn bản tóm lược phần chính của một đợt khám hoặc điều trị.",
        "tóm tắt bệnh án|bản tóm tắt bệnh án|tóm tắt hồ sơ bệnh án", flow="copy", source=LAW)
    add("so-kham", "Sổ khám bệnh", "Sổ người bệnh dùng để lưu thông tin các lần đi khám.", "sổ khám|sổ y bạ|sổ khám chữa bệnh")
    add("phieu-kham", "Phiếu khám bệnh", "Phiếu ghi thông tin lần khám, có thể kèm phòng khám hoặc lượt chờ.",
        "phiếu khám|phiếu đăng ký khám|phiếu đăng kí khám|phiếu đăng ký khám bệnh", flow="first")
    add("chi-dinh", "Chỉ định", "Yêu cầu chuyên môn của người hành nghề về việc cần thực hiện trong quá trình khám hoặc điều trị.",
        example="Chỉ định siêu âm cho biết dịch vụ bác sĩ yêu cầu thực hiện.", source=LAW)
    add("phieu-chi-dinh", "Phiếu chỉ định", "Phiếu ghi dịch vụ bác sĩ yêu cầu thực hiện, chẳng hạn xét nghiệm hoặc siêu âm.",
        "giấy chỉ định|phiếu chỉ định xét nghiệm|phiếu chỉ định cận lâm sàng|phiếu yêu cầu xét nghiệm", flow="lab")
    add("phieu-hen", "Giấy hẹn tái khám", "Giấy ghi thời điểm hoặc hướng dẫn quay lại khám.",
        "giấy hẹn|phiếu hẹn|phiếu hẹn tái khám|giấy hẹn khám lại|phiếu hẹn khám lại", flow="follow")
    add("chuyen-vien", "Phiếu chuyển cơ sở khám chữa bệnh", "Giấy ghi thông tin chuyển người bệnh đến một cơ sở khám chữa bệnh khác.",
        "giấy chuyển viện|giấy chuyển tuyến|phiếu chuyển tuyến|giấy chuyển cơ sở|phiếu chuyển viện", flow="transfer")
    add("phieu-ket-qua", "Phiếu kết quả", "Văn bản trả thông tin về dịch vụ đã thực hiện. Hãy nhờ nhân viên y tế giải thích kết quả cá nhân.",
        "phiếu trả kết quả|phiếu kết quả xét nghiệm|kết quả xét nghiệm|kết quả XN", flow="results")
    add("don-thuoc", "Đơn thuốc", "Văn bản ghi thuốc và hướng dẫn sử dụng do người có chuyên môn lập cho một người bệnh.",
        "toa thuốc|toa|đơn|đơn thuốc ngoại trú", cues="thuốc|dược sĩ|nhà thuốc|bác sĩ", flow="med", source=LAW)
    add("don-giay", "Đơn đề nghị", "Văn bản nêu yêu cầu giải quyết một việc, ví dụ xin bản sao giấy tờ.",
        "đơn|đơn xin|đơn yêu cầu", cues="xin|hành chính|bản sao|giấy tờ", flow="paper")
    add("ra-vien", "Giấy ra viện", "Giấy cơ sở điều trị cấp cho người bệnh khi hoàn tất thủ tục ra viện.", "giấy xuất viện", flow="discharge", source=LAW)
    add("hoa-don", "Hóa đơn", "Chứng từ ghi nhận việc cung cấp hàng hóa hoặc dịch vụ.", "hoá đơn|hóa đơn viện phí|hóa đơn điện tử", flow="pay")
    add("bien-lai", "Biên lai", "Chứng từ xác nhận đã thu một khoản tiền.", "biên nhận|phiếu thu|biên lai viện phí", flow="pay")
    add("bang-ke", "Bảng kê chi phí", "Danh sách các khoản chi phí của một lần khám hoặc đợt điều trị.", "bảng kê|bảng kê viện phí", flow="pay")
    add("stt", "Số thứ tự", "Số dùng để theo dõi lượt chờ tại nơi tiếp nhận hay phòng khám.", "số chờ|số xếp hàng|số lượt|số khám", "STT")

    kind = "service"
    add("kcb", "Khám chữa bệnh", "Cách gọi chung hoạt động khám bệnh và chữa bệnh.", "khám bệnh chữa bệnh|khám và chữa bệnh", "KCB", source=LAW)
    add("kham", "Khám bệnh", "Người hành nghề hỏi và kiểm tra để đánh giá tình trạng sức khỏe của người bệnh.", "khám|thăm khám", source=LAW)
    add("dieu-tri", "Điều trị", "Áp dụng biện pháp chuyên môn để xử lý tình trạng sức khỏe đã được đánh giá.", "chữa bệnh", source=LAW)
    add("noi-tru", "Nội trú", "Người bệnh được tiếp nhận vào cơ sở khám chữa bệnh để ở lại điều trị theo chỉ định.",
        "điều trị nội trú|nằm viện|inpatient", flow="admit", example="Khoa Nhi nội trú là nơi trẻ đã nhập viện được chăm sóc.", source=LAW)
    add("ngoai-tru", "Ngoại trú", "Người bệnh khám hoặc điều trị mà không phải nhập viện điều trị nội trú.",
        "điều trị ngoại trú|khám ngoại trú|outpatient", flow="first", example="Đến khám theo hẹn rồi về trong ngày là một ví dụ.", source=LAW)
    add("ban-ngay", "Điều trị ban ngày", "Hình thức điều trị theo chỉ định cho người cần điều trị nội trú nhưng không phải ở lại qua đêm.", source=LAW)
    add("nhap-vien", "Nhập viện", "Làm thủ tục tiếp nhận người bệnh để điều trị nội trú theo chỉ định.",
        "vào viện điều trị|nhập viện điều trị|vào nằm viện", flow="admit", route="nhập viện", source=LAW)
    add("xuat-vien", "Xuất viện", "Kết thúc đợt điều trị tại bệnh viện và hoàn tất thủ tục ra viện.", "ra viện|ra khỏi viện", flow="discharge", route="xuất viện", source=LAW)
    add("tai-kham", "Tái khám", "Quay lại khám để nhân viên y tế đánh giá diễn biến sau lần khám trước.",
        "khám lại|tái khám bệnh|trở lại khám|quay lại khám|khám theo hẹn", flow="follow", route="tái khám")
    add("lan-dau", "Khám lần đầu", "Lần đến khám đầu tiên trong đợt khám đang nói tới.", "lần đầu đi khám|khám mới", flow="first", route="khám lần đầu")
    add("dat-lich", "Đặt lịch khám", "Chọn trước một lịch khám và chờ kênh đặt hẹn xác nhận.",
        "đặt hẹn|đặt hẹn khám|hẹn giờ khám|đặt khám online|đặt chỗ khám|book khám|đặt khám trước|đặt lịch|booking", flow="book", route="đặt lịch khám")
    add("lay-so", "Lấy số", "Nhận số để chờ đến lượt làm thủ tục hoặc khám.", "bốc số|bấm số|rút số|lấy số thứ tự|bốc số thứ tự|lấy số khám", flow="first", route="đăng ký khám")
    add("kham-bhyt", "Khám BHYT", "Đi khám có sử dụng thông tin bảo hiểm y tế để kiểm tra quyền lợi.",
        "khám bảo hiểm y tế|khám có bảo hiểm|khám bảo hiểm|khám bằng bảo hiểm", flow="insurance", route="khám BHYT", source=INS)
    add("dich-vu", "Khám dịch vụ", "Hình thức khám theo danh mục dịch vụ của cơ sở. Hỏi quầy tiếp nhận về giá và phạm vi áp dụng.", "khám theo dịch vụ", flow="service", route="khám dịch vụ")
    add("yeu-cau", "Khám theo yêu cầu", "Người bệnh chọn dịch vụ theo nhu cầu và khả năng cung cấp của bệnh viện.", "khám yêu cầu", flow="request", route="khám theo yêu cầu")
    add("suc-khoe", "Khám sức khỏe", "Đánh giá tình trạng sức khỏe cho một mục đích cụ thể hoặc theo định kỳ.", "khám sức khoẻ|khám sức khỏe tổng quát|khám sức khỏe định kỳ", "KSK", flow="health", route="khám sức khỏe")
    add("nhan-kq", "Nhận kết quả", "Lấy phiếu hoặc thông tin trả về sau khi thực hiện một dịch vụ.",
        "trả kết quả|lấy kết quả|lãnh kết quả|lĩnh kết quả|lấy KQ|nhận KQ|trả KQ|lấy kết quả xét nghiệm|nhận kết quả xét nghiệm", flow="results", route="nhận kết quả")
    add("ket-qua", "Kết quả", "Thông tin ghi nhận được sau khi thực hiện kiểm tra hay xét nghiệm.", abbr="KQ", flow="results")
    add("nhan-thuoc", "Nhận thuốc", "Đến điểm cấp phát để nhận và kiểm tra thuốc theo hướng dẫn.",
        "lấy thuốc|lãnh thuốc|lĩnh thuốc|lãnh thuốc BHYT|lĩnh thuốc BHYT", flow="med", dept="pharmacy", route="nhận thuốc")
    add("mua-thuoc", "Mua thuốc dịch vụ", "Mua thuốc tại điểm bán lẻ thuốc theo hướng dẫn của dược sĩ.", "mua thuốc", flow="buy", dept="pharmacy", route="mua thuốc")
    add("chuyen-tuyen", "Chuyển cơ sở khám chữa bệnh", "Việc chuyển người bệnh từ nơi đang tiếp nhận sang cơ sở khám chữa bệnh khác.",
        "chuyển tuyến|chuyển viện|chuyển cơ sở|chuyển bệnh viện", flow="transfer", route="chuyển tuyến")
    add("sao-luc", "Sao lục hồ sơ bệnh án", "Đề nghị được cấp bản sao thông tin trong hồ sơ bệnh án theo thủ tục của cơ sở.",
        "sao lục|sao bệnh án|sao chụp hồ sơ bệnh án|xin bản sao bệnh án|trích lục bệnh án|xin sao hồ sơ bệnh án", flow="copy", route="sao lục hồ sơ bệnh án", source=LAW)
    add("giay-y-te", "Giấy tờ y tế", "Nhóm giấy tờ do cơ sở y tế lập hoặc cấp, như giấy ra viện và giấy hẹn khám lại.", "giấy y tế", flow="paper")
    add("tham-benh", "Thăm bệnh", "Người thân đến thăm người đang điều trị tại viện.", "thăm nuôi|thăm người bệnh|vào thăm bệnh|thăm bệnh nhân", flow="visit", route="thăm bệnh")
    add("ctxh", "Công tác xã hội", "Bộ phận kết nối người bệnh với các hình thức hỗ trợ xã hội phù hợp.", "phòng công tác xã hội", "CTXH", flow="support", route="công tác xã hội")
    add("phan-anh", "Phản ánh", "Gửi ý kiến về trải nghiệm, dịch vụ hoặc việc cần được bệnh viện xem xét.", "góp ý|góp ý kiến|phản hồi dịch vụ", flow="feedback", route="phản ánh")
    add("vien-phi", "Viện phí", "Các khoản chi phí phát sinh khi sử dụng dịch vụ khám, chữa bệnh.", "phí khám chữa bệnh|chi phí khám chữa bệnh|tiền viện", flow="pay", route="viện phí")
    add("tam-ung", "Tạm ứng", "Khoản tiền nộp trước để đối chiếu khi tính chi phí thực tế.", "tạm ứng viện phí|đóng tiền tạm ứng|ứng trước viện phí", flow="pay")
    add("thanh-toan", "Thanh toán", "Đối chiếu và trả khoản tiền cần nộp cho các dịch vụ đã sử dụng.", "đóng tiền|nộp tiền|trả tiền|đóng viện phí|nộp viện phí|thanh toán viện phí", flow="pay", route="thanh toán")
    add("quyet-toan", "Quyết toán", "Đối chiếu chi phí thực tế với các khoản đã nộp và khoản được chi trả để xác định phần còn lại.", "quyết toán viện phí", flow="pay")

    kind = "place"
    add("bv", "Bệnh viện", "Cơ sở khám chữa bệnh có tổ chức tiếp nhận và điều trị người bệnh.", "hospital", "BV", source=LAW)
    add("bvbt", "Bệnh viện Đa khoa Bình Tân", "Tên bệnh viện mà trợ lý này hỗ trợ tra cứu.", "bệnh viện Bình Tân|bệnh viện quận Bình Tân", "BVBT|BVĐK Bình Tân")
    add("tiep-nhan", "Quầy tiếp nhận", "Điểm hướng dẫn đăng ký khám, kiểm tra giấy tờ và nhận phiếu.", "quầy đăng ký|bàn tiếp nhận|quầy đăng kí|bàn đăng ký khám|quầy nhận bệnh|quầy đăng ký khám", "QTN", dept="general", route="quầy tiếp nhận")
    add("thu-ngan", "Quầy thu ngân", "Điểm thu tiền và đối chiếu chứng từ thanh toán. Hãy hỏi nhân viên về vị trí thực tế.", "thu ngân|quầy thu phí|quầy đóng tiền|quầy thanh toán|quầy viện phí", flow="pay")
    add("phong-kham", "Phòng khám", "Nơi nhân viên y tế tiếp nhận và khám cho người bệnh.", "buồng khám", "PK")
    add("cong", "Cổng chính", "Lối vào chính của cơ sở, thường là mốc bắt đầu khi hỏi đường.", "cửa chính|cổng vào chính|cổng 1", route="cổng chính")
    add("sanh", "Sảnh", "Khoảng không gian chung bên trong lối vào một tòa nhà.", "sảnh chính|tiền sảnh")
    add("tang", "Tầng", "Một mặt bằng trong tòa nhà. Hãy đối chiếu số tầng trên biển chỉ dẫn.", "lầu")
    add("khoa", "Khoa", "Đơn vị được tổ chức theo một lĩnh vực chuyên môn trong bệnh viện.", "chuyên khoa", example="Khoa Mắt tiếp nhận các vấn đề về mắt.")
    add("khu", "Khu", "Một phần trong khuôn viên, có thể bao gồm nhiều khoa hoặc phòng.", example="Khu khám bệnh có thể gồm nhiều phòng khám.")

    kind = "person"
    add("benh-nhan", "Người bệnh", "Người đến sử dụng dịch vụ khám bệnh hoặc chữa bệnh.", "bệnh nhân|người đi khám", "NB|BN", source=LAW)
    add("than-nhan", "Thân nhân", "Người thân của người bệnh.", "người nhà|người thân")
    add("bs", "Bác sĩ", "Người có chuyên môn y khoa, thực hiện khám và điều trị trong phạm vi hành nghề.", "bác sỹ|bác sĩ khám bệnh", "BS|B.S")
    add("duoc-si", "Dược sĩ", "Người có chuyên môn về thuốc, có thể hướng dẫn cách sử dụng thuốc an toàn.", "dược sỹ", "DS")
    add("dieu-duong", "Điều dưỡng", "Nhân viên y tế làm công việc chăm sóc và theo dõi người bệnh.", "điều dưỡng viên", "ĐD")
    add("ktv", "Kỹ thuật viên", "Người thực hiện các kỹ thuật chuyên môn, ví dụ tại phòng xét nghiệm.", "kĩ thuật viên", "KTV")
    add("nvyt", "Nhân viên y tế", "Tên gọi chung người làm công việc chuyên môn trong lĩnh vực y tế.", "nhân viên y khoa", "NVYT")
    add("cskh", "Chăm sóc khách hàng", "Bộ phận hướng dẫn, hỗ trợ và tiếp nhận ý kiến về dịch vụ.", "bộ phận chăm sóc khách hàng", "CSKH", route="chăm sóc khách hàng")

    kind = "department"
    # Phân biệt nơi cung cấp dịch vụ và bản thân dịch vụ.
    departments = [
        ("general", "Khoa Khám bệnh", "Tiếp nhận và tổ chức khám ngoại trú.", "khu khám bệnh|khoa khám tổng quát", "KKB"),
        ("internal", "Nội khoa", "Chuyên khoa khám và theo dõi các bệnh lý bên trong cơ thể.", "khoa nội|khoa nội tổng hợp|nội tổng hợp|nội tổng quát", ""),
        ("surgery", "Ngoại khoa", "Chuyên khoa đánh giá và xử lý các vấn đề có thể cần can thiệp phẫu thuật.", "khoa ngoại|ngoại tổng hợp|ngoại tổng quát|khoa ngoại tổng hợp", ""),
        ("ob", "Sản phụ khoa", "Chuyên khoa chăm sóc thai kỳ, sinh nở và sức khỏe phụ khoa.", "khoa Sản|khoa phụ sản|phụ sản|sản khoa|phụ khoa|khoa sản phụ khoa", "SPK"),
        ("pedi", "Nhi khoa", "Chuyên khoa chăm sóc sức khỏe trẻ em. Hãy phân biệt nơi khám ngoại trú với nơi điều trị nội trú.", "khoa Nhi|phòng khám Nhi|khám Nhi ngoại trú|nhi ngoại trú|nhi đồng|khoa nhi đồng", ""),
        ("pediWard", "Khoa Nhi nội trú", "Đơn vị điều trị cho trẻ được chỉ định nhập viện.", "Nhi nội trú|nội trú Nhi|khu điều trị Nhi", ""),
        ("derm", "Da liễu", "Chuyên khoa về da, tóc và móng.", "khoa da liễu|khoa da", ""),
        ("tcm", "Y học cổ truyền", "Lĩnh vực chăm sóc sức khỏe theo lý luận và phương pháp y học truyền thống.", "khoa y học cổ truyền|đông y|khoa đông y", "YHCT"),
        ("ent", "Tai Mũi Họng", "Chuyên khoa về tai, mũi, họng và các cơ quan liên quan.", "khoa tai mũi họng|khoa TMH", "TMH|T.M.H|ENT"),
        ("eye", "Khoa Mắt", "Chuyên khoa về mắt và thị giác.", "nhãn khoa|khoa nhãn|khoa nhãn khoa", ""),
        ("dental", "Răng Hàm Mặt", "Chuyên khoa về răng, miệng, hàm và vùng mặt.", "khoa Răng Hàm Mặt|khoa RHM|nha khoa|khoa răng|phòng nha", "RHM|R.H.M"),
        ("vaccine", "Phòng tiêm chủng", "Nơi tiếp nhận và thực hiện tiêm vắc xin.", "phòng tiêm|khu tiêm ngừa|khu tiêm chủng|phòng chủng ngừa", ""),
        ("lab", "Khoa Xét nghiệm", "Đơn vị phân tích mẫu bệnh phẩm theo chỉ định.", "phòng xét nghiệm|khu xét nghiệm|phòng XN|khoa XN|phòng lab|phòng lấy máu", ""),
        ("imaging", "Khoa Chẩn đoán hình ảnh", "Đơn vị thực hiện các kỹ thuật tạo ảnh phục vụ việc khám chữa bệnh.", "khoa CĐHA|khu CĐHA|phòng chẩn đoán hình ảnh|khu chẩn đoán hình ảnh", ""),
        ("pharmacy", "Nhà thuốc", "Nơi cung cấp thuốc và hướng dẫn sử dụng thuốc.", "quầy thuốc|quầy dược|quầy bán thuốc|tiệm thuốc|quầy phát thuốc|quầy cấp thuốc|quầy lãnh thuốc", ""),
        ("ortho", "Chấn thương chỉnh hình", "Chuyên khoa về chấn thương và các vấn đề của hệ vận động như xương và khớp.", "khoa chấn thương chỉnh hình|khoa xương khớp|khoa CTCH", "CTCH"),
        ("urology", "Ngoại tiết niệu", "Chuyên khoa ngoại về hệ tiết niệu.", "tiết niệu|khoa tiết niệu|khoa ngoại tiết niệu|ngoại niệu|khoa ngoại niệu", ""),
    ]
    for dept, label, meaning, aliases, abbr in departments:
        add("dept-" + dept, label, meaning, aliases, abbr, dept=dept, route=label)

    kind = "test"
    add("xn", "Xét nghiệm", "Phân tích một mẫu như máu, nước tiểu hoặc mô để cung cấp thông tin về sức khỏe.",
        "làm xét nghiệm|xét nghiệm y khoa|laboratory test|lab test", "XN|X.N", dept="lab", flow="lab", route="xét nghiệm", source=LAB)
    add("lay-mau", "Lấy mẫu", "Thu một lượng bệnh phẩm để làm xét nghiệm. Loại mẫu phụ thuộc nội dung phiếu chỉ định.",
        "lấy mẫu xét nghiệm|lấy bệnh phẩm", dept="lab", flow="lab", source=LAB)
    add("rut-mau", "Lấy máu", "Thu một lượng máu để thực hiện xét nghiệm.", "rút máu|lấy máu xét nghiệm|lấy máu thử", dept="lab", flow="lab", route="lấy máu", source=CBC)
    add("xn-mau", "Xét nghiệm máu", "Kiểm tra một hoặc nhiều thành phần trong mẫu máu.", "thử máu|XN máu|xét nghiệm huyết học", dept="lab", flow="lab", route="xét nghiệm máu", source=LAB)
    add("nuoc-tieu", "Xét nghiệm nước tiểu", "Phân tích mẫu nước tiểu để ghi nhận các đặc tính hoặc thành phần của mẫu.",
        "thử nước tiểu|XN nước tiểu|tổng phân tích nước tiểu|urinalysis", "TPTNT", dept="lab", flow="lab", route="xét nghiệm nước tiểu", source=LAB)
    add("cbc", "Công thức máu", "Nhóm xét nghiệm đo các thành phần của máu như hồng cầu, bạch cầu và tiểu cầu.",
        "tổng phân tích tế bào máu|xét nghiệm công thức máu|huyết đồ|complete blood count|tổng phân tích máu", "CBC|CTM", dept="lab", flow="lab", route="xét nghiệm công thức máu", source=CBC)
    add("cdha", "Chẩn đoán hình ảnh", "Nhóm kỹ thuật tạo hình ảnh bên trong cơ thể để hỗ trợ đánh giá sức khỏe, ví dụ siêu âm và chụp X-quang.",
        "diagnostic imaging|chẩn đoán bằng hình ảnh", "CĐHA|CĐ HA", dept="imaging", route="chẩn đoán hình ảnh", source="diagnosticimaging.html")
    add("ct", "Chụp cắt lớp vi tính", "Kỹ thuật dùng tia X và máy tính để tạo các ảnh lát cắt bên trong cơ thể.",
        "chụp CT|chụp cắt lớp|cắt lớp vi tính|chụp CT scanner|CT scan|computed tomography|chụp CLVT", "CT|CLVT", dept="imaging", flow="ct", route="chụp CT", source="ctscans.html")
    add("mri", "Chụp cộng hưởng từ", "Kỹ thuật dùng từ trường và sóng vô tuyến để tạo ảnh bên trong cơ thể.",
        "cộng hưởng từ|chụp MRI|chụp CHT|magnetic resonance imaging", "MRI|CHT", dept="imaging", route="chụp MRI", source="ency/article/003335.htm")
    add("xquang", "X-quang", "Kỹ thuật dùng tia X để tạo ảnh cấu trúc bên trong cơ thể, chẳng hạn xương.",
        "chụp X quang|Xquang|chụp XQ|chụp Xquang|X ray|Xray", "XQ", dept="imaging", flow="xray", route="X quang", source="xrays.html")
    add("sieu-am", "Siêu âm", "Kỹ thuật dùng sóng âm để tạo hình ảnh cơ quan và mô bên trong cơ thể.",
        "ultrasound|siêu âm chẩn đoán", "SA", dept="imaging", flow="ultra", route="siêu âm", source="lab-tests/sonogram/")
    add("ecg", "Điện tâm đồ", "Phép ghi hoạt động điện của tim. Bác sĩ đọc bản ghi cùng các thông tin thăm khám khác.",
        "điện tim|đo điện tim|đo điện tâm đồ|electrocardiogram", "ECG|EKG|ĐTĐ", cues="tim|nhịp tim|điện tim|đo", source="lab-tests/electrocardiogram/")
    add("noi-soi", "Nội soi", "Dùng dụng cụ có bộ phận quan sát để nhìn bên trong cơ thể.", "soi nội tạng|endoscopy", flow="scope", route="nội soi", source="endoscopy.html")
    add("tiem-chung", "Tiêm chủng", "Sử dụng vắc xin để giúp cơ thể tạo đáp ứng bảo vệ trước bệnh.",
        "chích ngừa|tiêm phòng|tiêm ngừa|chủng ngừa|tiêm vaccine|tiêm vắc xin|chích vắc xin|chích vaccine", dept="vaccine", flow="vaccine", route="tiêm chủng", source="vaccines.html")
    add("vac-xin", "Vắc xin", "Chế phẩm giúp hệ miễn dịch học cách nhận biết và chống lại tác nhân gây bệnh.",
        "vaccine|vắcxin|vaxin|vacxin", dept="vaccine", source="vaccines.html")

    kind = "measure"
    add("huyet-ap", "Huyết áp", "Áp lực của máu lên thành động mạch. Đây là một chỉ số, riêng tên chỉ số chưa cho biết cao hay thấp.",
        "blood pressure", "HA|BP", cues="đo|tim|huyết áp", source="highbloodpressure.html")
    add("tam-thu", "Huyết áp tâm thu", "Áp lực trong động mạch khi tim co bóp, thường là số trên của kết quả đo huyết áp.",
        "tâm thu|huyết áp tối đa", "HATT", source="highbloodpressure.html")
    add("tam-truong", "Huyết áp tâm trương", "Áp lực trong động mạch lúc tim nghỉ giữa hai nhịp, thường là số dưới của kết quả đo huyết áp.",
        "tâm trương|huyết áp tối thiểu", "HATTr", source="highbloodpressure.html")
    add("duong-huyet", "Đường huyết", "Nồng độ glucose trong máu. Đây là một chỉ số xét nghiệm.",
        "đường máu|glucose máu|glucose huyết|đường trong máu|blood glucose", source="lab-tests/blood-glucose-test/")
    add("a1c", "Hemoglobin A1c", "Chỉ số phản ánh mức đường huyết trung bình trong khoảng hai đến ba tháng gần đây.",
        "xét nghiệm HbA1c|hemoglobin glycat hóa", "HbA1c|A1c|Hb A1c", dept="lab", source="lab-tests/hemoglobin-a1c-hba1c-test/")
    add("spo2", "Độ bão hòa oxy ngoại vi", "Ước tính mức bão hòa oxy trong máu bằng thiết bị đo qua da, thường kẹp ở ngón tay.",
        "độ bão hòa oxy trong máu|nồng độ oxy máu|độ bão hòa oxy", "SpO2|SpO₂", source="lab-tests/pulse-oximetry/")
    add("rbc", "Hồng cầu", "Tế bào máu vận chuyển oxy đến các mô.", "red blood cell|số lượng hồng cầu", "RBC", source=CBC)
    add("wbc", "Bạch cầu", "Nhóm tế bào máu tham gia bảo vệ cơ thể trước nhiễm trùng.", "white blood cell|số lượng bạch cầu", "WBC", source=CBC)
    add("plt", "Tiểu cầu", "Thành phần của máu giúp hình thành cục máu đông để cầm máu.", "platelets|số lượng tiểu cầu", "PLT", source=CBC)
    add("hgb", "Huyết sắc tố", "Protein chứa trong hồng cầu giúp vận chuyển oxy.", "hemoglobin|huyết cầu tố", "Hb|HGB", source="lab-tests/hemoglobin-test/")
    add("hct", "Hematocrit", "Tỷ lệ thể tích hồng cầu trong một thể tích máu.", "dung tích hồng cầu", "HCT", source="lab-tests/hematocrit-test/")
    add("crp", "Protein phản ứng C", "Protein do gan tạo ra khi có phản ứng viêm. Xét nghiệm CRP đo lượng protein này trong máu.",
        "C reactive protein|xét nghiệm CRP", "CRP", source="lab-tests/c-reactive-protein-crp-test/")
    add("creatinine", "Creatinin", "Chất thải sinh ra từ hoạt động của cơ, có thể được đo trong máu hoặc nước tiểu.",
        "creatinine|creatinin máu", source="lab-tests/creatinine-test/")
    add("cholesterol", "Cholesterol", "Một loại chất béo có trong cơ thể. Phiếu xét nghiệm có thể ghi nhiều chỉ số liên quan đến cholesterol.",
        "cholesterol máu", source="lab-tests/cholesterol-levels/")
    add("tham-chieu", "Khoảng tham chiếu", "Khoảng giá trị phòng xét nghiệm dùng để đối chiếu kết quả. Bác sĩ cần thêm thông tin để kết luận về sức khỏe.",
        "chỉ số tham chiếu|giá trị tham chiếu|trị số tham chiếu|khoảng tham khảo", source=LAB)
    add("duong-tinh", "Dương tính", "Thường có nghĩa là xét nghiệm phát hiện điều đang tìm. Ý nghĩa cụ thể tùy loại xét nghiệm.",
        "positive|kết quả dương tính", source=LAB)
    add("am-tinh", "Âm tính", "Thường có nghĩa là xét nghiệm không phát hiện điều đang tìm trong mẫu được kiểm tra.",
        "negative|kết quả âm tính", source=LAB)

    kind = "condition"
    add("diabetes", "Đái tháo đường", "Bệnh mạn tính liên quan đến thiếu insulin hoặc sử dụng insulin kém hiệu quả, khiến đường huyết tăng.",
        "tiểu đường|bệnh đái tháo đường|bệnh tiểu đường|diabetes|diabetes mellitus", "ĐTĐ|DM", cues="insulin|đường máu|đường huyết|tiểu đường|bệnh", condition="tieu-duong", source=WHO_DM)
    add("tha", "Tăng huyết áp", "Tình trạng áp lực máu trong động mạch thường xuyên cao. Nhân viên y tế cần đánh giá để xác định.",
        "cao huyết áp|huyết áp cao|cao máu|tăng xông|hypertension", "THA|HTN", condition="huyet-ap", source="highbloodpressure.html")
    add("cum", "Cúm", "Bệnh nhiễm trùng đường hô hấp do vi rút cúm gây ra.", "cảm cúm|bệnh cúm|influenza|flu", condition="cam-cum", source="flu.html")
    add("sxh", "Sốt xuất huyết Dengue", "Bệnh do vi rút Dengue, lây truyền qua vết đốt của muỗi mang vi rút.",
        "sốt xuất huyết|Dengue", "SXH|SXHD", condition="sot-xuat-huyet", source="dengue.html")
    add("di-ung", "Dị ứng", "Phản ứng của hệ miễn dịch với một chất mà nhiều người khác vẫn dung nạp.",
        "dị ứng da|allergy", condition="di-ung", source="allergy.html")

    kind = "symptom"
    for sid, term, meaning, synonyms, condition, ref in [
        ("sot", "Sốt", "Thân nhiệt tăng cao hơn mức bình thường.", "nóng sốt|phát sốt|lên cơn sốt|sốt cao|fever", "sot", "fever.html"),
        ("ho", "Ho", "Phản xạ giúp làm sạch họng và đường thở.", "ho khan|ho có đờm|ho có đàm|ho kéo dài|ho nhiều|cough", "ho", "cough.html"),
        ("non", "Nôn", "Tống chất chứa trong dạ dày ra ngoài qua miệng.", "ói|nôn ói|ói mửa|nôn mửa|vomiting", "chong-mat", "nauseaandvomiting.html"),
        ("buon-non", "Buồn nôn", "Cảm giác muốn nôn, có thể chưa nôn ra ngoài.", "buồn ói|muốn ói|mắc ói|lợm giọng|nausea", "chong-mat", "nauseaandvomiting.html"),
        ("chong-mat", "Chóng mặt", "Cảm giác choáng váng, mất thăng bằng hoặc như mọi thứ xoay quanh mình.", "xây xẩm|choáng váng|chóng mặt quay cuồng|hoa mắt chóng mặt", "chong-mat", "ency/article/003093.htm"),
        ("dau-dau", "Đau đầu", "Cảm giác đau ở một vùng hoặc toàn bộ đầu.", "nhức đầu|đau nhức đầu|đau nửa đầu|nhức nửa đầu|headache", "dau-dau", "headache.html"),
        ("dau-bung", "Đau bụng", "Cảm giác đau ở vùng giữa ngực và bẹn. Chỉ tên triệu chứng chưa xác định được cơ quan gây đau.", "đau quặn bụng|đau bụng dưới|đau bụng trên|đau bụng từng cơn", "dau-bung", "abdominalpain.html"),
        ("da-day", "Đau dạ dày", "Cách gọi thường ngày khi đau vùng bụng trên gần dạ dày. Cần thăm khám để biết nguyên nhân.", "đau bao tử|đau vùng dạ dày|đau thượng vị", "dau-da-day", "abdominalpain.html"),
        ("o-nong", "Ợ nóng", "Cảm giác nóng rát có thể lan lên vùng họng.", "nóng rát sau xương ức|heartburn", "dau-da-day", "heartburn.html"),
        ("dau-hong", "Đau họng", "Cảm giác đau, rát hoặc khó chịu ở họng.", "rát họng|đau cổ họng|đau rát họng|rát cổ họng", "dau-hong", "sorethroat.html"),
        ("tieu-chay", "Tiêu chảy", "Đi ngoài phân lỏng hoặc nhiều nước nhiều lần.", "tiêu lỏng|đi ngoài phân lỏng|đi cầu phân lỏng|đi lỏng|ỉa chảy", "tieu-chay", "diarrhea.html"),
        ("tao-bon", "Táo bón", "Đi đại tiện khó, phân có thể cứng hoặc số lần đi giảm.", "bón|khó đi cầu|khó đại tiện|đi cầu khó", "tao-bon", "constipation.html"),
        ("dau-lung", "Đau lưng", "Cảm giác đau ở vùng lưng.", "nhức lưng|đau thắt lưng|đau lưng dưới|đau vùng lưng", "dau-lung", "backpain.html"),
        ("dau-khop", "Đau khớp", "Cảm giác đau tại nơi các xương tiếp khớp.", "nhức khớp|đau xương khớp|đau khớp gối|đau đầu gối|nhức khớp gối", "dau-khop", "jointdisorders.html"),
        ("dau-rang", "Đau răng", "Cảm giác đau ở răng hoặc vùng xung quanh răng.", "nhức răng|đau nhức răng|ê buốt răng|buốt răng|đau răng hàm", "dau-rang", LOCAL),
        ("dau-mat", "Đau mắt", "Cảm giác đau ở mắt hoặc quanh mắt.", "nhức mắt|đau nhức mắt|đau ở mắt", "dau-mat", LOCAL),
        ("u-tai", "Ù tai", "Cảm nhận âm thanh như tiếng ù hoặc tiếng ve trong tai khi không có nguồn âm tương ứng bên ngoài.", "tai bị ù|ù lỗ tai|ù một bên tai", "u-tai", "tinnitus.html"),
        ("ngua", "Ngứa", "Cảm giác khó chịu khiến người ta muốn gãi.", "ngứa da|ngứa ngáy|ngứa ngoài da|da bị ngứa", "di-ung", "itching.html"),
        ("vet-thuong", "Vết thương", "Vùng mô trên cơ thể bị tổn thương.", "bị thương|vết trầy xước|trầy xước|trầy da", "vet-thuong", "woundsandinjuries.html"),
        ("tieu-buot", "Tiểu buốt", "Cảm giác đau rát hoặc buốt khi đi tiểu.", "đái buốt|tiểu rát|đi tiểu bị buốt|đi tiểu đau|tiểu đau|đái rát", "tieu-buot", "ency/article/003145.htm"),
        ("mat-ngu", "Mất ngủ", "Khó đi vào giấc ngủ, khó ngủ tiếp hoặc thức dậy sớm ngoài ý muốn.", "khó ngủ|không ngủ được|trằn trọc khó ngủ|ngủ không được", "mat-ngu", "insomnia.html"),
        ("te-tay", "Tê bì", "Cảm giác tê, châm chích hoặc giảm cảm giác tại một vùng cơ thể.", "tê tay|tê chân|tê tay chân|tê bì tay chân|tê đầu ngón tay", "te-tay", "ency/article/003206.htm"),
    ]:
        add(sid, term, meaning, synonyms, condition=condition, source=ref)

    kind = "word"
    add("y-te", "Y tế", "Các hoạt động bảo vệ, chăm sóc và cải thiện sức khỏe.", example="Cơ sở y tế là nơi cung cấp dịch vụ chăm sóc sức khỏe.")
    add("suc-khoe-tu", "Sức khỏe", "Tình trạng thể chất và tinh thần của một người.", "sức khoẻ")
    add("benh", "Bệnh", "Tình trạng làm thay đổi hoạt động bình thường của cơ thể hoặc tinh thần.", "bệnh lý")
    add("ap", "Áp", "Trong thuật ngữ huyết áp, áp có nghĩa là áp lực.", "áp lực", source="highbloodpressure.html")
    add("tai-kham-tu", "Tái", "Trong cụm “tái khám”, tái có nghĩa là làm lại một việc.", example="Tái khám có nghĩa là quay lại khám.")
    add("vien", "Viện", "Trong các cụm nhập viện và xuất viện, từ này chỉ bệnh viện.", example="Ra viện nghĩa là kết thúc đợt điều trị tại bệnh viện.")
    add("nhap", "Nhập", "Trong cụm “nhập viện”, nhập có nghĩa là vào.", example="Nhập viện để điều trị nội trú.")
    add("xuat", "Xuất", "Trong cụm “xuất viện”, xuất có nghĩa là ra.", example="Xuất viện còn được gọi là ra viện.")
    add("phieu", "Phiếu", "Giấy hoặc biểu mẫu điện tử ghi thông tin cho một việc cụ thể.", example="Phiếu hẹn ghi thông tin về lần hẹn.")
    add("hen", "Hẹn", "Thống nhất hoặc thông báo một thời điểm để thực hiện công việc.", example="Giấy hẹn cho biết khi nào cần quay lại khám.")
    add("thuoc", "Thuốc", "Sản phẩm dùng trong phòng bệnh, đánh giá hoặc điều trị bệnh theo hướng dẫn chuyên môn.")
    add("phong", "Phòng", "Trong cụm “phòng khám”, từ này chỉ nơi diễn ra hoạt động khám bệnh.", example="Hỏi số phòng in trên phiếu.")
    add("dang-ky", "Đăng ký", "Cung cấp thông tin cần thiết để được tiếp nhận một dịch vụ.", "đăng kí")
    add("tiep-nhan-tu", "Tiếp nhận", "Ghi nhận yêu cầu, kiểm tra thông tin và hướng dẫn bước tiếp theo.", "nhận bệnh")
    add("thu-tuc", "Thủ tục", "Giấy tờ và việc cần thực hiện để hoàn tất một yêu cầu.", example="Thủ tục khám lần đầu thường bắt đầu bằng việc đăng ký.")
    add("quy-trinh", "Quy trình", "Các bước thực hiện một việc theo trình tự.", example="Quy trình nhận kết quả cho biết nơi nhận và bước cần làm tiếp.")
    for uid, label, definition, aliases, cue, example in [
        ("dau", "Đau", "Cảm giác khó chịu tại một vùng cơ thể.", "nhức", "bị|nhức|triệu chứng", "Đau răng là đau ở vùng răng."),
        ("dau-bo-phan", "Đầu", "Phần trên cùng cơ thể, nơi có não, mắt, tai, mũi và miệng.", "", "nhức|vùng|tóc", "Trong “nhức đầu”, đầu chỉ một bộ phận cơ thể."),
        ("mat", "Mắt", "Cơ quan dùng để nhìn.", "con mắt", "nhìn|thị lực|nhãn khoa|mờ|khoa|khám", "Khám mắt là kiểm tra mắt và khả năng nhìn."),
        ("mat-vung", "Mặt", "Phần phía trước của đầu, gồm vùng mắt, mũi và miệng.", "khuôn mặt", "hàm|da|khuôn|vùng", "Trong “răng hàm mặt”, mặt chỉ vùng mặt."),
        ("mat-dong-tu", "Mất", "Không còn giữ, có hoặc thực hiện được điều được nói đến.", "", "giấy|thẻ|phiếu|ngủ|hẹn", "Mất thẻ nghĩa là không còn tìm thấy thẻ."),
        ("tai", "Tai", "Cơ quan liên quan đến nghe và giữ thăng bằng.", "lỗ tai", "nghe|ù|mũi", "Đau tai là cảm giác đau ở vùng tai."),
        ("mui", "Mũi người", "Bộ phận dùng để thở và nhận biết mùi.", "mũi", "nghẹt|xoang|tai|họng", "Nghẹt mũi nói về đường thở qua mũi."),
        ("mui-tiem", "Mũi tiêm", "Một lần đưa thuốc hoặc vắc xin vào cơ thể bằng cách tiêm.", "mũi|mũi chích", "tiêm|ngừa|vắc xin", "Mũi tiêm thứ hai là lần tiêm thứ hai trong lịch."),
        ("hong", "Họng", "Vùng phía sau miệng và mũi.", "cổ họng", "tai|mũi|rát", "Tai Mũi Họng là tên chuyên khoa."),
        ("rang", "Răng", "Bộ phận trong miệng dùng để cắn và nhai.", "", "nhức|hàm|nhai", "Răng hàm là một nhóm răng."),
        ("ham", "Hàm", "Phần xương ở vùng miệng nâng đỡ răng.", "", "răng|mặt", "Có hàm trên và hàm dưới."),
        ("bung", "Bụng", "Vùng cơ thể phía dưới ngực và phía trên vùng chậu.", "", "đau|siêu âm", "Siêu âm bụng là một loại siêu âm."),
        ("bao-tu", "Dạ dày", "Một cơ quan thuộc hệ tiêu hóa, còn gọi là bao tử.", "bao tử", "ăn|tiêu hóa|đau", "“Đau bao tử” là cách nói quen thuộc của “đau dạ dày”."),
        ("mau", "Máu", "Chất lỏng lưu thông trong hệ tuần hoàn.", "huyết", "lấy|hiến|thử|hồng cầu", "Lấy máu để làm xét nghiệm."),
        ("mau-vat", "Mẫu", "Phần vật liệu được lấy để kiểm tra hoặc phân tích.", "bệnh phẩm|mẫu bệnh phẩm|mẫu xét nghiệm|bệnh phẩm xét nghiệm|mẫu thử", "bệnh phẩm|nước tiểu|xét nghiệm", "Một mẫu nước tiểu được gửi đến phòng xét nghiệm."),
        ("duong-di", "Đường đi", "Lối hoặc tuyến di chuyển giữa hai địa điểm.", "đường|lối đi", "đi|lối|đến|chỉ|cổng", "Hỏi đường đến phòng khám."),
        ("duong-an", "Đường glucose", "Trong ngữ cảnh đường huyết, từ này chỉ glucose trong máu.", "đường|glucose", "máu|đái tháo đường|glucose", "Đo đường huyết để biết lượng glucose trong máu."),
        ("ho-giup", "Hộ", "Làm giúp hoặc thay cho người khác.", "giùm", "hỏi|lấy|nhờ|xin|đăng ký", "Hỏi hộ người thân nghĩa là hỏi giúp người thân."),
        ("noi", "Nội", "Trong cụm “nội trú”, nội có nghĩa là ở trong.", "", "trú|bên trong", "Nội trú là ở lại điều trị tại cơ sở y tế."),
        ("ngoai", "Ngoại", "Trong cụm “ngoại trú”, ngoại có nghĩa là ở ngoài.", "", "trú|bên ngoài", "Ngoại trú là khám hoặc điều trị mà không nhập viện nội trú."),
        ("tru", "Trú", "Ở lại tại một nơi trong một khoảng thời gian.", "", "nội|ngoại", "Trong “nội trú”, trú mang nghĩa ở lại."),
        ("nhi", "Nhi", "Từ chỉ trẻ em trong tên chuyên khoa hoặc dịch vụ.", "", "khám|trẻ|khoa", "Khám Nhi nghĩa là khám cho trẻ em."),
        ("san", "Sản", "Trong sản khoa, từ này liên quan đến thai kỳ và sinh nở.", "", "khoa|phụ", "Khoa Sản là cách gọi ngắn của chuyên khoa sản."),
        ("da", "Da", "Lớp bao phủ bên ngoài cơ thể.", "", "ngứa|liễu|nổi mẩn", "Khoa Da liễu khám các vấn đề về da."),
        ("trieu-chung", "Triệu chứng", "Biểu hiện mà người bệnh cảm nhận và có thể mô tả.", "", "", "Buồn nôn là một triệu chứng."),
        ("chan-doan", "Chẩn đoán", "Quá trình người có chuyên môn xác định vấn đề sức khỏe dựa trên thông tin thăm khám và xét nghiệm khi cần.", "", "", ""),
        ("lam-sang", "Lâm sàng", "Liên quan đến việc trực tiếp hỏi, quan sát và thăm khám người bệnh.", "khám lâm sàng", "", "Bác sĩ hỏi về triệu chứng trong lúc khám lâm sàng."),
        ("can-lam-sang", "Cận lâm sàng", "Những kỹ thuật bổ sung thông tin cho việc thăm khám, như xét nghiệm hoặc chẩn đoán hình ảnh.", "dịch vụ cận lâm sàng", "", "Phiếu chỉ định cận lâm sàng có thể ghi xét nghiệm máu."),
    ]:
        add(uid, label, definition, aliases, "CLS" if uid == "can-lam-sang" else "", cues=cue, example=example)
    return rows
