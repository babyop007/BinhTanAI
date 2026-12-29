"""Hiểu cách nói tắt, đính chính, phủ định và yêu cầu hành chính bằng tiếng Việt."""
import re
import unicodedata
from dataclasses import dataclass
from clinic_layers import fold
from gemini_decision import INTENT_LABELS, INTENT_CUES, intent_decision

_CANONICAL = {
    "hours": "Giờ làm việc", "cost": "Chi phí khám bệnh", "book": "Đặt lịch khám",
    "contact": "Số điện thoại bệnh viện", "insurance": "Khám BHYT cần giấy tờ gì?",
    "steps": "Thủ tục khám lần đầu",
}
_SIMPLE = {"giờ làm việc", "giờ khám", "mấy giờ", "bao nhiêu tiền", "chi phí", "viện phí",
           "bảng giá", "đặt lịch", "đặt khám", "đăng ký online", "hotline", "liên hệ",
           "số điện thoại", "giấy tờ BHYT", "khám BHYT", "bảo hiểm y tế", "khám lần đầu", "thủ tục khám"}
_CUES = sorted(((fold(s), s, intent) for intent, phrases in INTENT_CUES.items() for s in phrases),
               key=lambda item: -len(item[0]))
_NEGATIVE = re.compile(r"\b(?:khong|ko|k|dung|khoi|chang)(?: (?:co|phai|dinh|muon|can|hoi|xem|ve|biet|dat|xin|tim|tra))* $")
_PROTECTED = re.compile(
    r"\b(?:trieu chung|thuoc|ket qua|chan doan|cap cuu|benh gi|noi bo|nhan vien|"
    r"dat lai|da dat|huy lich|doi lich|doi hen|ma hen|dang o|cong chinh|chi duong|"
    r"khoa|phong|tai kham|(?<!lan )dau|sot|o dau|lau|tang|nghia la|la gi|viet tat|tiep theo)\b")
_CORRECTION = re.compile(r"\b(?:nham|dinh chinh|y (?:toi|minh|em|tui) la|thay vi|chi (?:can|hoi|muon))\b")
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True)
class Intent:
    primary: str = ""
    canonical: str = ""
    decision: dict | None = None
    ask: tuple = ()


def normalize(q):
    """Giữ dấu và số nhà. Chỉ chuẩn hoá các mẫu có ngữ cảnh rõ."""
    text = unicodedata.normalize("NFC", q).strip()
    text = re.sub(r"(?i)\b(là|la|nghĩa|nghia)\s+(?:j|zì|gì|gìi)\b", r"\1 gì", text)
    text = re.sub(r"(?i)\b(mún|mun)\s+(?=đi|di|tới|toi|đến|den|đặt|dat|qua|sang)", "muốn ", text)
    text = re.sub(r"(?i)\b(viết|viet)\s+(?:tắt|tat)\s+(?:của|cua)\s+j\b", r"\1 tắt của gì", text)
    s = fold(text)
    if not re.search(r"\b(?:khong|ko|k|ha|a)$", s):
        return text
    # Không lấy giả định trong câu hỏi làm định nghĩa của một chữ viết tắt.
    check = re.fullmatch(r"(?:(?:cho minh hoi|xin hoi|cho hoi) )?([a-z]{2,9}) (?:co phai la|la) .+ (?:dung|phai|co phai) (?:khong|ko|k)", s)
    if not check:
        check = re.fullmatch(r"(?:(?:cho minh hoi|xin hoi|cho hoi) )?([a-z]{2,9}) co phai la .+ (?:khong|ko|k)", s)
    if check and check[1] in {"bhyt","cccd","cdha","xn","tmh","rhm","bhxh","dtd","ct","mri","ecg","vneid"}:
        return check[1] + " là gì?"
    floor = re.fullmatch(r"((?:khoa|phong|nha thuoc|quay) .{1,50}?) (?:nam |co phai )?(?:o |tai )?(?:tang|lau) \d+(?: (?:dung|phai|co phai))? (?:khong|ko|k|ha|a)", s)
    if floor and not re.search(r"\b(?:den|sang|toi|cong|tu|qua)\b",floor[1]):
        words = list(_WORD.finditer(text))
        n = len(floor[1].split())
        if 0 < n <= len(words):
            return text[:words[n-1].end()] + " ở đâu?"
    return text


def administrative_intent(q, *, external):
    """Lọc ngay trên máy, không gửi câu gốc hay tên khoa cho mô hình."""
    s = fold(q)
    if not s or _PROTECTED.search(s) or re.search(r"\b(?:khong co|khong dung|mat the|hong co|ko co)\b", s):
        return Intent()
    occupied, hits = [], []
    for phrase, label, topic in _CUES:
        if phrase not in s:
            continue
        for match in re.finditer(r"\b" + re.escape(phrase) + r"\b", s):
            i, j = match.span()
            if any(i < b and a < j for a,b in occupied):
                continue
            occupied.append((i,j))
            before = s[:i]
            denied = bool(_NEGATIVE.search(before) or before.endswith("thay vi "))
            hits.append((i, label, topic, denied))
    if not hits:
        return Intent()
    hits.sort()
    excluded = {topic for _,_,topic,neg in hits if neg}
    active = [(p,t) for _,p,t,neg in hits if not neg]
    if not active:
        return Intent(ask=("Giờ làm việc","Đặt lịch khám","Chi phí khám bệnh"))
    if len(hits)>1 and _CORRECTION.search(s):
        latest = list(_CORRECTION.finditer(s))[-1]
        if latest[0] != "thay vi":
            after = [(p,t) for i,p,t,neg in hits if i >= latest.end() and not neg]
            if after:
                excluded |= {topic for _,topic in active if topic not in {t for _,t in after}}
                active = after
    topics = list(dict.fromkeys(t for _,t in active))
    if len(topics)>1:
        if re.search(r"\b(?:hay|hoac)\b", s):
            return Intent(ask=tuple(_CANONICAL[t] for t in topics))
        return Intent()
    if not excluded and all(p in _SIMPLE for p,t in active) and not _CORRECTION.search(s):
        return Intent()
    topic = topics[0]
    decision = None
    selected = topic
    if external:
        decision = intent_decision([p for p,_ in active], excluded - {topic}, "patient")
        if decision["decision"] == "answer":
            selected = list(INTENT_LABELS)[decision["index"] - 1]
        elif decision["decision"] == "abstain":
            return Intent(decision=decision, ask=(_CANONICAL[topic], "Liên hệ bệnh viện"))
    # Rattle đối chiếu chủ đề tại máy với ý do Gemini chọn.
    return Intent(topic, _CANONICAL[selected], decision)
