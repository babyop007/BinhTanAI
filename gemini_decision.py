"""Gemini xếp hạng chủ đề hành chính. Câu hỏi, hồ sơ và nội dung tài liệu ở lại máy."""
from __future__ import annotations

import json
import os
import re
import threading
import time
import unicodedata
from pathlib import Path

import httpx

# Chỉ các cụm từ cố định dưới đây có thể ra khỏi ứng dụng.
TOPICS = {
    "Bảng giá dịch vụ": ("giá khám", "bảng giá mẫu", "bảng giá", "chi phí", "bao nhiêu tiền"),
    "Giờ làm việc": ("giờ làm việc", "giờ khám", "lịch làm", "mấy giờ", "giờ mở cửa"),
    "Giấy tờ khám BHYT": ("BHYT", "giấy tờ", "cần mang", "khám BHYT", "bảo hiểm y tế"),
    "Đặt khám YouMed": ("đặt khám", "đặt lịch", "YouMed", "book"),
    "Quy trình khám lần đầu": ("khám lần đầu", "quy trình khám", "các bước"),
    "Đi khám bệnh lần đầu cần làm gì": ("khám bệnh lần đầu", "lần đầu đi khám"),
    "Vị trí khoa sau khi đã khảo sát": ("vị trí khoa", "sơ đồ", "chỉ đường"),
}
INTENT_LABELS = {
    "hours": "Giờ làm việc và tiếp nhận",
    "cost": "Giá và chi phí",
    "book": "Đặt lịch trước",
    "contact": "Liên hệ bệnh viện",
    "insurance": "Giấy tờ khám bảo hiểm y tế",
    "steps": "Các bước khám lần đầu",
}
INTENT_CUES = {
    "hours": ("khung giờ tiếp nhận", "còn nhận bệnh", "giờ đón bệnh", "mở cửa tới lúc nào",
              "bắt đầu nhận bệnh", "làm việc đến khi nào", "bao giờ mở cửa", "giờ đóng cửa",
              "thời gian tiếp nhận", "giờ mở cửa", "giờ làm việc", "giờ khám", "mấy giờ"),
    "cost": ("tốn bao nhiêu", "hết bao nhiêu tiền", "mất bao nhiêu tiền", "phải trả bao nhiêu",
             "cần chuẩn bị bao nhiêu tiền", "mức phí", "bao nhiêu tiền", "chi phí", "viện phí", "bảng giá"),
    "book": ("lấy số trước", "giữ chỗ trước", "đăng ký từ xa", "đăng ký qua mạng", "lấy số online",
             "đặt hẹn trực tuyến", "đặt hẹn", "đặt lịch", "đặt khám", "đăng ký online"),
    "contact": ("muốn gọi cho bệnh viện", "số để gọi", "xin số tổng đài", "gọi số nào",
                "liên hệ bằng cách nào", "số liên lạc", "hotline", "số điện thoại", "liên hệ"),
    "insurance": ("đem gì khi khám bảo hiểm", "mang gì để dùng thẻ bảo hiểm",
                  "dùng thẻ bảo hiểm đi khám", "giấy tờ BHYT", "khám BHYT", "bảo hiểm y tế"),
    "steps": ("đi khám lần đầu làm gì trước", "chưa từng đến khám", "lần đầu tới khám",
              "lần đầu đi viện", "khám lần đầu", "thủ tục khám"),
}
_LOCK = threading.Lock()
_INFLIGHT = {}
_CACHE = {}
# Tối đa tám nhóm từ khóa khác nhau cùng lúc. Người hỏi trùng nhóm chờ chung một kết quả.
_PARALLEL = 8
_LIMIT = threading.BoundedSemaphore(_PARALLEL)
_LAST = {"lastDecision": "not_run", "calls": 0, "hits": 0}
_HTTP = None
_HTTP_LOCK = threading.Lock()


def transport():
    global _HTTP
    with _HTTP_LOCK:
        if _HTTP is None or _HTTP.is_closed:
            _HTTP = httpx.Client(limits=httpx.Limits(max_connections=_PARALLEL, max_keepalive_connections=_PARALLEL,
                                                     keepalive_expiry=45))
        return _HTTP


def close_transport():
    global _HTTP
    with _HTTP_LOCK:
        if _HTTP is not None:
            _HTTP.close()
            _HTTP = None


def _post(url, **kwargs):
    return transport().post(url, **kwargs)


def settings_dir() -> Path:
    return Path(os.getenv("BINHTAN_DATA") or Path(os.getenv("LOCALAPPDATA", Path.home())) / "BinhTanAI")


def _configured_source():
    # Mỗi lượt kiểm tra liên kết còn bật. Chỉ đọc khóa khi cần gọi API.
    if (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip():
        return "environment"
    try:
        if (settings_dir() / "gemini-claude-desk.enabled").is_file():
            keyfile = Path(os.environ["LOCALAPPDATA"]) / "Claude Desk" / "gemini-key.dpapi"
            return ("Claude Desk", keyfile.stat().st_mtime_ns)
    except (OSError, KeyError):
        return None
    return None


def _credentials():
    value = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if value:
        return value, "environment"
    # Chỉ dùng khóa khi hồ sơ này đã bật liên kết với Claude Desk.
    if not (settings_dir() / "gemini-claude-desk.enabled").is_file():
        return "", "disabled"
    try:
        import win32crypt
        protected = (Path(os.environ["LOCALAPPDATA"]) / "Claude Desk" / "gemini-key.dpapi").read_bytes()
        value = win32crypt.CryptUnprotectData(protected, None, None, None, 1)[1].decode("utf-8").strip()
        if value.isascii() and value.isprintable() and " " not in value and len(value) > 20:
            return value, "Claude Desk"
    except Exception:
        # pywintypes.error khi Windows không mở được khóa của tài khoản khác.
        pass
    return "", "unavailable"


def gemini_key():
    return _credentials()[0]


def gemini_model():
    return (os.getenv("BVBT_GEMINI_MODEL") or "gemini-3.1-flash-lite").strip()


def gemini_status():
    key, source = _credentials()
    with _LOCK:
        info = dict(_LAST)
    return dict(configured=bool(key), source=source, model=gemini_model(), **info,
                envVar="GEMINI_API_KEY hoặc GOOGLE_API_KEY, BVBT_GEMINI_MODEL")


def _fold(text):
    s = unicodedata.normalize("NFD", text.lower().replace("đ", "d")).encode("ascii", "ignore").decode()
    return " " + " ".join(re.findall(r"[a-z0-9]+", s)) + " "


def matching_titles(q, hits):
    """Chỉ cho phép lựa chọn khớp tín hiệu độc lập nếu có tên chủ đề rõ."""
    words = _fold(q)
    return {hit["title"] for hit in hits
            if any(_fold(k) in words for k in TOPICS.get(hit["title"].removesuffix(" (dữ liệu mẫu)").strip(), ()))}


def _topics(q, hits, mode):
    if mode != "patient" or not hits:
        return None
    text = _fold(q)
    keywords, options = [], []
    for index, hit in enumerate(hits[:3], 1):
        title = hit["title"].removesuffix(" (dữ liệu mẫu)").strip()
        if title not in TOPICS or hit.get("audience") not in ("patient", "both"):
            return None
        options.append((index, title))
        keywords.extend(word for word in TOPICS[title] if _fold(word) in text and word not in keywords)
    return (tuple(keywords), tuple(options)) if keywords else None


def _select(model, key, terms, choices, purpose):
    if not re.fullmatch(r"gemini-[A-Za-z0-9.-]+", model):
        return "error", 0, "model"
    task = ("Phân loại yêu cầu hành chính. Chọn một ý người dùng đang muốn hỏi. "
            "Không chọn chủ đề có ghi 'loại'. Từ khóa 'hỏi' là yêu cầu hiện tại. "
            if purpose == "intent" else "Chọn đúng một mục hành chính phù hợp nhất với các từ khóa. ")
    prompt = (task +
              "Trả JSON có trường index là số thứ tự mục phù hợp. Nếu không phù hợp, trả 0. "
              "Không trả văn bản khác.\n"
              + json.dumps({"keywords": terms, "options": choices}, ensure_ascii=False))
    config = {"temperature": 0, "maxOutputTokens": 128, "responseMimeType": "application/json",
              "responseSchema": {"type": "OBJECT", "properties": {"index": {"type": "INTEGER"}},
                                 "required": ["index"]}}
    if model.startswith("gemini-2.5-flash"):
        config["thinkingConfig"] = {"thinkingBudget": 0}
    try:
        response = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": key},
                              json={"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                                    "generationConfig": config}, timeout=httpx.Timeout(6, connect=3),
                              follow_redirects=False)
        if response.status_code != 200:
            return "error", 0, "HTTP " + str(response.status_code)
        c = response.json()["candidates"][0]
        if c.get("finishReason") != "STOP":
            return "error", 0, "incomplete"
        parsed = json.loads("".join(p.get("text", "") for p in c["content"]["parts"] if not p.get("thought")))
        choice = parsed["index"]
        if type(choice) is not int or not 0 <= choice <= len(choices):
            return "error", 0, "invalid_index"
        return ("answer", choice, "matched") if choice else ("abstain", 0, "no_match")
    except (httpx.HTTPError, OSError, ValueError, IndexError, AttributeError, KeyError, TypeError):
        return "error", 0, "unavailable"


def gemini_decide(question: str, passages: list[dict], mode: str) -> dict:
    return _decision(_topics(question, passages, mode), "document")


def intent_decision(phrases, excluded, mode):
    # Không chấp nhận chuỗi tùy ý, kể cả khi gọi từ một bộ phân tích khác.
    allowed = {s for cues in INTENT_CUES.values() for s in cues}
    evidence = tuple("hỏi " + p for p in phrases if p in allowed)
    if not evidence or mode != "patient":
        return _decision(None, "intent")
    evidence += tuple("loại " + INTENT_LABELS[i] for i in sorted(excluded) if i in INTENT_LABELS)
    options = tuple(enumerate(INTENT_LABELS.values(), 1))
    return _decision((evidence, options), "intent")


def _decision(fields, purpose):
    model = gemini_model()
    def outcome(decision, index=0, reason="", cached=False, used=False):
        return {"used": used, "decision": decision, "index": index, "purpose": purpose,
                "reason": reason, "cached": cached, "model": model}

    if not fields:
        return outcome("local")
    source = _configured_source()
    if not source:
        return outcome("unconfigured")
    # Đồng bộ theo chủ đề, không chia sẻ câu hỏi, câu trả lời hoặc trạng thái của người dùng.
    tag = (source, model, purpose, *fields)
    with _LOCK:
        entry = _CACHE.get(tag)
        if entry and entry[0] > time.monotonic():
            _LAST["hits"] += 1
            return outcome(*entry[1], cached=True, used=entry[2])
        event = _INFLIGHT.get(tag)
        leader = event is None
        if leader:
            event = _INFLIGHT[tag] = threading.Event()
    if not leader:
        event.wait(timeout=8)
        with _LOCK:
            entry = _CACHE.get(tag)
            if entry and entry[0] > time.monotonic():
                _LAST["hits"] += 1
                return outcome(*entry[1], cached=True, used=entry[2])
        return outcome("error", reason="timeout")
    requested = False
    result = ("error", 0, "busy")
    try:
        key = gemini_key()
        if not key:
            result = ("unconfigured", 0, "unavailable")
        elif _LIMIT.acquire(timeout=0.25):
            try:
                requested = True
                result = _select(model, key, *fields, purpose)
            finally:
                _LIMIT.release()
    finally:
        with _LOCK:
            if requested:
                _LAST["calls"] += 1
                metric = purpose + "Calls"
                _LAST[metric] = _LAST.get(metric, 0) + 1
                _LAST.update(lastDecision=result[0], lastResult=result[2], lastPurpose=purpose)
            if len(_CACHE) >= 128:
                del _CACHE[next(iter(_CACHE))]
            ttl = 300 if result[0] in ("answer", "abstain") else 12
            _CACHE[tag] = (time.monotonic() + ttl, result, requested)
            _INFLIGHT.pop(tag).set()
    return outcome(*result, used=requested)
