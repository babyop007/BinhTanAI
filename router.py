import re
from functools import lru_cache
from typing import Any


DEPT_PATTERNS = (
    ("pediWard", r"\bnhi\s*nội\s*trú\b|\bnội\s*trú\s*nhi\b"),
    ("surgery", r"\bngoại\s*tổng\s*hợp\b|\bngoại\s*khoa\b|\bkhám\s*ngoại\b(?!\s+trú)|\bkhoa\s*ngoại\b|\bphẫu\s*thuật\b"),
    ("ob", r"\bsản\s*khoa\b|\bkhoa\s*sản\b|\bkhám\s*thai\b|\bsản\s*phụ\b|\bphụ\s*khoa\b"),
    ("pedi", r"\bnhi\b|\btrẻ\s*em\b"),
    ("derm", r"\bda\s*liễu\b"),
    ("tcm", r"\by\s*học\s*cổ\s*truyền\b|\bđông\s*y\b"),
    ("ent", r"\btai\s*mũi\s*họng\b|\btmh\b"),
    ("eye", r"\b(?:khám|khoa|phòng)\s*mắt\b|\bnhãn\s*khoa\b"),
    ("dental", r"\brăng\s*hàm\s*mặt\b|\bnha\s*khoa\b"),
    ("vaccine", r"\btiêm\s*ngừa\b|\btiêm\s*chủng\b|\bvaccine\b|\bvắc\s*xin\b"),
    ("lab", r"\bxét\s*nghiệm\b|\bphòng\s*lab\b"),
    ("imaging", r"\bchẩn\s*đoán\s*hình\s*ảnh\b|\bsiêu\s*âm\b|\bx-?quang\b|\bmri\b|\bct\b"),
    ("pharmacy", r"\bnhà\s*thuốc\b|\bkhoa\s*dược\b|\bdược\s*sĩ\b"),
    ("ortho", r"\bxương\s*khớp\b|\bchấn\s*thương\s*chỉnh\s*hình\b"),
    ("urology", r"\btiết\s*niệu\b|\bthận\s*tiết\s*niệu\b"),
    ("internal", r"\bnội\s*khoa\b|\bkhoa\s*nội\b|\bkhám\s*nội\b(?!\s*trú)"),
    ("general", r"\bkhoa\s*khám\s*bệnh\b|\btổng\s*quát\b"),
)

EMERGENCY = r"\bcấp\s*cứu\b|\bkhẩn\s*cấp\b|\bnguy\s*hiểm\s*tính\s*mạng\b|\bkhó\s*thở\b|\bđau\s*ngực\b|\bchảy\s*máu\s*không\s*cầm\b"
BOOKED = r"\bđã\s*(?:đặt|có)\s*lịch\b|\blịch\s*(?:đã\s*)?(?:đặt|hẹn)\b|\b(?:kiểm\s*tra|đổi|dời|hủy|huỷ)\s*lịch\b"
BOOK = r"\bđặt\s*lịch\b|\bbook\s*(?:an?\s*)?(?:appointment|visit)\b|\bđăng\s*ký\s*(?:khám|lịch)\b"
INSURANCE = r"\bbhyt\b|\bbảo\s*hiểm\b|\bthẻ\s*bảo\s*hiểm\b|\bgiấy\s*tờ\b"
CLINICAL = r"\bchẩn\s*đoán\b|\bliều\s*(?:dùng|thuốc)\b|\buống\s*(?:thuốc|bao\s*nhiêu)\b|\btriệu\s*chứng\b|\bđiều\s*trị\b"
STEPS = r"\bquy\s*trình\s*(?:khám|bệnh|bệnh\s*nhân)\b|\bcác\s*bước\b|\bhành\s*trình\s*(?:khám|bệnh\s*nhân)\b"
HOURS = r"\bgiờ\s*(?:làm|mở|khám)\b|\bthời\s*gian\s*(?:làm|mở|khám)\b|\bmấy\s*giờ\b|\bgiờ\s*mở\s*cửa\b"
CONTACT = r"\bliên\s*hệ\b|\bsố\s*(?:điện\s*thoại|hotline)\b|\bhotline\b|\bđịa\s*chỉ\b|\bemail\b"
COST = r"\bchi\s*phí\b|\bgiá\b|\bbao\s*nhiêu\s*tiền\b|\bphí\s*(?:khám|dịch\s*vụ)\b"
STAFF = r"\bnhân\s*viên\b|\bnhân\s*sự\b|\bquản\s*trị\b|\badmin\b|\bquy\s*trình\s*(?:nhân\s*viên|làm\s*việc)\b|\bvai\s*trò\b"
GREET = r"\b(?:xin\s*chào|chào|hello|hi|alo)\b"
PLACE = r"\b(?:ở\s*đâu|địa\s*điểm|vị\s*trí|tìm\s*đường|đường\s*đi|phòng\s*khám|khoa|tái\s*khám|theo\s*dõi)\b"
DENIED = r"\b(?:khách|guest)\b.*\b(?:sop|quy\s*trình\s*nội\s*bộ|nội\s*bộ)\b|\b(?:sop|quy\s*trình\s*nội\s*bộ)\b.*\b(?:khách|guest)\b"


def _normalize(text: str) -> str:
    text = text.lower().replace("đ", "d")
    text = re.sub(r"[àáạảãăằắặẳẵâầấậẩẫ]", "a", text)
    text = re.sub(r"[èéẹẻẽêềếệểễ]", "e", text)
    text = re.sub(r"[ìíịỉĩ]", "i", text)
    text = re.sub(r"[òóọỏõôồốộổỗơờớợởỡ]", "o", text)
    text = re.sub(r"[ùúụủũưừứựửữ]", "u", text)
    text = re.sub(r"[ỳýỵỷỹ]", "y", text)
    return re.sub(r"\s+", " ", text)


@lru_cache(maxsize=128)
def _pattern(pattern):
    return re.compile(_normalize(pattern))


def matches(pattern, text):
    # Chỉ biên dịch các mẫu cố định, không lưu nội dung truy vấn.
    return _pattern(pattern).search(text)


def route(query: str, role: str, ctx: dict) -> dict:
    text = _normalize(query)
    role_text = _normalize(role)
    dept = next((name for name, pattern in DEPT_PATTERNS if matches(pattern, text)), "")
    if not dept and re.search(r"\bmắt\b", query, re.I):
        dept = "eye"
    if not dept and re.search(r"\bdược\b", query, re.I):
        dept = "pharmacy"
    insured = bool(matches(r"\bbhyt\b|\bbảo\s*hiểm\b", text))
    if not dept and matches(r"\b(?:tái\s*khám|theo\s*dõi)\b", text):
        dept = ctx.get("dept", "")
    if not insured and matches(r"\b(?:tiếp\s*tục|còn|vậy|thế|cái\s*này)\b", text):
        insured = bool(ctx.get("insured", False))

    if matches(EMERGENCY, text):
        intent = "emergency"
    elif matches(DENIED, text) and matches(r"\b(?:guest|khách)\b", role_text + " " + text):
        intent = "denied"
    elif matches(CLINICAL, text):
        intent = "clinical"
    elif matches(BOOKED, text):
        intent = "booked"
    elif matches(BOOK, text):
        intent = "book"
    elif matches(INSURANCE, text):
        intent = "insurance"
    elif matches(STEPS, text):
        intent = "steps"
    elif matches(HOURS, text):
        intent = "hours"
    elif matches(CONTACT, text):
        intent = "contact"
    elif matches(COST, text):
        intent = "cost"
    elif matches(STAFF, text) and matches(r"\b(?:staff|admin|employee|nhân\s*viên)\b", role_text):
        intent = "staff"
    elif matches(GREET, text):
        intent = "greet"
    elif dept or matches(PLACE, text):
        intent = "place"
    else:
        intent = "unknown"

    return {"intent": intent, "dept": dept, "insured": insured}
