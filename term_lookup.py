"""Tra cứu từ ngữ bệnh viện bằng cụm từ có chỉ mục trong MongoDB."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import cached_property

import claude_store as store
from catalog import DEPTS
from clinic_layers import fold
from term_data import MAX_WORDS

MEANING = re.compile(
    r"\b(?:la (?:cai |chu |ten |tu |benh |viet tat cua |nghia )?gi|la sao|nghia (?:cua|la|gi)|"
    r"co nghia|y nghia|giai (?:thich|nghia|dap thuat ngu)|dinh nghia|hieu the nao|"
    r"the nao la|la nhu the nao|viet tat|viet day du|ten day du|tra (?:nghia|tu|thuat ngu)|"
    r"tu dien|nghia tung tu|tung tu|phan biet|so sanh|khac (?:nhau|gi|voi|biet)|"
    r"la viet gon|viet gon cua|nghia sao|what is)\b"
)
ACTION = re.compile(
    r"\b(?:thu tuc|quy trinh|can mang|can chuan bi|cac buoc|lam sao de|"
    r"kham khoa nao|kham o dau|o dau|gia bao nhieu|bao nhieu tien|may gio|so dien thoai)\b"
)
# Chỉ cho phép giải thích khái niệm. Không dùng từ điển diễn giải tình trạng cá nhân.
PERSONAL = re.compile(
    r"\b(?:lieu (?:dung|uong|thuoc|bao nhieu)|ke (?:don|toa)|xin (?:toa|don) thuoc|"
    r"thuoc gi|can dung thuoc|uong (?:thuoc|may|bao nhieu|gi)|may vien|nen uong|"
    r"benh gi|co phai (?:benh|bi)|"
    r"chan doan (?:cho|giup|toi|benh)|(?:doc|giai thich|xem|danh gia|phan tich|hieu) "
    r"(?:giup |ho )?(?:ket qua|chi so) (?:cua|nay|nay giup|xet nghiem cua)|"
    r"ket qua (?:cua|xet nghiem cua|cua con)|nguy hiem khong|co sao khong|"
    r"nen dieu tri|cach dieu tri|chua the nao|nho doc ket qua)\b"
)
FOLLOW = re.compile(r"^(?:con |the |vay )?.{1,60} (?:thi sao|thi the nao|thi la sao)$")
NEGATIVE = re.compile(r"\b(?:khong|ko|khong he|chang|chua|het|khong con|dau co|phu nhan) "
                      r"(?:(?:bi|co|thay|con|dau hieu|trieu chung) )*$")
GLOSSARY_NOTE = "Từ điển tham khảo, chưa được bệnh viện phê duyệt."
CHIPS = {
    "insurance": "Khám BHYT cần giấy tờ gì?", "admit": "Thủ tục nhập viện",
    "discharge": "Thủ tục xuất viện", "follow": "Hướng dẫn tái khám",
    "first": "Thủ tục khám lần đầu", "results": "Quy trình nhận kết quả",
    "med": "Quy trình nhận thuốc", "book": "Đặt lịch khám", "copy": "Thủ tục sao lục bệnh án",
    "transfer": "Thủ tục chuyển tuyến", "lab": "Phòng xét nghiệm ở đâu?",
}


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


def _compatible(given, form):
    """Không dấu có thể khớp nhiều nghĩa. Dấu đã gõ là bằng chứng để loại nghĩa sai."""
    return len(given) == len(form) and all(
        a == b or a.isascii() and fold(b) == a for a, b in zip(given, form)
    )


@dataclass
class Match:
    start: int
    end: int
    options: list[dict]
    negative: bool = False
    disambiguated: bool = False

    @property
    def one(self):
        return self.options[0] if len(self.options) == 1 else None


def _resolve(options, context):
    if len(options) <= 1:
        return options
    points = [sum(len(c.split()) for c in doc["cues"] if f" {fold(c)} " in context)
              for doc in options]
    return sorted((d for d, n in zip(options, points) if n == max(points)), key=lambda d: d["id"])


def _matches(tokens, plain, single=False):
    spans = {}
    for i in range(len(tokens)):
        for end in range(i + 1, min(i + MAX_WORDS, len(tokens)) + 1):
            spans.setdefault(" ".join(plain[i:end]), []).append((i, end))
    viable = {}
    for doc in store.find_terms(set(spans)):
        for form in [doc["term"], *doc["abbreviations"], *doc["aliases"]]:
            for i, j in spans.get(fold(form), ()):
                if _compatible(tokens[i:j], words(form)):
                    viable.setdefault((i, j), {})[doc["id"]] = doc
    if single:
        # Chỉ phân tách khi các thành phần đều có nghĩa. “Y tế” vẫn là một từ.
        for i, j in sorted(viable, key=lambda ij: ij[0] - ij[1]):
            reachable = {i}
            for pos in range(i, j):
                if pos in reachable:
                    reachable.update(end for end in range(pos + 1, j + 1)
                                     if (pos, end) != (i, j) and (pos, end) in viable)
            if j in reachable:
                del viable[i, j]
    # Ưu tiên cụm đầy đủ, ví dụ “hồ sơ bệnh án” trước “hồ sơ”.
    result, occupied = [], set()
    for i, j in sorted(viable, key=lambda ij: (ij[0] - ij[1], ij[0])):
        if occupied.intersection(range(i, j)):
            continue
        # Không để từ ở xa hoặc chính cụm cần tra làm bằng chứng tự chọn nghĩa.
        radius = 10 if len(tokens) <= 16 else 4
        context = " " + " ".join(plain[max(0, i-radius):i] + ["_"] + plain[j:j+radius]) + " "
        candidates = list(viable[i, j].values())
        if any(not t.isascii() for t in tokens):
            exact = [d for d in candidates if any(
                tokens[i:j] == words(s) for s in [d["term"], *d["aliases"], *d["abbreviations"]])]
            candidates = exact or candidates
        # “ơi” viết không dấu là cách gọi phổ biến. Cần thêm ngữ cảnh để hiểu là ói.
        if tokens[i:j] == ["oi"] and not re.search(r"\b(bi|non|buon|muon|mac|hay|dang|be|tre) $", " ".join(plain[:i]) + " "):
            continue
        options = _resolve(candidates, context)
        before = " ".join(plain[max(0, i-6):i]) + " "
        neg = bool(NEGATIVE.search(before)) and not before.endswith("khong chi ")
        result.append(Match(i, j, options, neg, len(candidates) > 1 and len(options) == 1))
        occupied.update(range(i, j))
    return sorted(result, key=lambda m: m.start)


def _ask_again(options, ctx):
    labels = list(dict.fromkeys(doc["term"] for doc in options))
    if labels:
        title = "Bạn muốn hỏi nghĩa nào?"
        body = "Cụm từ này có thể được hiểu theo nhiều cách. Bạn chọn " + " hoặc ".join(f"“{v}”" for v in labels) + " nhé."
        chips = [v + " là gì?" for v in labels[:4]]
    else:
        title = "Chưa tìm thấy nghĩa phù hợp"
        body = "Bạn hãy ghi đầy đủ thuật ngữ hoặc thêm vài từ xung quanh nó. Vui lòng bỏ tên, mã hồ sơ và thông tin cá nhân."
        chips = ["BHYT là gì?", "CĐHA là gì?", "Phân biệt nội trú và ngoại trú"]
    return dict(intent="clarify", handledBy="glossary", resolved=False, title=title,
                text=body, actions=[], chips=chips, ctx=ctx)


def _definitions(docs, ctx):
    import knowledge_evidence
    knowledge_evidence.terms(docs, GLOSSARY_NOTE)
    source = docs[0]["sourceHref"] or docs[0]["sourceLabel"]
    lines, items, chips = [], [], []
    for doc in docs:
        label, abbr = doc["term"], doc["abbreviations"]
        # Đưa tên đầy đủ vào phần văn bản để dễ nghe bằng trình đọc của ứng dụng.
        name = label + (" (" + ", ".join(abbr[:3]) + ")" if abbr else "")
        line = f"{name} — {doc['definition']}"
        if len(docs) == 1 and doc["example"]:
            line += " " + doc["example"]
        lines.append(line)
        items.append({key: doc[key] for key in ("id", "term", "kind", "sourceLabel", "sourceHref")})
        if doc["flow"] in CHIPS:
            chips.append(CHIPS[doc["flow"]])
        if doc["dept"] in DEPTS:
            chips.append(DEPTS[doc["dept"]] + " ở đâu?")
    if len(docs) > 1:
        source = " · ".join(dict.fromkeys(d["sourceLabel"] for d in docs))
    sample = any(doc["sample"] for doc in docs)
    if sample:
        lines.append(GLOSSARY_NOTE)
    if len(docs) == 1 and docs[0]["dept"] in DEPTS:
        ctx["dept"] = docs[0]["dept"]
    ctx["glossary"] = True
    title = docs[0]["term"] if len(docs) == 1 else " · ".join(doc["term"] for doc in docs)
    return dict(intent="definition", handledBy="glossary", resolved=True, title=title,
                text="\n\n".join(lines), source=source, sample=sample, terms=items,
                chips=list(dict.fromkeys(chips))[:4], ctx=ctx, actions=[])


class Lookup:
    """Kết quả phân tách của một lượt. Không lưu câu hỏi hoặc nội dung hội thoại."""

    def __init__(self, q):
        self.tokens = words(q)
        self.plain = [fold(w) for w in self.tokens]
        self.text = " ".join(self.plain)
        self.split = "tung tu" in self.text
        # Chỉ đọc từ điển ngay nếu cần phân biệt chỉ số cá nhân hoặc câu hỏi bệnh.
        # Chỉ đường và thủ tục rõ ý không cần chờ MongoDB tra tất cả tổ hợp từ.
        self.clinical = bool(PERSONAL.search(self.text))
        if not self.clinical and re.search(r"\b\d+\b|\bcua (toi|minh|con|em|be)\b", self.text):
            self.clinical = bool(re.search(r"\b(chi so|ket qua|nong do|lieu|mg|mmol|mmhg)\b", self.text)
                                 or any(m.one and m.one["kind"] == "measure" for m in self.matches))
        if self.clinical and self.plain[-3:] == ["la", "benh", "gi"] and self.matches:
            m = self.matches[0]
            # “Cúm là bệnh gì?” chỉ hỏi nghĩa của một tên bệnh đã biết.
            if (m.one and m.one["kind"] == "condition" and m.start == 0
                    and self.plain[m.end:] == ["la", "benh", "gi"]):
                self.clinical = False

    @cached_property
    def matches(self):
        return _matches(self.tokens, self.plain, self.split)

    def glossary(self, ctx, previous=False):
        if self.clinical or re.search(r"\b(toi|minh|con|be) (dang )?bi\b", self.text):
            return None
        action = ACTION.search(self.text)
        if action:
            # Có thể hỏi nghĩa của chính từ “thủ tục” hoặc “quy trình”.
            # Nếu kèm một dịch vụ khác, để bộ xử lý thủ tục trả lời.
            term = self.matches[0].one if len(self.matches) == 1 else None
            if not (term and term["id"] in {"thu-tuc", "quy-trinh"} and MEANING.search(self.text)):
                return None
        whole = next((m for m in self.matches if m.start == 0 and m.end == len(self.tokens)), None)
        explicit = MEANING.search(self.text) or previous and FOLLOW.fullmatch(self.text)
        if not explicit:
            if not whole:
                return None
            is_short = any(self.text in map(fold, d["abbreviations"]) for d in whole.options)
            if not (is_short or len(whole.options) > 1 or whole.one["kind"] == "measure"):
                return None
        view = dict(dept=ctx["dept"], insured=ctx["insured"])
        docs, inferred = {}, []
        remaining = self.plain.copy()
        for m in self.matches:
            if not m.one:
                return _ask_again(m.options, view)
            docs[m.one["id"]] = m.one
            if m.disambiguated:
                inferred.append(m.one)
            remaining[m.start:m.end] = [""] * (m.end - m.start)
        # Không giải thích một từ chung thay cho một tên riêng chưa biết.
        residue = MEANING.sub(" ", " ".join(" ".join(remaining).split()))
        residue = re.sub(r"\b(phan tich|dich nghia|cach hieu|trong linh vuc|trong nganh|"
                         r"tim mach|tren giay|ngu canh|hoan canh|trong giay|trong phieu)\b", "", residue)
        for doc in inferred:
            for cue in doc["cues"]:
                residue = re.sub(r"\b" + re.escape(fold(cue)) + r"\b", "", residue)
        residue = re.sub(
            r"\b(?:xin|chao|hoi|giup|cho|minh|toi|em|ban|vui|long|nhe|a|oi|voi|"
            r"co|tu|cum|chu|viet|tat|nghia|cua|gi|la|sao|nao|the|nhu|hay|"
            r"va|hoac|thi|con|ve|giua|khac|nhau|o|trong|tren|duoc|hieu|su|"
            r"thuat ngu|y te|y khoa|benh vien|nganh y|y hoc|khai niem|vay|muon|the|nha|ha|"
            r"cho biet|noi ro|dong|bang|tieng viet|day du|thuong goi|theo|ten|"
            r"benh|chi so|xet nghiem|ket qua|khoa|phong|giay|phieu|viet day du|"
            r"noi|nay|do|biet|viet|tat|ngan gon|giai|thich|ngoai|tat ca|ghi|giay|dum|gium)\b", "", residue)
        if action and residue.strip():
            return None
        if not docs or residue.strip() or len(docs) > 5:
            return _ask_again([], view)
        if len(docs) > 1 and not self.split and not re.search(r"\b(va|voi|khac|so sanh|phan biet)\b", self.text):
            if len(inferred) == 1:
                return _definitions(inferred, view)
            for generic in ("xn", "xn-mau", "ket-qua", "phieu-ket-qua", "khoa", "kham", "bv", "benh", "y-te", "phieu", "phong"):
                if len(docs) > 1:
                    docs.pop(generic, None)
        return _definitions(list(docs.values()), view)

    def _render(self, for_guide):
        # Chỉ thay cụm đã xác định, tránh thêm các nghĩa khác vào câu tìm kiếm.
        result = list(self.tokens)
        for m in reversed(self.matches):
            d = m.one
            raw = " ".join(self.tokens[m.start:m.end])
            if not d:
                if for_guide and (m.negative or all(x["id"] != "ho" for x in m.options)):
                    result[m.start:m.end] = ["_"]
                continue
            if for_guide and (m.negative or d["kind"] in ("document", "person", "measure")
                              or d["id"] in {"ho-giup", "mat-vung", "mat-dong-tu", "mat-ngu"}):
                result[m.start:m.end] = ["_"]
                continue
            if m.negative or not d["routeAs"] or fold(raw) == fold(d["routeAs"]):
                continue
            if d["id"] == "sieu-am" and raw == "sa" and not re.search(r"\b(phong|khoa|bung|tim|thai|chi dinh|o dau|di)\b", self.text):
                continue
            if d["id"] in {"dept-pedi", "dept-pediWard"} and "nhi" in fold(raw).split():
                continue
            if d["id"] == "lay-so" and self.text.startswith(("lay so dien thoai", "lay so dt")):
                continue
            result[m.start:m.end] = [d["routeAs"]]
        return " ".join(result)

    def unclear(self, ctx):
        for m in self.matches:
            if m.one or m.negative:
                continue
            ids = {x["id"] for x in m.options}
            if "lay-mau" in ids or "ecg" in ids:
                return _ask_again(m.options, dict(dept=ctx["dept"], insured=ctx["insured"]))
        return None

    def rephrase(self):
        return self._render(False)

    def guide(self):
        return self._render(True)

    def symptom(self):
        candidates = [m for m in self.matches if m.one and m.one["condition"] and not m.negative]
        if not candidates:
            return None
        return max(candidates, key=lambda m: m.end - m.start).one

    def negated(self):
        return any(m.negative and any(x["condition"] for x in m.options) for m in self.matches)
