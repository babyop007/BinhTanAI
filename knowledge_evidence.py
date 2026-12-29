"""Đối chiếu theo từng lượt. Không giữ câu hỏi, bản nháp hay chứng cứ trong phiên."""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass, field

_current = ContextVar("evidence", default=None)
_FACTUAL = {"route", "definition", "kb", "guide", "place", "hours", "cost",
            "book", "booked", "contact", "insurance", "steps", "directory"}


@dataclass
class Evidence:
    intent: str = ""
    scope: str = ""
    identity: dict = field(default_factory=dict)
    facts: dict = field(default_factory=dict)
    conflict: bool = False
    valid: bool = True
    templates: dict = field(default_factory=dict)

    def check(self, answer, previous=None):
        if not isinstance(answer, dict):
            return False, False
        aligned = not self.intent or self.intent == answer.get("intent")
        aligned &= all(answer.get(k) == v for k, v in self.identity.items())
        if previous and previous.intent:
            aligned &= self.intent == previous.intent and self.scope == previous.scope
            # Nguồn có thể được làm mới. Không được sửa bằng cách đổi câu hỏi.
            aligned &= self.identity == previous.identity
        needs_source = answer.get("intent") in _FACTUAL if isinstance(answer.get("intent"), str) else True
        supported = (self.valid and (not needs_source or bool(self.scope))
                     and all(answer.get(k) == v for k, v in self.facts.items()))
        return aligned, supported and not self.conflict


@contextmanager
def collect():
    proof = Evidence()
    token = _current.set(proof)
    try:
        yield proof
    finally:
        _current.reset(token)


def bind(intent, scope, identity, facts, *, conflict=False, valid=True):
    proof = _current.get()
    if proof is not None:
        proof.intent, proof.scope = intent, scope
        proof.identity, proof.facts = deepcopy(identity), deepcopy(facts)
        proof.conflict, proof.valid = conflict, valid


def terms(docs, note):
    titles = [d["term"] for d in docs]
    lines = []
    for doc in docs:
        abbr = ", ".join(doc["abbreviations"][:3])
        name = doc["term"] + (f" ({abbr})" if abbr else "")
        example = doc["example"] if len(docs) == 1 else ""
        lines.append(f"{name} — {doc['definition']}" + (" " + example if example else ""))
    sample = any(doc["sample"] for doc in docs)
    if sample:
        lines.append(note)
    ref = " · ".join(dict.fromkeys(d["sourceLabel"] for d in docs))
    if len(docs) == 1:
        ref = docs[0]["sourceHref"] or ref
    metadata = [{key: doc[key] for key in ("id","term","kind","sourceLabel","sourceHref")} for doc in docs]
    bind("definition", "dictionary", {"title": " · ".join(titles), "terms": metadata},
         dict(text="\n\n".join(lines), source=ref, sample=sample, resolved=True))


def route(trip, labels, plan):
    start, goal, wheel, _ = trip
    summary = plan["summary"]
    if plan.get("inference"):
        summary += " " + plan["inference"]
    lines = [summary] + [
        f"{i}. {s['fromLabel']} → {s['toLabel']} ({s['meters']} m). {s['instruction']}"
        for i, s in enumerate(plan["steps"], 1)]
    same_trip = (start, goal, wheel) == (plan["from"], plan["to"], plan["wheelchair"])
    bind("route", "map", {"title": labels[start] + " → " + labels[goal]},
         dict(route=plan, source=plan["source"], text="\n".join(lines), resolved=plan["ok"]),
         valid=same_trip)


def require_document(title):
    proof = _current.get()
    if proof is not None:
        proof.identity["title"] = title


def passage(doc, piece, intent, footer, cite, *, valid, conflict):
    text = piece
    source = doc["sourceLabel"] or "Kho tri thức nội bộ"
    if cite:
        text += f" [{cite['index']}]"
        source = f"[{cite['index']}] {source} · Gemini {cite['model']}"
    bind(intent, "document", {"title": doc["title"]},
         dict(text=text + footer, source=source, sample=bool(doc["sample"]), resolved=True,
              docs=None, related=None, actions=[], chips=[]),
         conflict=conflict, valid=valid)


def guide(row, dept_id, title, text, route_text, footer, *, dept=None):
    identity = {"deptId": dept_id}
    matches_directory = True
    if "triage" in row:
        identity["conditionId"] = row["id"]
        parts = [*row["steps"], *row["urgentSigns"]]
        if row["triage"] != "emergency":
            matches_directory = bool(dept and dept["name"] and dept["name"] == row["deptName"])
            parts += [row["name"].lower(), row["deptName"], *row["documents"]]
    else:
        parts = [row["name"], row["role"], row["registration"], row["hours"], *row["documents"]]
    bind("guide", "clinic", identity,
         dict(title=title, source=row["sourceLabel"], text=text.strip() + footer, resolved=True),
         valid=matches_directory and all(part in text for part in [*parts, route_text] if part))


def record_template(reply):
    """Tách các trường gốc ở điểm chọn mẫu, trước khi phối hợp nhiều ý."""
    proof = _current.get()
    if proof is not None and reply.get("intent") in _FACTUAL:
        proof.templates[id(reply)] = {k: reply.get(k) for k in ("intent", "title", "text", "source", "where")}
    return reply


def template(reply, expected="", *, scope="template", reference=None):
    """Giữ riêng mẫu thủ tục đã chọn và các thẻ liên quan trước bước xuất bản nháp."""
    if reply.get("intent") not in {"hours","cost","book","booked","contact","insurance",
                                   "steps","place","directory"} and not expected:
        return
    proof = _current.get()
    if proof is None:
        return
    facts = {key: reply.get(key) for key in ("title","text","source","where","flow","actions",
                                             "related","docs","feed","route","chips","ctx")}
    source = proof.templates.get(id(reply), {})
    for key in ("title", "text", "source", "where"):
        if key in source:
            facts[key] = source[key]
    if reference:
        facts.update(reference)
    bind(expected or source.get("intent", reply["intent"]), scope, {}, facts)
