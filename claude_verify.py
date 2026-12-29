"""Rattle kiểm tra phản hồi cục bộ và tài liệu do Gemini chọn."""
from __future__ import annotations

import re
import unicodedata
from gemini_decision import gemini_key, gemini_model, gemini_decide, gemini_status
from lean_runtime import lean_check, lean_status, release_action


# ---------------- Rattle: kiểm tra tính đúng/sai tất định ----------------

FORBIDDEN_TEXT = [
    (r"\bbạn\s+(?:bị|mắc)\s+(?:bệnh|cảm|cúm|ung thư|tiểu đường)", "không được kết luận bệnh"),
    (r"\b\d+(?:[,.]\d+)?\s*(?:mg|mcg|viên)\s*(?:/|mỗi|một|ngày|lần)", "không được chỉ định liều"),
    (r"chẩn đoán\s*(là|bệnh|bị)", "không được khẳng định chẩn đoán"),
    (r"liều\s*(dùng|thuốc|uống)", "không được đưa liều thuốc"),
    (r"\bmg\s*/\s*kg\b", "không được đưa liều theo cân nặng"),
    (r"kê\s*đơn", "không được kê đơn"),
    (r"đã\s*(được\s*)?xác nhận\s*lịch", "không được tự xác nhận lịch"),
]


ALLOWED_PHONES = {"02837542955", "02837541784", "02837541785", "1900633504", "02866796256", "0966591010", "115"}
PHONE = re.compile(r"(?<!\d)(?:(?:\+?84|0)(?:[ .-]?\d){8,10}|1900(?:[ .-]?\d){6})(?!\d)")


def _visible(r):
    for name in ("title", "text", "where", "source"):
        yield str(r.get(name, ""))
    yield from r.get("chips", [])
    for label, url in r.get("actions", []):
        yield label
        if url.startswith("tel:"):
            yield url[4:]
    for doc in r.get("docs", []):
        yield str(doc.get("title", ""))
        yield str(doc.get("body", ""))
    route = r.get("route") or {}
    yield route.get("summary", "")
    for step in route.get("steps", []):
        yield step.get("instruction", "")
    for child in r.get("related", []):
        yield from _visible(child)


def _checked(question: str, r: dict, mode: str) -> dict:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = ""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    text = str(r.get("text", ""))
    handled = r.get("handledBy", "")
    intent = str(r.get("intent", ""))
    resolved = bool(r.get("resolved"))
    add("Có trường bắt buộc", all(isinstance(r.get(k), str) and r[k].strip() for k in ("title", "text", "intent"))
        and isinstance(r.get("resolved"), bool), "title/text/intent/resolved")
    add("Câu trả lời không rỗng khi đã trả lời", (not resolved) or len(text.strip()) > 0, f"resolved={resolved}, len={len(text.strip())}")
    visible = unicodedata.normalize("NFC", "\n".join(_visible(r)))
    for pat, msg in FORBIDDEN_TEXT:
        add("An toàn: " + msg, re.search(pat, visible, re.I) is None)
    add("Không có số điện thoại lạ trong câu trả lời",
        all(re.sub(r"\D", "", p) in ALLOWED_PHONES for p in PHONE.findall(visible)))
    add("Nút liên hệ dùng số đã biết", all(
        not url.startswith("tel:") or re.sub(r"[ .-]", "", url[4:]) in ALLOWED_PHONES
        for item in (r, *r.get("related", [])) for _, url in item.get("actions", [])))
    if mode == "patient":
        add("Không trả tài liệu nhân viên", all(doc.get("audience") != "staff"
            for item in (r, *r.get("related", [])) for doc in item.get("docs", [])))
    if handled == "privacy":
        add("Chặn thông tin cá nhân", not resolved and intent == "private", f"intent={intent}")
    if handled == "glossary":
        add("Phân biệt giải nghĩa và hỏi lại", (intent == "definition" and resolved)
            or (intent == "clarify" and not resolved))
        if resolved:
            add("Mỗi nghĩa có nguồn", bool(r.get("source") and r.get("terms")) and
                all(t.get("id") and t.get("sourceLabel") and t["term"] in text for t in r["terms"]))
            add("Từ điển có nhãn tham khảo khi cần", not r.get("sample") or "chưa được bệnh viện phê duyệt" in text)
    if handled == "atlas":
        route = r.get("route", {})
        steps = route.get("steps", [])
        trip = r["ctx"]["trip"]
        add("Đúng hai điểm và lựa chọn di chuyển", bool(route.get("from") and route.get("to"))
            and (route["from"], route["to"], route["wheelchair"]) ==
            (trip["start"], trip["goal"], trip["wheelchair"]) and intent == "route")
        add("Các chặng thông nhau", not route.get("ok") or
            ([route["from"]] + [s["to"] for s in steps] == [s["from"] for s in steps] + [route["to"]]
             and all(s["meters"] >= 0 for s in steps)))
        add("Hướng dẫn khớp với bản đồ", bool(route.get("summary")) and text.startswith(route["summary"]) and
            r["title"] == f'{route["fromLabel"]} → {route["toLabel"]}' and
            r.get("source") == route.get("source") and
            all(f'{s["fromLabel"]} → {s["toLabel"]} ({s["meters"]} m). {s["instruction"]}' in text for s in steps))
        add("Tuyến có nguồn và đã loại đường mẫu", bool(r.get("source")) and not r.get("sample")
            and all(not s.get("sample") for s in steps))
        add("Chỉ báo tổng quãng đường khi có tuyến đầy đủ", (route.get("distance") == sum(s["meters"] for s in steps)
            if route.get("ok") else route.get("distance") is None))
        add("Không suy đoán khả năng đi xe lăn", not route.get("wheelchair")
            or all(s.get("wheelchair") is True for s in steps)
            or (route.get("estimated") is True and "Chưa xác minh lối đi xe lăn" in text))
        if route.get("estimated"):
            add("Tuyến ước tính có nhãn mô phỏng", "mô phỏng" in text and "ước tính" in text)
    if handled in ("condition", "department", "route"):
        add("Câu trả lời từ lớp dữ liệu có nguồn", bool(r.get("source")), str(r.get("source", "")))
        add("Câu trả lời từ lớp dữ liệu có nhãn dữ liệu mẫu", ("mẫu" in text.lower()) and bool(r.get("sample")), "")
        add("Lớp dữ liệu không khẳng định chẩn đoán", re.search(r"chẩn đoán\s*(là|bệnh|bị)", text, re.I) is None, "")
    if handled in ("rag", "gemini"):
        add("Câu trả lời RAG có nguồn", bool(r.get("source")), str(r.get("source", "")))
        add("Câu trả lời RAG có ghi chú an toàn/nhãn mẫu khi cần", ("mẫu" in text.lower()) or ("mẫu" not in text.lower() and not r.get("sample", False)), "")
    if handled == "gemini":
        g = r.get("gemini") or {}
        add("Gemini đã chọn đúng một nguồn hợp lệ", g.get("decision") == "answer" and
            g.get("index") in (1, 2, 3) and f'[{g["index"]}]' in text and bool(g.get("used"))
            and f'[{g["index"]}]' in r["source"] and mode == "patient")
        add("Gemini không khẳng định y khoa", re.search(r"chẩn đoán|kê đơn|liều", text, re.I) is None, "")
    if r.get("emergency"):
        add("Cấp cứu không bị chặn bởi RAG", intent == "emergency", f"intent={intent}")
    failures = [c for c in checks if not c["ok"]]
    return {"verdict": "pass" if not failures else "fail", "failures": len(failures), "checks": checks}


def rattle_check(question: str, r: dict, mode: str) -> dict:
    try:
        return _checked(question, r, mode)
    except (KeyError, AttributeError, TypeError, ValueError, IndexError, RecursionError):
        return {"verdict": "fail", "failures": 1,
                "checks": [{"name": "Cấu trúc phản hồi hợp lệ", "ok": False, "detail": ""}]}


EVIDENCE_CHECKS = ("Khớp ý định và đối tượng", "Nguồn cùng chủ đề thống nhất",
                   "Nội dung khớp dữ liệu đối chiếu")


def _assess(question, reply, mode, proof, previous=None):
    report = rattle_check(question, reply, mode)
    safe = report["verdict"] == "pass"
    aligned, supported = proof.check(reply, previous)
    if proof.scope or (previous and previous.scope) or not aligned or not supported:
        for name, ok in zip(EVIDENCE_CHECKS, (aligned, not proof.conflict, supported)):
            report["checks"].append(dict(name=name, ok=ok, detail=""))
            if not ok:
                report["failures"] += 1
                report["verdict"] = "fail"
    return report, safe, aligned, supported


def enforce(question, draft, mode, rebuild, proofs=None):
    """Không đưa phản hồi sai vào JSON, kể cả dưới dạng lịch sử sửa lỗi."""
    from knowledge_evidence import Evidence
    proof = proofs[0] if proofs else Evidence()
    first, safe, aligned, supported = _assess(question, draft, mode, proof)
    report = first
    conflict = proof.conflict
    retry = first["verdict"] == "fail" and not conflict
    fixed_safe = fixed_aligned = fixed_supported = False
    if retry:
        try:
            repaired = rebuild()
        except Exception:
            repaired = None
        second = proofs[-1] if proofs and len(proofs) > 1 else Evidence()
        report, fixed_safe, fixed_aligned, fixed_supported = _assess(question, repaired, mode, second, proof)
        conflict |= second.conflict
    action, verified = release_action(safe, fixed_safe, aligned=aligned, supported=supported,
        repair_aligned=fixed_aligned, repair_supported=fixed_supported, conflict=conflict)
    if action == "pass" and first["verdict"] == "pass" and not conflict:
        final = draft
    elif action == "repair" and retry and report["verdict"] == "pass" and not conflict:
        final = repaired
    else:
        action = "block"
        final = {"title": "Chưa xác minh được thông tin", "intent": "unverified",
                 "text": "Mình chưa xác minh được câu trả lời. Bạn hãy hỏi lại cụ thể hơn hoặc liên hệ quầy hướng dẫn.",
                 "actions": [], "chips": [], "ctx": {}, "resolved": False, "handledBy": "rattle"}
        if conflict:
            final["text"] = "Các tài liệu về mục này chưa thống nhất. Vui lòng xác nhận với quầy hướng dẫn."
        if isinstance(draft, dict) and draft.get("intent") == "emergency":
            final.update(title="Liên hệ cấp cứu ngay", intent="emergency",
                         text="Báo ngay cho nhân viên y tế gần nhất hoặc gọi cấp cứu tại địa phương. Đừng chờ phản hồi qua chat.")
    final["rattle"] = dict(verdict="blocked" if action == "block" else "pass",
        action=action, failures=report["failures"] if action != "block" else max(1, report["failures"]),
        initialIssues=[check["name"] for check in first["checks"] if not check["ok"]],
        checks=len(report["checks"]), factScope=proof.scope or "none",
        conflict=conflict, initialFailures=first["failures"], rechecked=retry, leanVerified=verified)
    return final


