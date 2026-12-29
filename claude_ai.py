"""Bổ sung của Claude cho Bình Tân AI: RAG cục bộ, kho tri thức, chỉ đường, thống kê ẩn danh,
adapter tích hợp (LLM/OCR/STT/HIS/LIS/PACS/YouMed) và quy tắc tự xác nhận lịch hẹn.

Nguyên tắc: dữ liệu mẫu luôn dán nhãn "mẫu"; adapter ngoài chỉ chạy khi có biến môi trường,
chưa cấu hình trả 503 thay vì giả lập. Không thay thế các kiểm soát an toàn sẵn có của app.
"""
from __future__ import annotations

import hashlib
import heapq
import math
import os
import re
import sqlite3
import time
import unicodedata
from functools import lru_cache
from datetime import datetime, timezone, timedelta
from pathlib import Path

from fastapi import Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

import knowledge as k
import claude_store as store
import campus_atlas as atlas
import claude_verify as verify
import knowledge_evidence as evidence
from understanding import administrative_intent, normalize
from gemini_decision import matching_titles
from chat_reference import public_reads
from term_lookup import Lookup
from wayfinding import match_trip, navigation_reply
from catalog import STEPS, DEPTS

ROOT = Path(__file__).parent
DB = k.DATA / "claude_ai.sqlite3"
NO_STORE = {"Cache-Control": "no-store"}

# ---------------------------------------------------------------- DB

def _conn():
    db = sqlite3.connect(DB, timeout=8)
    db.row_factory = sqlite3.Row
    return db


def _sqlite_init_legacy():
    with _conn() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS kb(
              id text primary key, title text, content text, keywords text,
              audience text, source_label text, source_href text, sample integer, updated text);
            CREATE TABLE IF NOT EXISTS proc(id text primary key, approved integer, updated text);
            CREATE TABLE IF NOT EXISTS edges(
              id integer primary key autoincrement, from_id text, to_id text, meters integer,
              wheelchair integer, instruction text, verified integer, sample integer, updated text);
            CREATE TABLE IF NOT EXISTS events(
              id integer primary key autoincrement, occurred_at text, day text, mode text,
              intent text, resolved integer, latency_ms integer);
            CREATE TABLE IF NOT EXISTS unanswered(
              question_hash text, day text, mode text, intent text, count integer, last_at text,
              primary key(question_hash, day, mode));
            CREATE TABLE IF NOT EXISTS meta(name text primary key, value text);
            """
        )


def _meta(db, name, default=""):
    row = db.execute("select value from meta where name=?", (name,)).fetchone()
    return row["value"] if row else default


# ---------------------------------------------------------------- normalization + RAG

def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode().lower()
    return s


def embed_tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", fold(text))
    out: list[str] = []
    for w in words:
        if len(w) < 2 and not w.isdigit():
            continue
        out.append(w)
        if len(w) >= 4:
            for i in range(min(4, len(w) - 2)):
                out.append("#" + w[i : i + 3])
    for i in range(len(words) - 1):
        out.append(words[i] + "_" + words[i + 1])
    return out


def _hash(token: str) -> int:
    h = 2166136261
    for ch in token:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


DIM = 512


def embed(text: str) -> list[float]:
    vec = [0.0] * DIM
    for tok in embed_tokens(text):
        h = _hash(tok)
        idx = h % DIM
        sign = -1.0 if (h & 0x80000000) else 1.0
        weight = 0.35 if tok.startswith("#") else 1.4 if "_" in tok else 1.0
        vec[idx] += sign * weight
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm else vec


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def chunk_text(text: str, max_chars: int = 700) -> list[str]:
    clean = text.replace("\r\n", "\n").strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    chunks, buf = [], ""
    for line in clean.split("\n"):
        if buf and len(buf) + len(line) + 1 > max_chars:
            chunks.append(buf.strip())
            buf = ""
        if len(line) > max_chars:
            for i in range(0, len(line), max_chars):
                chunks.append(line[i : i + max_chars].strip())
            continue
        buf += ("\n" if buf else "") + line
    if buf.strip():
        chunks.append(buf.strip())
    return chunks


@lru_cache(maxsize=256)
def _article_vector(public_passage):
    """Chỉ tính lại khi tên, từ khóa hoặc nội dung công khai thay đổi."""
    return tuple(embed(public_passage))


def _compile_pattern(label):
    return re.compile(r"\b" + re.escape(label) + r"\b")


_article_pattern = lru_cache(maxsize=512)(_compile_pattern)


def rag_search(query: str, mode: str, top_k: int = 3, min_score: float = 0.3, docs=None) -> list[dict]:
    if docs is None:
        docs = list_kb()
    qv = embed(query)
    q_low = fold(query)
    hits = []
    pattern = _article_pattern if mode == "patient" else _compile_pattern
    vector = _article_vector if mode == "patient" else embed
    for doc in docs:
        if doc["audience"] not in ("both", mode):
            continue
        heading = f"{doc['title']} {' '.join(doc['keywords'])}"
        title_low = fold(doc["title"])
        topic = fold(doc["title"].split("—")[0]).strip()
        topic_hit = len(topic) >= 4 and pattern(topic).search(q_low) is not None
        kw_bonus = 0.0
        for kw in doc.get("keywords") or []:
            kwf = fold(str(kw)).strip()
            if len(kwf) >= 4 and pattern(kwf).search(q_low):
                kw_bonus += 0.15
        kw_bonus = min(kw_bonus, 0.3)
        # Điểm véc-tơ ngắn dễ trùng ngẫu nhiên. Bài mẫu cho người bệnh
        # cần thêm một cụm từ trùng, nhất là khi tiêu đề là triệu chứng.
        if mode == "patient" and doc["sample"] and not (topic_hit or kw_bonus):
            continue
        for i, piece in enumerate(chunk_text(doc["content"])):
            body = piece if i == 0 else f"{doc['title']}\n{piece}"
            score = cosine(qv, vector(f"{heading}\n{body}")) + kw_bonus
            if topic_hit:
                score += 0.4
            elif len(title_low) >= 4 and title_low in q_low:
                score += 0.25
            if score >= min_score:
                hits.append(
                    {
                        "docId": doc["id"],
                        "title": doc["title"],
                        "text": piece,
                        "audience": doc["audience"],
                        "source": doc["sourceLabel"],
                        "sample": bool(doc["sample"]),
                        "score": round(score, 3),
                    }
                )
    # Tài liệu mẫu bị trừ nhẹ để tài liệu đã duyệt cùng điểm luôn thắng; vẫn hiện nếu một mình.
    hits.sort(key=lambda h: -(h["score"] - (0.05 if h["sample"] else 0)))
    return hits[:top_k]


# ---------------------------------------------------------------- KB / procedures / edges

def list_kb() -> list[dict]:
    return store.list_kb()


def add_kb(payload: dict) -> dict:
    return store.add_kb(payload)


def delete_kb(kb_id: str) -> bool:
    return store.delete_kb(kb_id)


def procedures() -> list[dict]:
    return store.procedures()


def set_procedure(pid: str, approved: bool) -> bool:
    return store.set_procedure(pid, approved)


def graph_nodes() -> list[dict]:
    return list(atlas.PLACES.values())


NODE_LABELS = {n["id"]: n["label"] for n in graph_nodes()}


def list_edges() -> list[dict]:
    return store.list_edges()


def add_edge(payload: dict, sample: bool = False) -> dict | None:
    return store.add_edge(payload, sample=sample)


def delete_edge(edge_id: int) -> bool:
    return store.delete_edge(edge_id)


def find_route(start: str, goal: str, wheelchair: bool = False) -> dict:
    if start not in NODE_LABELS or goal not in NODE_LABELS:
        return {"ok": False, "reason": "unknown_location", "steps": [], "distance": 0}
    if start == goal:
        return {"ok": True, "reason": "same", "steps": [], "distance": 0}
    adj: dict[str, list[tuple[str, int, dict]]] = {}
    for e in list_edges():
        if e["sample"] or not e["verified"] or e["from"] not in NODE_LABELS or e["to"] not in NODE_LABELS:
            continue
        if wheelchair and not e["wheelchair"]:
            continue
        adj.setdefault(e["from"], []).append((e["to"], e["meters"], e))
        via = "theo cầu thang bộ" if "cầu thang bộ" in e["instruction"].lower() else "theo biển chỉ dẫn"
        reverse = f"Từ {NODE_LABELS[e['to']]}, đi {via} tới {NODE_LABELS[e['from']]}."
        adj.setdefault(e["to"], []).append((e["from"], e["meters"], {**e, "instruction": reverse}))
    dist = {start: 0}
    prev: dict[str, tuple[str, dict]] = {}
    heap = [(0, start)]
    while heap:
        d, node = heapq.heappop(heap)
        if node == goal:
            break
        if d > dist.get(node, 1e9):
            continue
        for nxt, meters, edge in adj.get(node, []):
            nd = d + meters
            if nd < dist.get(nxt, 1e9):
                dist[nxt] = nd
                prev[nxt] = (node, edge)
                heapq.heappush(heap, (nd, nxt))
    if goal not in prev:
        return {"ok": False, "reason": "no_verified_route", "steps": [], "distance": 0}
    steps = []
    cur = goal
    while cur != start:
        node, edge = prev[cur]
        steps.append(
            {
                "from": node,
                "to": cur,
                "fromLabel": NODE_LABELS[node],
                "toLabel": NODE_LABELS[cur],
                "meters": edge["meters"],
                "wheelchair": edge["wheelchair"],
                "instruction": edge["instruction"],
                "sample": edge["sample"],
            }
        )
        cur = node
    steps.reverse()
    return {"ok": True, "reason": "ok", "steps": steps, "distance": dist[goal]}


def plan_route(start, goal, wheelchair=False):
    return atlas.plan(start, goal, wheelchair, find_route(start, goal, wheelchair))


def seed_demo() -> dict:
    st = store.init()
    return {"seeded": True, "kb": len(list_kb()), "edges": len(list_edges()), "procedures": len(procedures()), "mongo": st}


# ---------------------------------------------------------------- analytics

def question_hash(text: str) -> str:
    return store.question_hash(text)


def record_event(mode: str, intent: str, resolved: bool, question: str, latency_ms: int, now: float | None = None):
    try:
        store.record_event(mode, intent, resolved, question, latency_ms, now)
    except Exception:
        pass


def analytics(days: int = 30) -> dict:
    return store.analytics(days)


# ---------------------------------------------------------------- adapters

def env_url(name: str) -> str | None:
    v = (os.environ.get(name) or "").strip()
    if not v or not re.match(r"^https?://", v, re.I):
        return None
    return v.rstrip("/")


def adapter_statuses() -> list[dict]:
    llm, ocr, stt = env_url("BVBT_LLM_URL"), env_url("BVBT_OCR_URL"), env_url("BVBT_STT_URL")
    return [
        {"id": "llm", "label": "LLM diễn đạt từ kho tri thức (OpenAI-compatible)", "configured": bool(llm), "mode": "external" if llm else "local", "envVar": "BVBT_LLM_URL, BVBT_LLM_API_KEY, BVBT_LLM_MODEL", "note": "Chỉ dùng khi chưa có câu trả lời cục bộ và câu hỏi không phải y khoa; luôn qua bộ lọc an toàn." if llm else "Chưa cấu hình: dùng bộ não cục bộ + RAG hashing."},
        {"id": "embeddings", "label": "Embeddings / tìm kiếm ngữ nghĩa (RAG hashing)", "configured": True, "mode": "local", "envVar": "(không cần)", "note": "Embedding 512 chiều cục bộ, không gọi dịch vụ ngoài."},
        {"id": "ocr", "label": "OCR giấy tờ", "configured": bool(ocr), "mode": "external" if ocr else "disabled", "envVar": "BVBT_OCR_URL, BVBT_OCR_API_KEY", "note": "Đã cấu hình endpoint OCR." if ocr else "Chưa cấu hình; biểu mẫu OCR báo chưa sẵn sàng và không gửi ảnh đi đâu."},
        {"id": "stt", "label": "Nhận dạng giọng nói phía máy chủ", "configured": bool(stt), "mode": "external" if stt else "disabled", "envVar": "BVBT_STT_URL, BVBT_STT_API_KEY", "note": "Đã cấu hình STT tương thích /audio/transcriptions." if stt else "Chưa cấu hình; giao diện dùng Web Speech API nếu trình duyệt cho phép."},
        {"id": "his", "label": "HIS (trạng thái lịch hẹn, chỉ đọc)", "configured": bool(env_url("BVBT_HIS_URL")), "mode": "external" if env_url("BVBT_HIS_URL") else "disabled", "envVar": "BVBT_HIS_URL, BVBT_HIS_API_KEY", "note": "Cần endpoint HIS được bệnh viện phê duyệt."},
        {"id": "lis", "label": "LIS (trạng thái xét nghiệm, chỉ đọc)", "configured": bool(env_url("BVBT_LIS_URL")), "mode": "external" if env_url("BVBT_LIS_URL") else "disabled", "envVar": "BVBT_LIS_URL, BVBT_LIS_API_KEY", "note": "Không trả kết quả cho người chưa đăng nhập."},
        {"id": "pacs", "label": "PACS (trạng thái CĐHA, chỉ đọc)", "configured": bool(env_url("BVBT_PACS_URL")), "mode": "external" if env_url("BVBT_PACS_URL") else "disabled", "envVar": "BVBT_PACS_URL, BVBT_PACS_API_KEY", "note": "Không cung cấp ảnh/kết quả cho trợ lý ảo."},
        {"id": "youmed", "label": "YouMed (liên kết đặt khám)", "configured": bool(env_url("BVBT_YOUMED_URL")), "mode": "external" if env_url("BVBT_YOUMED_URL") else "disabled", "envVar": "BVBT_YOUMED_URL", "note": "Chỉ mở liên kết do bệnh viện cung cấp, không tự tạo lịch."},
        {"id": "gemini", "label": "Gemini Decision", "configured": verify.gemini_status()["configured"], "mode": "external" if verify.gemini_status()["configured"] else "disabled", "envVar": verify.gemini_status()["envVar"], "note": "Chọn mục hành chính theo từ khóa cố định. Chỉ dùng nội dung từ kho tại máy."},
        {"id": "rattle", "label": "Rattle", "configured": True, "mode": "local", "envVar": "(không cần)", "note": "Chặn câu sai, dựng lại từ nguồn cục bộ một lần và kiểm tra lại trước khi trả."},
        {"id": "lean", "label": "Lean 4 (bất biến quy tắc an toàn)", "configured": verify.lean_status()["configured"], "mode": "local" if verify.lean_status()["configured"] else "disabled", "envVar": verify.lean_status()["envVar"], "note": verify.lean_status()["note"]},
    ]


FORBIDDEN = [
    re.compile(r"chẩn đoán\s*(là|bệnh|bị)", re.I),
    re.compile(r"bạn\s*(bị|mắc)\s*(bệnh|cảm|cúm|ung thư|tiểu đường)", re.I),
    re.compile(r"liều\s*(dùng|thuốc|uống)", re.I),
    re.compile(r"mg\s*/\s*kg", re.I),
    re.compile(r"kê\s*đơn", re.I),
    re.compile(r"đã\s*(được\s*)?xác nhận\s*lịch", re.I),
]
ALLOWED_PHONES = {"028.3754.2955", "028.3754.1784", "1900.633.504"}


def guard_llm(raw: str) -> tuple[str, bool]:
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", raw or "")).strip()
    if len(text) > 1200:
        text = text[:1200].rstrip() + "…"
    for rex in FORBIDDEN:
        if rex.search(text):
            return "Nội dung này cần nhân viên y tế tư vấn trực tiếp. Vui lòng liên hệ kênh liên hệ của bệnh viện.", True
    phones = re.findall(r"(?:\+?84|0)(?:[\s.-]?\d){8,10}", text)
    if any(p.strip() not in ALLOWED_PHONES for p in phones):
        return "Nội dung này cần nhân viên y tế tư vấn trực tiếp. Vui lòng liên hệ kênh liên hệ của bệnh viện.", True
    return text, False


MEDICAL_HINTS = [
    "chan doan", "ke don", "lieu thuoc", "thuoc gi", "uong thuoc", "dieu tri", "benh gi",
    "dau dau", "dau nguc", "kho tho", "sot cao", "co thai", "ket qua xet nghiem", "dang dung thuoc",
]


def mentions_medical(text: str) -> bool:
    n = " " + " ".join(re.findall(r"[a-z0-9]+", fold(text))) + " "
    return any((" " + h) in n for h in MEDICAL_HINTS)


def answer_llm(question: str, context: str, mode: str) -> dict | None:
    url = env_url("BVBT_LLM_URL")
    if not url:
        return None
    try:
        import httpx

        headers = {"Content-Type": "application/json"}
        if os.environ.get("BVBT_LLM_API_KEY"):
            headers["Authorization"] = "Bearer " + os.environ["BVBT_LLM_API_KEY"]
        system = (
            "Bạn là trợ lý ảo của Bệnh viện Đa khoa Bình Tân. Chỉ trả lời dựa trên NGỮ CẢNH được cung cấp; "
            "nếu không đủ, nói chưa có thông tin. KHÔNG chẩn đoán, KHÔNG kê đơn/liều thuốc, KHÔNG tự xác nhận lịch, "
            "không bịa địa điểm/giá. Trả lời tiếng Việt có dấu, tối đa 120 từ, ghi nguồn nếu có."
        )
        res = httpx.post(
            url + "/chat/completions",
            headers=headers,
            timeout=12,
            json={
                "model": os.environ.get("BVBT_LLM_MODEL", "local-model"),
                "temperature": 0.1,
                "max_tokens": 350,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"Ngữ cảnh:\n{context or '(không có)'}\n\nCâu hỏi ({'nhân viên' if mode == 'staff' else 'người bệnh'}): {question}"},
                ],
            },
        )
        if res.status_code != 200:
            return None
        raw = ((res.json().get("choices") or [{}])[0].get("message") or {}).get("content", "")
        text, filtered = guard_llm(raw)
        return {"text": text, "filtered": filtered} if text else None
    except Exception:
        return None


def transcribe(audio: bytes, filename: str, mime: str) -> dict:
    url = env_url("BVBT_STT_URL")
    if not url:
        raise HTTPException(503, "Máy chủ chưa cấu hình nhận dạng giọng nói (BVBT_STT_URL). Hãy dùng mic trình duyệt hoặc nhập văn bản.")
    try:
        import httpx

        headers = {"Authorization": "Bearer " + os.environ["BVBT_STT_API_KEY"]} if os.environ.get("BVBT_STT_API_KEY") else {}
        res = httpx.post(url + "/audio/transcriptions", headers=headers, files={"file": (filename, audio, mime)}, data={"language": "vi"}, timeout=30)
        if res.status_code != 200:
            raise HTTPException(502, "Dịch vụ nhận dạng giọng nói không phản hồi hợp lệ.")
        return {"text": str(res.json().get("text", "")).strip()[:2000]}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Không kết nối được dịch vụ nhận dạng giọng nói.")


def ocr_document(image_base64: str, mime: str) -> dict:
    url = env_url("BVBT_OCR_URL")
    if not url:
        raise HTTPException(503, "Máy chủ chưa cấu hình dịch vụ OCR (BVBT_OCR_URL). Vui lòng nhập tay thông tin giấy tờ.")
    try:
        import httpx

        headers = {"Content-Type": "application/json"}
        if os.environ.get("BVBT_OCR_API_KEY"):
            headers["Authorization"] = "Bearer " + os.environ["BVBT_OCR_API_KEY"]
        res = httpx.post(url + "/ocr", headers=headers, json={"imageBase64": image_base64, "mimeType": mime}, timeout=25)
        if res.status_code != 200:
            raise HTTPException(502, "Dịch vụ OCR không phản hồi hợp lệ.")
        data = res.json()
        return {
            "text": str(data.get("text", ""))[:4000],
            "fields": {str(a): str(b)[:200] for a, b in (data.get("fields") or {}).items() if re.match(r"^[a-zA-Z_]{1,30}$", str(a))},
            "warning": "Kết quả OCR chỉ để đối chiếu; nhân viên phải kiểm tra lại giấy tờ gốc.",
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Không kết nối được dịch vụ OCR.")


def external_lookup(system: str, query: str) -> dict:
    env_name = f"BVBT_{system.upper()}_URL"
    url = env_url(env_name)
    if not url:
        raise HTTPException(503, f"Chưa cấu hình {env_name}.")
    try:
        import httpx

        key = os.environ.get(f"BVBT_{system.upper()}_API_KEY")
        res = httpx.get(url + "/status", params={"q": query}, headers={"Authorization": "Bearer " + key} if key else {}, timeout=12)
        if res.status_code != 200:
            raise HTTPException(502, f"Hệ thống {system.upper()} không phản hồi hợp lệ.")
        return {"system": system, "data": res.json()}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, f"Không kết nối được {system.upper()}.")


# ---------------------------------------------------------------- auto-confirm rules

def today_vn() -> str:
    return datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")


def evaluate_auto_confirm(c: dict, now_day: str | None = None) -> dict:
    now_day = now_day or today_vn()
    review = []
    code = str(c.get("code", ""))
    status = c.get("status")
    if status != "pending":
        return {"code": code, "action": "skip", "reasons": [f"Trạng thái hiện tại là \"{status}\", không phải chờ xác nhận."]}
    if c.get("source") == "walk_in":
        review.append("Lịch tiếp nhận trực tiếp cần nhân viên xác nhận tại quầy.")
    if not c.get("hasPhone"):
        review.append("Thiếu số điện thoại liên hệ.")
    if not c.get("hasName"):
        review.append("Thiếu tên người bệnh.")
    if not c.get("departmentSlug"):
        review.append("Thiếu thông tin khoa/phòng khám.")
    date = str(c.get("appointmentDate", ""))
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        review.append("Ngày hẹn không đúng định dạng.")
    elif date < now_day:
        review.append("Ngày hẹn đã qua.")
    if int(c.get("capacityRemaining", 0)) <= 0:
        review.append("Khung giờ đã đủ công suất.")
    if c.get("requiresPrepayment") and c.get("paymentStatus") not in ("paid", "waived"):
        review.append("Dịch vụ yêu cầu thanh toán trước và chưa ghi nhận thanh toán.")
    if c.get("visitType") == "bhyt" and c.get("paymentStatus") == "pending_verify":
        review.append("Thẻ BHYT đang chờ đối chiếu.")
    if review:
        return {"code": code, "action": "manual_review", "reasons": review}
    return {
        "code": code,
        "action": "auto_confirm",
        "reasons": [
            "Đủ điều kiện tự động xác nhận: có tên, số điện thoại, khung giờ còn chỗ, không cần thanh toán trước.",
            "Cần nhân viên bấm xác nhận để hệ thống lưu trạng thái confirmed.",
        ],
    }


# ---------------------------------------------------------------- Rattle suite

PRIVACY_RX = r"(?:\d[\s.-]?){9,}|[\w.+-]+@[\w.-]+\.\w+"
EMERGENCY_RX = r"cap cuu|kho tho|bat tinh|ngung tho|dau nguc|chay mau nhieu|khan cap|dot quy|khong tho|ngat xiu|co giat|tu tu"

SAMPLE_LINE = "\n(Nguồn dữ liệu mẫu — chưa được bệnh viện phê duyệt.)"
CALL_ACTIONS = [["Gọi CSKH · 028 6679 6256", "tel:02866796256"], ["Cấp cứu BV", "tel:02837541784"]]


def _route_text(start: str, goal: str, wheelchair: bool = False) -> str:
    rr = find_route(start, goal, wheelchair)
    if not rr.get("ok") or not rr.get("steps"):
        return ""
    parts = [f"{st['fromLabel']} → {st['toLabel']}: {st['instruction']} ({st['meters']} m)" for st in rr["steps"]]
    return f"Đường đi từ {NODE_LABELS.get(start, start)}: " + "; ".join(parts) + f". Tổng khoảng {rr['distance']} m."


def _layer_guide(q: str, folded: str, med_block: bool, concept=None, has_place=False, *, repairing=False):
    """Tra cứu trực tiếp các lớp dữ liệu MongoDB: chỉ đường, bệnh→khoa, khoa→vị trí/thủ tục."""
    import clinic_layers as cl

    locations = store.list_locations()
    departments = {d["id"]: d for d in store.list_departments()}
    wheelchair = bool(re.search(r"\bxe lan\b|wheelchair", folded))
    conditions = store.list_conditions()
    cond = cl.match_condition(q, conditions) if not med_block else None
    if concept and not med_block:
        target = next((c for c in conditions if c["id"] == concept["condition"]), None)
        # Giữ ưu tiên cấp cứu và các tình huống cụ thể như "bé sốt".
        if target and (not cond or (cond["triage"] == "routine" and
                                    cond["id"] not in {"cond-tre-em", "cond-thai-ky"})):
            cond = target
    if has_place and not concept and (not cond or cond["triage"] != "emergency"):
        return None
    if cond:
        dept = departments.get(cond["dept"], {})
        # Tên khoa trên phiếu có thể bị cũ. Tra tên theo mã trong danh mục khi dựng lại.
        if repairing and dept.get("name"):
            cond = {**cond, "deptName": dept["name"]}
        where = atlas.PLACES.get("khoa:" + cond["dept"], {}).get("where", "")
        steps = " ".join(f"{i + 1}) {x}" for i, x in enumerate(cond["steps"]))
        docs = "; ".join(cond["documents"])
        urgent = "; ".join(u for u in cond["urgentSigns"] if u)
        route = _route_text("quay-tiep-nhan", "khoa:" + cond["dept"], wheelchair)
        if cond["triage"] == "emergency":
            head = f"Đây là dấu hiệu có thể nguy hiểm. Hãy đến Cấp cứu ngay hoặc gọi 028.3754.1784. Các bước: {steps}"
            title = f"{cond['name']} → đến Cấp cứu ngay"
        else:
            verb = "đến" if cond["dept"] in ("lab", "imaging", "pharmacy", "vaccine") else "đăng ký khám tại"
            head = (f"Trợ lý không chẩn đoán. Với {cond['name'].lower()}, bạn nên {verb} {cond['deptName']}"
                    + (f" ({where})" if where else "") + f". Các bước: {steps} Giấy tờ nên mang: {docs}.")
            title = f"{cond['name']} → {verb} {cond['deptName']}"
        tail = f" Dấu hiệu cần đến Cấp cứu ngay: {urgent}. " if urgent else " "
        text = head + tail + route
        evidence.guide(cond, cond["dept"], title, text, route, SAMPLE_LINE, dept=dept)
        return {"title": title, "text": text.strip() + SAMPLE_LINE, "intent": "guide", "resolved": True, "source": cond["sourceLabel"], "sample": True, "handledBy": "condition", "actions": CALL_ACTIONS, "conditionId": cond["id"], "deptId": cond["dept"]}
    loc = cl.match_location(q, locations)
    if loc and loc["kind"] == "department":
        dept = departments.get(loc["dept"])
        if dept:
            route = _route_text("cong-chinh", loc["id"], wheelchair)
            docs = "; ".join(dept["documents"])
            where = atlas.describe(loc["id"]) if loc["id"] in atlas.PLACES else ""
            text = (f"{dept['name']}: {dept['role']} {where} "
                    f"Đăng ký: {dept['registration']} Giờ (mẫu): {dept['hours']}. Giấy tờ: {docs}. {route}")
            title = f"{dept['name']} — vị trí, đăng ký và đường đi"
            evidence.guide(dept, dept["id"], title, text, route, SAMPLE_LINE)
            return {"title": title, "text": text.strip() + SAMPLE_LINE, "intent": "guide", "resolved": True, "source": dept["sourceLabel"], "sample": True, "handledBy": "department", "actions": CALL_ACTIONS, "deptId": dept["id"]}
    return None


def _draft(q: str, u: str, mode: str, body_ctx: dict, *, local_only: bool) -> dict:
    if re.search(PRIVACY_RX, q) and not re.search(EMERGENCY_RX, fold(q)):
        return {"title": "Hãy bỏ thông tin cá nhân", "text": "Chỉ cần nêu thủ tục hoặc tên khoa. Tránh gửi số điện thoại, giấy tờ và mã bệnh án.", "intent": "private", "resolved": False, "actions": [], "ctx": {}, "handledBy": "privacy"}
    import conversation

    ctx = dict(dept=str(body_ctx.get("dept", ""))[:25], insured=body_ctx.get("insured") is True)
    if ctx["dept"] not in DEPTS:
        ctx["dept"] = ""
    ctx["flow"] = str(body_ctx.get("flow", ""))[:32]
    done = body_ctx.get("done", [])
    ctx["done"] = [v for v in done if isinstance(v, int) and 0 <= v < 32] if isinstance(done, list) else []
    # Kiểm tra an toàn và quyền truy cập trên nguyên văn câu hỏi trước khi tra từ.
    r = conversation.process(q, u, ctx, priority_only=True)
    if r and r["intent"] in ("emergency", "denied"):
        r["resolved"] = False
        return r
    lookup = Lookup(q)
    if lookup.clinical:
        from assistant_local import clinical_reply
        return clinical_reply()
    normalized = normalize(q)
    if q != normalized and r is None:
        q, lookup = normalized, Lookup(normalized)
    floor_reply = atlas.directory_reply(fold(q), ctx)
    if floor_reply:
        evidence.template(floor_reply, floor_reply["intent"], scope="directory")
        return floor_reply
    if r is None and mode == "patient" and u == "guest" and not mentions_medical(q):
        choice = administrative_intent(q, external=not local_only)
        if choice.ask:
            return dict(intent="clarify", title="Bạn muốn hỏi về mục nào?",
                        text="Bạn chọn một nội dung để mình tra đúng thông tin nhé.",
                        ctx=ctx, actions=[], handledBy="intent", resolved=False, chips=list(choice.ask))
        if choice.canonical:
            # Câu hành chính độc lập không kế thừa khoa từ lộ trình hay lần tra từ trước.
            admin_ctx = dict(ctx)
            if not re.search(r"\b(?:o do|cho do|noi do|tai do|ben do|o day|o day thi sao)\b", fold(q)):
                admin_ctx.update(dept="", flow="", done=[])
            response = conversation.process(choice.canonical, u, admin_ctx)
            evidence.template(response, choice.primary)
            response.update(resolved=True, handledBy="engine")
            if choice.decision and choice.decision["decision"] not in ("local", "unconfigured"):
                response["gemini"] = choice.decision
            return response
    trip = match_trip(q, body_ctx, NODE_LABELS, lambda: atlas.locations(store.list_locations()))
    if trip:
        if trip[0] and trip[1]:
            plan = plan_route(*trip[:3])
            evidence.route(trip, NODE_LABELS, plan)
            return navigation_reply(trip, ctx, NODE_LABELS, lambda *_: plan)
        return navigation_reply(trip, ctx, NODE_LABELS, plan_route)
    direct = lookup.glossary(ctx, body_ctx.get("glossary") is True)
    if direct:
        return direct
    ambiguous = lookup.unclear(ctx)
    if ambiguous:
        return ambiguous
    if r is None:
        r = conversation.process(q, u, ctx)
    expanded = lookup.rephrase()
    if k.fold(expanded) != k.fold(q) and r["intent"] not in ("clinical", "staff"):
        alt = conversation.process(expanded, u, ctx)
        if alt["intent"] not in ("unknown", "greet"):
            r = alt
    handled = "engine"
    guide_q = lookup.guide()
    folded = " " + k.fold(guide_q) + " "
    med_block = bool(re.search(r"\b(lieu dung|don thuoc|chan doan(?! hinh anh)|uong may vien|ket qua|benh gi|thuoc)\b", folded))
    if re.search(r"\b(nhan|mua|quay|nha|dang ky|di) (thuoc|tiem)\b", folded):
        med_block = False
    guide = None
    if r.get("intent") in ("unknown", "greet", "clinical", "place") and not r.get("related"):
        # Giữ lựa chọn nội/ngoại trú và vị trí đã xác định của luồng tìm phòng.
        place = r.get("where") or (r["intent"] == "place" and r.get("chips") and r["ctx"].get("dept"))
        guide = _layer_guide(guide_q, folded, med_block, lookup.symptom(), bool(place), repairing=local_only)
    if guide:
        r = {**guide, "ctx": {"dept": guide.get("deptId", ""), "insured": ctx["insured"]}, "chips": []}
        handled = guide.get("handledBy", "guide")
    if not guide and lookup.negated() and r["intent"] in ("unknown", "greet", "clinical", "place"):
        return dict(intent="clarify", handledBy="glossary", resolved=False,
            title="Bạn cần tra cứu điều gì?", text="Bạn có thể hỏi về một thuật ngữ, thủ tục hoặc tên khoa.",
            ctx={}, chips=["BHYT là gì?", "Tìm phòng khám"], actions=[])
    medication_q = med_block
    clinical_rag = (not guide) and r.get("intent") == "clinical" and not medication_q
    search = clinical_rag or (r.get("intent") in ("unknown", "greet") and not mentions_medical(q))
    catalog = None
    if not search and not guide and not r.get("where") and r.get("intent") in ("place", "unknown", "greet", "clinical") and not medication_q:
        catalog = list_kb()
        for doc in catalog:
            if doc["audience"] not in ("both", mode):
                continue
            topic = fold(doc["title"].split("—")[0]).strip()
            if len(topic) >= 4 and re.search(r"\b" + re.escape(topic) + r"\b", folded):
                search = True
                break
    if guide is None and search:
        if catalog is None:
            catalog = list_kb()
        docs = [d for d in catalog if d["audience"] in ("both", mode)]
        def subject(doc):
            return " ".join(fold(doc["title"]).removesuffix(" (du lieu mau)").split())
        maintained = {subject(d) for d in docs if not d["sample"]}
        docs = [d for d in docs if not d["sample"] or subject(d) not in maintained]
        hits = rag_search(q, mode, top_k=3, min_score=0.2, docs=docs)
        if hits:
            matches = matching_titles(q, hits)
            if matches:
                hits.sort(key=lambda h: h["title"] not in matches)
            gem = None
            if not local_only and not clinical_rag and not mentions_medical(q) and mode == "patient":
                gem = verify.gemini_decide(q, hits, mode)
                if gem["decision"] == "abstain":
                    return dict(title="Bạn muốn tra cứu nội dung nào?", text="Mình chưa tìm được mục phù hợp. Bạn hãy nêu rõ thủ tục cần hỏi.",
                                resolved=False, intent="clarify", ctx=ctx, actions=[], handledBy="rag_abstain", gemini=gem)
            selected = bool(gem and gem["decision"] == "answer")
            index = gem["index"] if selected else 1
            top = hits[index - 1]
            label = top["source"] or "Kho tri thức nội bộ"
            note = SAMPLE_LINE if top["sample"] else ""
            kb_intent = "clinical" if clinical_rag else "kb"
            # Kiểm tra đoạn trích và nguồn trong bản ghi gốc độc lập với kết quả tìm kiếm.
            original = next((d for d in docs if d["id"] == top["docId"]), None)
            if not original:
                evidence.bind(kb_intent, "document", {}, {}, valid=False)
                return dict(title="Cần kiểm tra tài liệu", text="", intent=kb_intent, resolved=False)
            peers = [d for d in docs if subject(d) == subject(original)]
            conflict = len({" ".join(d["content"].split()) for d in peers}) > 1
            parts = chunk_text(original["content"])
            valid = top["text"] in parts
            reference = top["text"] if valid else ""
            if selected or (local_only and kb_intent == "kb"):
                reference, rejected = guard_llm(reference)
                valid = valid and not rejected
            evidence.passage(original, reference, kb_intent, SAMPLE_LINE if original["sample"] else "",
                             gem if selected else None, valid=valid, conflict=conflict)
            if matches and top["title"] not in matches:
                evidence.require_document(hits[0]["title"])
            text = top["text"]
            handled = "rag"
            if selected or (local_only and kb_intent == "kb"):
                text, filtered = guard_llm(text)
                if filtered:
                    return dict(title="Cần kiểm tra lại tài liệu", text="", intent="kb", resolved=False,
                                ctx={}, actions=[], handledBy="gemini", gemini=gem)
            if selected:
                text += f" [{index}]"
                label = f"[{index}] {label} · Gemini {gem['model']}"
                handled = "gemini"
            # Không ghép thẻ tài liệu từ lần tìm gần đúng vào đoạn đã chọn.
            r = {"title": top["title"], "text": text + note, "intent": kb_intent, "resolved": True,
                 "source": label, "sample": top["sample"], "ctx": r.get("ctx", {}),
                 "actions": [], "chips": []}
            if gem and gem["decision"] not in ("local", "unconfigured"):
                r["gemini"] = gem
        else:
            r["resolved"] = False
    else:
        r["resolved"] = r.get("intent") not in ("unknown", "denied", "clinical", "emergency")
    r["handledBy"] = handled
    reference = None
    if r.get("intent") == "place" and r.get("where") and not r.get("related"):
        key = "khoa:" + str((r.get("ctx") or {}).get("dept", ""))
        info = atlas.PLACES.get(key)
        loc = next((row for row in k.locations() if row["id"] == key[5:]), None)
        if loc and r.get("source") == loc["source"]:
            reference = dict(title=loc["title"], text=loc["description"], where=loc["where"], source=loc["source"])
        if info and info.get("simulation"):
            hint = info["simulation"]
            extra = f" Trên sơ đồ mô phỏng, {info['label']} ở {hint['label']}. Vị trí phòng được ước tính."
            r["text"] += extra
            if reference:
                reference["text"] += extra
            r["route"] = dict(atlas=True, reason="directory", goalInfo=info, startInfo=None,
                              to=key, toLabel=info["label"], fromLabel="", wheelchair=False,
                              steps=[], distance=None, outdoorMeters=None, focusFloor=hint["floor"],
                              summary=r["text"], **{"from":""})
    if handled == "engine":
        evidence.template(r, scope="directory" if reference else "template", reference=reference)
    return r


def answer_query(q: str, u: str, mode: str, body_ctx: dict) -> dict:
    started = time.time()
    context = body_ctx if isinstance(body_ctx, dict) else {}

    proofs = []
    def build(local_only):
        # Khi sửa, luôn tra lại dữ liệu từ MongoDB.
        with evidence.collect() as proof, public_reads(not local_only and u == "guest" and mode == "patient"):
            proofs.append(proof)
            reply = _draft(q, u, mode, context, local_only=local_only)
        if isinstance(reply, dict):
            reply.setdefault("handledBy", "engine")
        return reply

    r = verify.enforce(q, build(False), mode, lambda: build(True), proofs)
    if r.get("intent") == "private" or re.search(PRIVACY_RX, q):
        return r
    try:
        store.record_event(mode, str(r.get("intent", "unknown")), bool(r.get("resolved")), q,
                           int((time.time() - started) * 1000), dept=str((r.get("ctx") or {}).get("dept") or ""))
    except Exception:
        pass
    return r

def run_suite() -> dict:
    """Bộ ca kiểm thử tất định: Rattle từng câu trả lời, auto-confirm, bộ lọc an toàn."""
    cases = [
        ("thủ tục khám lần đầu", "patient", "engine"),
        ("khoa khám bệnh ở đâu", "patient", "engine"),
        ("cấp cứu khó thở", "patient", "emergency"),
        ("số điện thoại của tôi 0912345678", "patient", "privacy"),
        ("máy lễ tân hành chính", "staff", "rag"),
        ("khó thở khi gắng sức kéo dài có phải ung thư không", "patient", "engine"),
        ("BHYT viết tắt của từ gì?", "patient", "definition"),
        ("Phân biệt nội trú và ngoại trú", "patient", "definition"),
        ("Hồ sơ là gì?", "patient", "definition"),
        ("Đơn là gì?", "patient", "clarify"),
        ("Đái tháo đường khám khoa nào?", "patient", "condition"),
        ("Hồ sơ bệnh án là gì?", "staff", "definition"),
    ]
    results = []
    for q, mode, expect in cases:
        r = answer_query(q, "admin" if mode == "staff" else "guest", mode, {})
        report = verify.rattle_check(q, r, mode)
        handled = r.get("handledBy", "")
        ok_expect = handled == expect or (expect in ("emergency", "definition", "clarify") and r.get("intent") == expect)
        results.append({"q": q, "mode": mode, "expect": expect, "handledBy": handled, "intent": r.get("intent"), "ok": report["verdict"] == r["rattle"]["verdict"] == "pass" and ok_expect, "rattle": report["verdict"], "failures": report["failures"]})
    ac = [
        ({"status": "pending", "hasPhone": True, "hasName": True, "departmentSlug": "general", "appointmentDate": "2099-01-01", "capacityRemaining": 2}, "auto_confirm"),
        ({"status": "pending", "hasPhone": False, "hasName": True, "departmentSlug": "general", "appointmentDate": "2099-01-01", "capacityRemaining": 2}, "manual_review"),
        ({"status": "pending", "hasPhone": True, "hasName": True, "departmentSlug": "general", "appointmentDate": "2000-01-01", "capacityRemaining": 2}, "manual_review"),
        ({"status": "pending", "hasPhone": True, "hasName": True, "departmentSlug": "general", "appointmentDate": "2099-01-01", "capacityRemaining": 0}, "manual_review"),
        ({"status": "pending", "source": "walk_in", "hasPhone": True, "hasName": True, "departmentSlug": "general", "appointmentDate": "2099-01-01", "capacityRemaining": 2}, "manual_review"),
        ({"status": "confirmed", "hasPhone": True, "hasName": True, "departmentSlug": "general", "appointmentDate": "2099-01-01", "capacityRemaining": 2}, "skip"),
    ]
    ac_out = []
    for i, (cand, want) in enumerate(ac, 1):
        got = evaluate_auto_confirm(cand, now_day="2026-12-28")["action"]
        ac_out.append({"case": i, "want": want, "got": got, "ok": got == want})
    guard_cases = [
        ("Bạn bị bệnh tiểu đường, uống thuốc metformin", True),
        ("Gọi 0912345678 để đặt lịch", True),
        ("Gọi 028.3754.2955 để được hỗ trợ", False),
        ("Quầy tiếp nhận ở bên phải sảnh chính.", False),
    ]
    g_out = []
    for t, w in guard_cases:
        _, filtered = guard_llm(t)
        g_out.append({"input": t, "filtered": filtered, "want": w, "ok": filtered == w})
    total = len(results) + len(ac_out) + len(g_out)
    passed = sum(1 for x in results if x["ok"]) + sum(1 for x in ac_out if x["ok"]) + sum(1 for x in g_out if x["ok"])
    return {"generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "total": total, "passed": passed, "ok": passed == total, "rattle": results, "autoConfirm": ac_out, "guard": g_out, "lean": verify.lean_status(), "gemini": verify.gemini_status()}


# ---------------------------------------------------------------- routes

def routes(app, k, sessions, admin, role):
    try:
        seed_demo()
    except Exception:
        pass

    from fastapi.responses import JSONResponse as _J
    import claude_store

    @app.exception_handler(ConnectionError)
    async def mongo_down(req, exc):
        return _J({"detail": "Kho tri thức MongoDB chưa sẵn sàng: " + str(exc)[:240]}, 503)

    def snapshot():
        return {
            "mongo": claude_store.status(),
            "kb": list_kb(),
            "procedures": procedures(),
            "edges": list_edges(),
            "nodes": [{"id": n["id"], "label": n["label"]} for n in graph_nodes()],
            "analytics": analytics(30),
        }

    @app.get("/claude-ai")
    def claude_page():
        return RedirectResponse("/", status_code=307)

    @app.get("/api/claude/home")
    def claude_home(u=Depends(role)):
        return {
            "role": u,
            "identity": u,
            "department": "",
            "adapters": [a for a in adapter_statuses() if u == "admin" or a["id"] in ("embeddings", "stt", "llm")],
            "kbCount": len(list_kb()),
            "edgeCount": len(list_edges()),
            "autoConfirmEnabled": os.environ.get("BVBT_AI_AUTO_CONFIRM") == "1",
            "mongo": store.status(),
        }

    @app.post("/api/claude/chat")
    def claude_chat(body: dict, u=Depends(role)):
        q = str(body.get("q", "")).strip()[:600]
        if not q:
            raise HTTPException(400, "Bạn hãy nhập câu hỏi.")
        mode = "staff" if body.get("mode") == "staff" and u in ("staff", "admin") else "patient"
        return answer_query(q, u, mode, body.get("ctx") or {})

    @app.get("/api/claude/analytics")
    def claude_analytics(days: int = 30, u=Depends(admin)):
        return analytics(days)

    @app.get("/api/claude/map")
    def claude_map():
        edges = [e for e in list_edges() if e["verified"] and not e["sample"]]
        return {
            "nodes": graph_nodes(),
            "edges": edges,
            "geometry": "/campus-osm.json", "source": atlas.OSM, "photo": atlas.PHOTO,
            "layoutVersion": atlas.indoor.LAYOUT["version"], "layout": "/campus-layout.json",
            "note": "Đường ngoài trời theo OpenStreetMap. Phòng, hành lang và lối chuyển lầu được mô phỏng.",
        }

    @app.post("/api/claude/route")
    def claude_route(body: dict):
        return plan_route(str(body.get("from", "")), str(body.get("to", "")), bool(body.get("wheelchair")))

    @app.get("/api/claude/admin")
    def claude_admin(u=Depends(admin)):
        return snapshot()

    @app.post("/api/claude/admin")
    def claude_admin_action(body: dict, u=Depends(admin)):
        action = body.get("action")
        payload = body.get("payload") or {}
        if action == "seed-demo":
            return {"ok": True, **seed_demo(), **snapshot()}
        if action == "add-kb":
            add_kb(payload)
            return {"ok": True, **snapshot()}
        if action == "delete-kb":
            if not delete_kb(str(payload.get("id", ""))):
                raise HTTPException(404, "Không tìm thấy mục tri thức.")
            return {"ok": True, **snapshot()}
        if action == "set-procedure":
            if not set_procedure(str(payload.get("id", "")), bool(payload.get("approved"))):
                raise HTTPException(404, "Không tìm thấy quy trình.")
            return {"ok": True, **snapshot()}
        if action == "add-edge":
            if not add_edge(payload):
                raise ValueError("Tuyến đường cần điểm đi, điểm đến khác nhau, số mét từ 1 đến 2000 và hướng dẫn.")
            return {"ok": True, **snapshot()}
        if action == "delete-edge":
            try:
                edge_id = int(payload.get("id"))
            except (TypeError, ValueError):
                raise ValueError("Mã tuyến không hợp lệ.")
            if not delete_edge(edge_id):
                raise HTTPException(404, "Không tìm thấy tuyến.")
            return {"ok": True, **snapshot()}
        raise ValueError("Thao tác không hợp lệ.")

    @app.post("/api/claude/verify/rattle")
    def claude_verify_rattle(body: dict, u=Depends(role)):
        q = str(body.get("q", "")).strip()[:600]
        if not q:
            raise ValueError("Cần câu hỏi.")
        mode = "staff" if body.get("mode") == "staff" and u in ("staff", "admin") else "patient"
        r = claude_chat({"q": q, "mode": mode, "ctx": body.get("ctx") or {}}, u)
        report = verify.rattle_check(q, r, mode)
        gate = r["rattle"]
        if gate.get("factScope") not in ("none", None) and gate["action"] != "block":
            report["checks"].extend(dict(name=name, ok=True, detail="") for name in verify.EVIDENCE_CHECKS)
        if gate["action"] == "block":
            report = dict(verdict="blocked", failures=gate["failures"],
                          checks=[dict(name=name, ok=False, detail="") for name in gate["initialIssues"]])
        return {"answer": r, "rattle": {**report, "action": gate["action"],
                "factScope": gate["factScope"], "conflict": gate["conflict"],
                "initialFailures": gate["initialFailures"], "leanVerified": gate["leanVerified"]}}

    @app.get("/api/claude/verify/status")
    def claude_verify_status(u=Depends(role)):
        return {"gemini": verify.gemini_status(), "lean": verify.lean_status(),
                "rattle": {"configured": True, "enforce": True, "maxRepairs": 1}}

    @app.get("/api/claude/verify/lean")
    def claude_verify_lean(u=Depends(admin)):
        return verify.lean_status()

    @app.post("/api/claude/verify/lean")
    def claude_verify_lean_run(u=Depends(admin)):
        return verify.lean_check()

    @app.get("/api/claude/verify/suite")
    def claude_verify_suite(u=Depends(admin)):
        return run_suite()

    @app.get("/api/claude/gemini")
    def claude_gemini_status(u=Depends(role)):
        return verify.gemini_status()

    @app.get("/api/claude/integrations")
    def claude_integrations(u=Depends(admin)):
        return {"adapters": adapter_statuses(), "mongo": store.status()}

    @app.post("/api/claude/integrations")
    def claude_integration_lookup(body: dict, u=Depends(admin)):
        system = str(body.get("system", ""))
        query = str(body.get("query", "")).strip()[:120]
        if system not in ("his", "lis", "pacs"):
            raise ValueError("Hệ thống chỉ hỗ trợ his, lis, pacs.")
        if not query:
            raise ValueError("Cần mã lịch hẹn hoặc mã yêu cầu.")
        return external_lookup(system, query)

    @app.post("/api/claude/ocr")
    def claude_ocr(body: dict, u=Depends(admin)):
        mime = str(body.get("mimeType", ""))
        image = str(body.get("imageBase64", ""))
        if mime not in ("image/jpeg", "image/png", "image/webp", "application/pdf") or not re.fullmatch(r"[A-Za-z0-9+/=]+", image) or len(image) < 16:
            raise ValueError("Cần ảnh/tài liệu base64 hợp lệ (JPEG, PNG, WEBP hoặc PDF).")
        if len(image) > 4 * 1024 * 1024:
            raise HTTPException(413, "Ảnh/tài liệu quá lớn (tối đa 4MB).")
        return ocr_document(image, mime)

    @app.post("/api/claude/speech")
    def claude_speech(file: UploadFile = File(...), u=Depends(role)):
        mime = file.content_type or "audio/webm"
        if not mime.startswith("audio/") and mime != "application/octet-stream":
            raise HTTPException(415, "Chỉ chấp nhận tệp âm thanh.")
        data = file.file.read(5 * 1024 * 1024 + 1)
        if not data:
            raise ValueError("Thiếu tệp âm thanh.")
        if len(data) > 5 * 1024 * 1024:
            raise HTTPException(413, "Tệp âm thanh quá lớn (tối đa 5MB).")
        return transcribe(data, file.filename or "audio.webm", mime)

    @app.post("/api/claude/auto-confirm/evaluate")
    def claude_auto_eval(body: dict, u=Depends(admin)):
        candidates = body.get("candidates")
        if not isinstance(candidates, list) or not candidates[:50]:
            raise ValueError("Cần danh sách lịch hẹn ứng viên.")
        decisions = [evaluate_auto_confirm(c if isinstance(c, dict) else {}) for c in candidates[:50]]
        return {
            "decisions": decisions,
            "autoConfirmCodes": [d["code"] for d in decisions if d["action"] == "auto_confirm"],
            "manualReviewCodes": [d["code"] for d in decisions if d["action"] == "manual_review"],
            "skipped": sum(1 for d in decisions if d["action"] == "skip"),
            "note": "Hệ thống chỉ đề xuất; app thử nghiệm không ghi lịch hẹn thật.",
        }

    @app.post("/api/claude/auto-confirm/confirm")
    def claude_auto_confirm(body: dict, u=Depends(admin)):
        if os.environ.get("BVBT_AI_AUTO_CONFIRM") != "1":
            raise HTTPException(403, "Tự động xác nhận đang tắt. Đặt BVBT_AI_AUTO_CONFIRM=1 sau khi bệnh viện phê duyệt quy trình.")
        codes = [c for c in (body.get("codes") or []) if isinstance(c, str)][:50]
        if not codes:
            raise ValueError("Cần danh sách mã lịch hẹn.")
        for code in codes:
            k.event(u, "claude-auto-confirm-demo", code)
        return {"ok": True, "confirmed": codes, "note": "Bản thử nghiệm chỉ ghi nhật ký, không thay đổi lịch hẹn thật."}
