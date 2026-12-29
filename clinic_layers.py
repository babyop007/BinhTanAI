"""Các lớp dữ liệu truy vấn trực tiếp cho chatbot (không phải agent).

- departments: mỗi khoa gồm vai trò, vị trí, cách đến, đăng ký, giờ, giấy tờ, dịch vụ.
- locations: điểm đến (cổng, quầy tiếp nhận, từng khoa) kèm tên gọi khác để nhận diện.
- conditions: triệu chứng/bệnh thường gặp → nên đến khoa nào, làm gì trước/sau, giấy tờ,
  dấu hiệu cần đi Cấp cứu. Chỉ hướng dẫn hành chính, KHÔNG chẩn đoán, KHÔNG kê đơn.
- Tuyến đường lưu trong collection `edges` (từ, đến, số mét, xe lăn, chỉ dẫn).
Toàn bộ là DỮ LIỆU MẪU (sample=True), cần bệnh viện phê duyệt trước khi dùng thật.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from datetime import datetime, timedelta, timezone

from catalog import DEPTS, place

VN_TZ = timezone(timedelta(hours=7))
SAMPLE_NOTE = "Dữ liệu mẫu (chưa được bệnh viện phê duyệt)"
HOURS_SAMPLE = "Thứ Hai – Thứ Sáu: sáng 07:00–11:30, chiều 13:00–16:30 (dữ liệu mẫu; gọi 028 6679 6256 để xác nhận)"
DOCS_SAMPLE = ["Căn cước gắn chip hoặc VNeID (mẫu)", "Thẻ BHYT nếu có", "Giấy hẹn, phiếu chỉ định hoặc phiếu kết quả cũ nếu có"]


def _stamp() -> str:
    return datetime.now(VN_TZ).isoformat(timespec="seconds")


def fold(text: str) -> str:
    t = str(text or "").lower().replace("đ", "d")
    t = unicodedata.normalize("NFD", t)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


# ---- departments -----------------------------------------------------------------
_DEPT_EXTRA: dict[str, dict] = {
    "general": {"aliases": ["kham benh", "khoa kham benh", "kham tong quat", "kham lan dau", "kham benh tong hop"], "role": "Tiếp nhận người bệnh ngoại trú, khám tổng quát và định hướng chuyên khoa."},
    "internal": {"aliases": ["noi khoa", "khoa noi", "noi tong hop", "kham noi"], "role": "Khám và theo dõi các bệnh nội khoa (huyết áp, tiểu đường, dạ dày, hô hấp...)."},
    "surgery": {"aliases": ["ngoai tong hop", "khoa ngoai", "ngoai khoa"], "role": "Khám các vấn đề ngoại khoa: vết thương, khối u, thoát vị, tiêu hóa ngoại..."},
    "ob": {"aliases": ["san phu khoa", "san khoa", "phu khoa", "khoa san"], "role": "Khám thai, sản khoa và phụ khoa cho phụ nữ."},
    "pedi": {"aliases": ["kham nhi", "nhi dong", "khoa nhi", "nhi ngoai tru", "kham tre em"], "role": "Khám ngoại trú cho trẻ em."},
    "pediWard": {"aliases": ["nhi noi tru", "khoa nhi noi tru", "dieu tri nhi"], "role": "Điều trị nội trú cho trẻ em (cần chỉ định nhập viện)."},
    "derm": {"aliases": ["da lieu", "khoa da lieu", "kham da"], "role": "Khám các vấn đề về da, tóc, móng, dị ứng da."},
    "tcm": {"aliases": ["y hoc co truyen", "yhct", "dong y", "cham cuu"], "role": "Khám và điều trị theo y học cổ truyền, vật lý trị liệu."},
    "ent": {"aliases": ["tai mui hong", "tmh", "khoa tmh"], "role": "Khám tai, mũi, họng: đau họng, ù tai, nghẹt mũi, viêm xoang."},
    "eye": {"aliases": ["mat", "khoa mat", "nhan khoa", "kham mat"], "role": "Khám mắt: đỏ mắt, mờ mắt, viêm kết mạc, đo thị lực."},
    "dental": {"aliases": ["rang ham mat", "rhm", "nha khoa", "kham rang", "khoa rang"], "role": "Khám răng, hàm, mặt: đau răng, sâu răng, nhổ răng, chỉnh nha."},
    "vaccine": {"aliases": ["tiem chung", "tiem ngua", "tiem phong", "khu kham dich vu"], "role": "Tư vấn và tiêm vắc-xin cho trẻ em và người lớn."},
    "lab": {"aliases": ["xet nghiem", "khoa xet nghiem", "khu xet nghiem", "lay mau"], "role": "Thực hiện xét nghiệm máu, nước tiểu... theo chỉ định của bác sĩ."},
    "imaging": {"aliases": ["chan doan hinh anh", "cdha", "sieu am", "x quang", "chup ct", "chup mri"], "role": "Siêu âm, X-quang, CT... theo chỉ định của bác sĩ."},
    "pharmacy": {"aliases": ["nha thuoc", "quay thuoc", "nhan thuoc", "mua thuoc"], "role": "Cấp phát thuốc theo đơn hoặc bán thuốc dịch vụ."},
    "ortho": {"aliases": ["chan thuong chinh hinh", "chinh hinh", "khoa xương khớp", "xương khớp", "xuong khop"], "role": "Khám chấn thương, xương khớp, gãy xương, thoái hóa khớp."},
    "urology": {"aliases": ["ngoai tiet nieu", "tiet nieu", "khoa nam khoa", "than tiet nieu"], "role": "Khám các vấn đề tiết niệu, nam khoa."},
}

DEPARTMENTS_SEED: list[dict] = []
for _d, _label in DEPTS.items():
    _p = place(_d)
    _ex = _DEPT_EXTRA.get(_d, {})
    DEPARTMENTS_SEED.append({
        "id": _d, "name": _label, "aliases": list(dict.fromkeys([_d, _label] + _ex.get("aliases", []))),
        "role": _ex.get("role", _p["description"]),
        "where": _p["where"], "arrival": _p["description"],
        "registration": "Gọi 028 3754 1785 để đặt lịch tiêm và xác nhận giấy tờ." if _d == "vaccine" else "Đăng ký tại quầy tiếp nhận sảnh chính (hoặc đặt qua YouMed), nhận phiếu ghi tên khoa và phòng.",
        "hours": HOURS_SAMPLE, "documents": DOCS_SAMPLE,
        "services": [_p["description"]],
        "sourceLabel": SAMPLE_NOTE, "sourceHref": "/", "sample": True, "updated": _stamp(),
    })

# ---- locations -------------------------------------------------------------------
LOCATIONS_SEED: list[dict] = [
    {"id": "cong-chinh", "name": "Cổng chính", "aliases": ["cong chinh", "cong 1", "cong vao", "sanh chinh", "cua chinh"], "kind": "entrance", "dept": "", "where": "809 Hương Lộ 2, phường Bình Trị Đông, TP.HCM", "note": "Lối vào chính của bệnh viện; bàn hướng dẫn và bảo vệ ở gần cổng.", "sample": True, "updated": _stamp()},
    {"id": "quay-tiep-nhan", "name": "Quầy tiếp nhận", "aliases": ["quay tiep nhan", "quay dang ky", "ban tiep nhan", "quay thu ngan", "sanh chinh"], "kind": "counter", "dept": "", "where": "Sảnh chính, bên phải sau cổng chính", "note": "Đăng ký khám, nhận phiếu, hỏi giấy tờ và hướng dẫn tiếp theo.", "sample": True, "updated": _stamp()},
]
for _dep in DEPARTMENTS_SEED:
    LOCATIONS_SEED.append({
        "id": "khoa:" + _dep["id"], "name": _dep["name"],
        "aliases": [a for a in _dep["aliases"] if a != _dep["id"]] + ["khoa " + fold(_dep["name"])],
        "kind": "department", "dept": _dep["id"], "where": _dep["where"], "note": _dep["arrival"],
        "sample": True, "updated": _stamp(),
    })

# ---- conditions (triệu chứng/bệnh → khoa, việc cần làm) ---------------------------
_ROUTINE_DOCS = DOCS_SAMPLE
_STEPS_DEFAULT = ["Đăng ký tại quầy tiếp nhận sảnh chính (hoặc đặt qua YouMed), nhận phiếu ghi khoa và phòng.", "Đến khoa theo phiếu, theo dõi lượt gọi.", "Nếu bác sĩ chỉ định xét nghiệm/chẩn đoán hình ảnh, đến khu ghi trên phiếu rồi quay lại khoa.", "Thanh toán và nhận thuốc tại Nhà thuốc nếu có đơn."]

def _cond(cid, name, aliases, dept, triage="routine", symptoms=None, steps=None, urgent=None, staff=False):
    return {
        "id": "cond-" + cid, "name": name, "aliases": aliases,
        "symptoms": symptoms or aliases, "triage": triage,
        "dept": dept, "deptName": DEPTS.get(dept, DEPTS["general"]),
        "steps": steps or _STEPS_DEFAULT, "documents": _ROUTINE_DOCS,
        "urgentSigns": urgent or ["Khó thở", "Đau ngực dữ dội", "Bất tỉnh, co giật", "Chảy máu nhiều không cầm"],
        "needsMedicalStaff": staff,
        "sourceLabel": SAMPLE_NOTE, "sourceHref": "/", "sample": True, "updated": _stamp(),
    }

CONDITIONS_SEED: list[dict] = [
    _cond("dau-bung", "Đau bụng", ["dau bung", "dau bao tu", "dau da day", "dau thuong vi", "dau quap", "dau bung duoi", "dau bung tren"], "general", symptoms=["đau bụng", "đau dạ dày", "đau thượng vị", "đau quặn"],
          urgent=["Đau dữ dội kéo dài, bụng cứng", "Nôn ra máu hoặc đi ngoài phân đen", "Sốt cao kèm đau bụng", "Bụng chướng, không đi tiêu được", "Choáng, da xanh, vã mồ hôi"]),
    _cond("dau-dau", "Đau đầu", ["dau dau", "nhuc dau", "dau nua dau", "dau dau keo dai"], "general", symptoms=["đau đầu", "nhức đầu", "đau nửa đầu"],
          urgent=["Đau đầu dữ dội đột ngột", "Yếu liệt tay chân, méo miệng, nói khó", "Co giật", "Sốt cao kèm cứng cổ"]),
    _cond("sot", "Sốt", ["sot", "bi sot", "sot cao", "cam sot", "nong sot"], "general", symptoms=["sốt", "sốt cao", "sốt xuất huyết", "cảm sốt"],
          urgent=["Sốt cao kèm co giật", "Khó thở", "Lơ mơ, khó đánh thức", "Sốt kéo dài nhiều ngày không hạ", "Chấm xuất huyết trên da, chảy máu chân răng"]),
    _cond("ho", "Ho", ["ho", "ho khan", "ho co dom", "ho keo dai", "ho ra mau"], "general", symptoms=["ho", "ho khan", "ho có đờm", "ho kéo dài"],
          urgent=["Khó thở", "Đau ngực", "Ho ra máu", "Môi tím tái"]),
    _cond("dau-hong", "Đau họng", ["dau hong", "viem hong", "kho nuot", "dau amidan", "viem amidan"], "ent", symptoms=["đau họng", "khó nuốt", "viêm họng", "viêm amidan"],
          urgent=["Khó thở", "Không nuốt được nước bọt", "Sưng cổ lan nhanh"]),
    _cond("chong-mat", "Chóng mặt, buồn nôn", ["chong mat", "buon non", "non", "oi", "say xe", "ngat xiu"], "internal", symptoms=["chóng mặt", "buồn nôn", "nôn", "ngất xỉu"],
          urgent=["Ngất xỉu", "Yếu liệt, nói khó", "Đau ngực", "Nôn ra máu"]),
    _cond("tieu-chay", "Tiêu chảy", ["tieu chay", "di ngoai nhieu", "di tieu chay", "dau bung di ngoai"], "internal", symptoms=["tiêu chảy", "đi ngoài nhiều lần"],
          urgent=["Đi ngoài ra máu hoặc phân đen", "Dấu hiệu mất nước: khát nhiều, tiểu ít, lơ mơ", "Sốt cao"]),
    _cond("tao-bon", "Táo bón", ["tao bon", "kho di tieu", "khong di tieu duoc"], "internal", symptoms=["táo bón", "khó đi tiêu"],
          urgent=["Đau bụng dữ dội, nôn nhiều", "Bụng chướng căng", "Đi ngoài ra máu"]),
    _cond("dau-lung", "Đau lưng", ["dau lung", "dau cot song", "dau lung duoi"], "ortho", symptoms=["đau lưng", "đau cột sống", "đau lưng dưới"],
          urgent=["Tiểu không kiểm soát", "Yếu liệt tay chân", "Tê vùng bẹn", "Đau sau chấm thương nặng"]),
    _cond("dau-khop", "Đau khớp", ["dau khop", "dau xuong khop", "thoai hoa khop", "dau khop goi", "dau vai", "dau co tay"], "ortho", symptoms=["đau khớp", "đau xương khớp", "thoái hóa khớp", "đau gối"],
          urgent=["Khớp sưng nóng đỏ nhiều", "Biến dạng sau chấn thương", "Sốt kèm đau khớp dữ dội"]),
    _cond("dau-rang", "Đau răng", ["dau rang", "sau rang", "nha khoa", "nhuc rang", "viem loi", "dau ham"], "dental", symptoms=["đau răng", "sâu răng", "nhức răng", "viêm lợi"],
          urgent=["Sưng mặt lan nhanh", "Khó há miệng", "Khó thở hoặc khó nuốt"]),
    _cond("dau-mat", "Đau mắt, đỏ mắt", ["dau mat", "do mat", "mo mat", "ngua mat", "viem ket mac", "chay nuoc mat"], "eye", symptoms=["đau mắt", "đỏ mắt", "mờ mắt", "ngứa mắt"],
          urgent=["Nhìn mờ đột ngột", "Đau nhức nhiều sau chấn thương", "Mất thị lực"]),
    _cond("u-tai", "Ù tai, đau tai", ["u tai", "dau tai", "nghe kem", "chay tai"], "ent", symptoms=["ù tai", "đau tai", "nghe kém"],
          urgent=["Chảy máu tai", "Chảy mủ tai kèm sốt", "Nghe kém đột ngột"]),
    _cond("di-ung", "Ngứa, dị ứng da", ["ngua", "di ung", "noi man", "me day", "man ngua", "viem da", "mun nhot", "mun trung ca"], "derm", symptoms=["ngứa", "dị ứng", "nổi mẩn", "mề đay", "mụn nhọt"],
          urgent=["Nổi mề đay toàn thân kèm khó thở", "Sưng môi, sưng lưỡi", "Chóng mặt, tụt huyết áp"]),
    _cond("vet-thuong", "Bỏng, vết thương", ["bong", "tray xuoc", "vet thuong", "bi thuong", "dut tay", "cut chan"], "surgery", symptoms=["bỏng", "trầy xước", "vết thương", "đứt tay"],
          urgent=["Chảy máu nhiều không cầm", "Bỏng rộng, bỏng sâu", "Vết thương sâu, chấm thương nặng"]),
    _cond("tre-em", "Trẻ em sốt, đau", ["tre em sot", "be sot", "be bi sot", "tre bi sot", "em be sot", "con bi sot", "be nho sot", "tre bi benh", "kham nhi", "tre ho", "tre tieu chay", "be bi dau", "tre quay khoc"], "pedi", symptoms=["trẻ sốt", "trẻ ho", "trẻ tiêu chảy", "trẻ quấy khóc"],
          urgent=["Trẻ co giật", "Khó thở", "Li bì, khó đánh thức", "Nôn nhiều, bỏ bú"]),
    _cond("thai-ky", "Phụ nữ mang thai", ["mang thai", "co thai", "bau", "kham thai", "thai dong", "dau bung khi mang thai"], "ob", symptoms=["mang thai", "khám thai", "có thai", "thai động"],
          urgent=["Ra huyết âm đạo", "Đau bụng dưới dữ dội", "Đau đầu nhiều, nhìn mờ", "Thai cử động bất thường"]),
    _cond("tieu-buot", "Tiểu buốt, tiểu nhiều", ["tieu buot", "tieu nhieu", "tieu ra mau", "tieu khong tu chu", "dau tiet nieu", "soi than"], "urology", symptoms=["tiểu buốt", "tiểu nhiều", "tiểu ra máu", "sỏi thận"],
          urgent=["Tiểu ra máu nhiều", "Sốt cao kèm đau hông lưng", "Không tiểu được"]),
    _cond("mat-ngu", "Mất ngủ, căng thẳng", ["mat ngu", "khong ngu duoc", "cang thang", "lo au", "tram cam", "stress"], "internal", symptoms=["mất ngủ", "căng thẳng", "lo âu", "trầm cảm"],
          urgent=["Có ý nghĩ tự làm hại bản thân", "Không ăn uống được nhiều ngày", "Mất kiểm soát hành vi"]),
    _cond("te-tay", "Tê tay, tê chân", ["te tay", "te chan", "te bi", "dau day than kinh", "thieu mau nao"], "internal", symptoms=["tê tay", "tê chân", "tê bì"],
          urgent=["Tê kèm yếu liệt", "Nói khó, méo miệng xuất hiện đột ngột", "Mất thăng bằng đột ngột"]),
    _cond("huyet-ap", "Huyết áp cao", ["huyet ap", "huyet ap cao", "tang huyet ap", "dau dau huyet ap", "do huyet ap"], "internal", symptoms=["huyết áp cao", "huyết áp", "tăng huyết áp"],
          urgent=["Huyết áp rất cao kèm đau đầu dữ dội", "Đau ngực, khó thở", "Yếu liệt, nói khó, nhìn mờ"]),
    _cond("tieu-duong", "Tiểu đường", ["tieu duong", "duong huyet", "tieu duong thai ky", "kham tieu duong"], "internal", symptoms=["tiểu đường", "đường huyết cao", "tiểu đường thai kỳ"],
          urgent=["Lơ mơ, hôn mê", "Thở nhanh sâu", "Co giật"]),
    _cond("dau-da-day", "Đau dạ dày, trào ngược", ["dau da day", "trao nguoc", "o nong", "o chua", "viem loet da day"], "internal", symptoms=["đau dạ dày", "trào ngược", "ợ nóng", "ợ chua"],
          urgent=["Nôn ra máu", "Đi ngoài phân đen", "Đau dữ dội vùng thượng vị"]),
    _cond("cam-cum", "Cảm cúm", ["cam cum", "bi cam", "cum", "nhuc moi", "ho sot"], "general", symptoms=["cảm cúm", "cảm", "cúm", "nhức mỏi"],
          urgent=["Khó thở", "Sốt cao kéo dài", "Đau ngực"]),
    _cond("sot-xuat-huyet", "Nghi sốt xuất huyết", ["sot xuat huyet", "muoi dot", "sot 3 ngay", "sot 5 ngay", "cham do tren da"], "internal", triage="priority", symptoms=["sốt xuất huyết", "muỗi đốt", "sốt nhiều ngày"],
          urgent=["Chảy máu chân răng, chảy máu mũi", "Đau bụng dữ dội", "Nôn nhiều", "Lơ mơ, tay chân lạnh"]),
    _cond("kham-suc-khoe", "Khám sức khỏe tổng quát", ["kham suc khoe", "kham tong quat", "tam soat", "kham dinh ky", "kham suc khoe dinh ky"], "general", symptoms=["khám sức khỏe", "khám tổng quát", "tầm soát", "khám định kỳ"],
          urgent=["Không có dấu hiệu cấp cứu; nếu có, đến Cấp cứu ngay"]),
    _cond("tiem-chung", "Tiêm chủng, tiêm ngừa", ["tiem chung", "tiem ngua", "tiem phong", "tiem vaccine", "tiem vacxin"], "vaccine", symptoms=["tiêm chủng", "tiêm ngừa", "tiêm vắc-xin"],
          steps=["Gọi 028 3754 1785 để đặt lịch tiêm và hỏi loại vắc-xin còn hàng.", "Chuẩn bị sổ tiêm chủng, căn cước hoặc giấy tờ tùy thân của trẻ.", "Đến Khu Khám bệnh Dịch vụ theo giờ hẹn (thứ Hai – Thứ Sáu, 6h–16h theo giới thiệu).", "Theo dõi sau tiêm theo hướng dẫn của nhân viên y tế."],
          urgent=["Sốt cao kéo dài, khó thở", "Nổi mẩn toàn thân", "Co giật"]),
    _cond("xet-nghiem", "Xét nghiệm", ["xet nghiem", "lay mau", "thu mau", "xn mau"], "lab", symptoms=["xét nghiệm", "lấy máu", "thử máu"],
          steps=["Mang phiếu chỉ định xét nghiệm của bác sĩ.", "Đến khu Xét nghiệm theo hướng dẫn ghi trên phiếu.", "Hỏi nhân viên về việc nhịn ăn/uống trước khi lấy mẫu nếu có.", "Hỏi thời gian và nơi nhận kết quả."],
          urgent=["Ngất xỉu khi lấy máu", "Chảy máu không cầm"]),
    _cond("sieu-am", "Siêu âm", ["sieu am", "sieu am bung", "sieu am tim"], "imaging", symptoms=["siêu âm"],
          steps=["Mang phiếu chỉ định siêu âm.", "Đến khu Chẩn đoán hình ảnh theo hướng dẫn trên phiếu.", "Hỏi nhân viên về việc nhịn ăn hoặc uống nước trước khi siêu âm.", "Nhận kết quả và quay lại khoa khám."],
          urgent=["Đau bụng dữ dội đột ngột", "Khó thở"]),
    _cond("x-quang", "X-quang, CT", ["x quang", "chup ct", "chup mri", "chup hinh", "chan doan hinh anh"], "imaging", symptoms=["X-quang", "chụp CT", "chụp MRI", "chẩn đoán hình ảnh"],
          steps=["Mang phiếu chỉ định của bác sĩ.", "Đến khu Chẩn đoán hình ảnh theo hướng dẫn.", "Tháo đồ kim loại, báo nhân viên nếu có thai.", "Hỏi thời gian nhận kết quả."],
          urgent=["Chấn thương nặng", "Khó thở, đau ngực"]),
    _cond("nhan-thuoc", "Nhận thuốc, mua thuốc", ["nhan thuoc", "mua thuoc", "nha thuoc", "quay thuoc", "mua thuoc dich vu"], "pharmacy", symptoms=["nhận thuốc", "mua thuốc", "nhà thuốc"],
          steps=["Hoàn tất thanh toán viện phí trước khi nhận thuốc.", "Đến Nhà thuốc (qua sảnh chính) và đưa đơn cho dược sĩ.", "Đối chiếu tên thuốc và hướng dẫn dùng với dược sĩ; hỏi lại nếu chưa rõ."],
          urgent=[""][:0], staff=False),
    _cond("kham-bhyt", "Khám BHYT", ["kham bhyt", "bhyt", "bao hiem y te", "kham bao hiem"], "general", symptoms=["khám BHYT", "bảo hiểm y tế"],
          steps=["Mang căn cước gắn chip hoặc VNeID và thẻ BHYT nếu chưa tra được trên căn cước.", "Đến khu đăng ký BHYT hoặc quầy tiếp nhận sảnh chính.", "Xuất trình giấy tờ, nhận phiếu ghi khoa và phòng.", "Theo dõi số thứ tự và thực hiện hướng dẫn của nhân viên."],
          urgent=["Không có dấu hiệu cấp cứu; nếu có, đến Cấp cứu ngay"]),
    _cond("dau-nguc", "Đau ngực", ["dau nguc", "tuc nguc", "nang nguc", "dau tim"], "general", triage="emergency", symptoms=["đau ngực", "tức ngực", "nặng ngực", "đau tim"],
          steps=["Đến Cấp cứu ngay hoặc gọi 028.3754.1784.", "Không tự lái xe; nhờ người thân đưa đi.", "Nếu đang ở trong bệnh viện, báo ngay cho nhân viên y tế gần nhất."],
          urgent=["Đau ngực dữ dội lan tay trái/hàm", "Vã mồ hôi, khó thở", "Ngất xỉu"]),
    _cond("kho-tho", "Khó thở", ["kho tho", "tho gap", "khong tho duoc", "hen suyen", "kho tho khi gang suc"], "general", triage="emergency", symptoms=["khó thở", "thở gấp", "hen suyễn"],
          steps=["Đến Cấp cứu ngay hoặc gọi 028.3754.1784.", "Ngồi thẳng, nới lỏng quần áo.", "Nếu có thuốc xịt hen theo đơn, dùng theo hướng dẫn đã được bác sĩ kê."],
          urgent=["Môi tím tái", "Không nói được thành câu", "Lơ mơ"]),
]


@lru_cache(maxsize=4096)
def _alias(alias):
    name = fold(alias)
    return name, " " + " ".join(name.split()) + " "


def _condition_query(doc: dict) -> list[str]:
    return [a for a in (doc.get("aliases") or []) if a]


def _valid_short_alias(alias, question):
    """Dấu trong 'hồ', 'hộ', 'ơi'… loại trừ khớp giả khi bỏ dấu."""
    risky = {"ho": "ho", "oi": "ói", "mat": "mắt", "non": "nôn", "bong": "bỏng",
             "bau": "bầu", "ngua": "ngứa", "cum": "cúm", "sot": "sốt"}
    if alias not in risky:
        return True
    tokens = re.findall(r"[^\W_]+", unicodedata.normalize("NFC", question.lower()))
    for i, word in enumerate(tokens):
        if word not in (alias, risky[alias]):
            continue
        before = fold(" ".join(tokens[max(i - 2, 0):i]))
        after = fold(" ".join(tokens[i+1:i+3]))
        if alias == "ho" and (re.match(r"(so|ten|khau|chieu|tro|dan|gia dinh)\b", after)
                              or re.search(r"\b(hoi|nho|lay|lam|xin|dang ky|nhan)$", before)):
            continue
        if alias == "oi" and word == "oi" and not re.search(r"\b(bi|non|buon|muon|mac|hay|dang|be|tre)$", before):
            continue
        if alias == "mat" and word == "mat" and not re.search(r"\b(khoa|kham|dau|nhuc|do|ngua|phong|ve)$", before):
            continue
        if alias == "ngua" and before.endswith(("tiem", "chich", "phong")):
            continue
        return True
    return False


def match_condition(question: str, conditions: list[dict]) -> dict | None:
    """Chọn bệnh/triệu chứng khớp nhất theo cụm từ dài nhất trong câu hỏi (đã bỏ dấu)."""
    q = " " + " ".join(re.findall(r"[a-z0-9]+", fold(question))) + " "
    best, best_len = None, 0
    for doc in conditions:
        for alias in _condition_query(doc):
            name, a = _alias(alias)
            if len(a) >= 4 and len(a) > best_len and a in q and _valid_short_alias(name, question):
                best, best_len = doc, len(a)
    return best


def match_location(question: str, locations: list[dict]) -> dict | None:
    q = " " + " ".join(re.findall(r"[a-z0-9]+", fold(question))) + " "
    best, best_len = None, 0
    for loc in locations:
        for alias in [loc["name"]] + list(loc.get("aliases") or []):
            name, a = _alias(alias)
            if len(a) >= 4 and len(a) > best_len and a in q and _valid_short_alias(name, question):
                best, best_len = loc, len(a)
    return best
