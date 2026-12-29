"""Nhận điểm đi, điểm đến từ câu tiếng Việt. Chỉ giữ mã điểm trong phiên."""
from __future__ import annotations

import re
from functools import lru_cache
from clinic_layers import fold

POSITION = re.compile(
    r"\b(?:(?:t|toi|minh|em|chau|tui|toi dang|minh dang) (?:o|tai)|"
    r"(?:dang )?(?:dung|doi|ngoi|co mat) (?!xe lan)(?:o |tai |gan |truoc |canh )?|"
    r"dang (?:o|tai|gan|truoc)|^(?:o(?! dau)|tai(?! mui))|xuat phat (?:o|tai|tu)|"
    r"vi tri (?:cua toi|hien tai)(?: la)?|(?<!cong huong )tu)\b"
)
GOAL = re.compile(r"\b(?:(?:muon |can |xin )?(?:di )?(?:den|toi|qua|sang|ra)|(?:muon|can) di|dich den)\b")
REQUEST = re.compile(
    r"\b(?:chi (?:duong|loi)|duong di|loi di|cach di|di (?:tu|den|toi|the nao|ra sao)|"
    r"(?:muon|can) (?:di(?! kham)|den|toi|qua|sang)|huong dan (?:di|duong)|den the nao|"
    r"bao nhieu (?:m|met|km)|bao xa|may met|khoang cach|cach nhau|ban do|so do|3d|^den)\b"
)
ACCESS = re.compile(r"\b(?:xe lan|wheelchair|khong (?:di|dung|qua) (?:cau )?thang bo|tranh (?:cau )?thang(?: bo)?)\b")
REVERSE = re.compile(r"\b(?:dao chieu|doi chieu|chieu nguoc|di nguoc lai|duong ve|quay lai diem dau)\b")
OTHER = re.compile(r"\b(?:la gi|nghia la|giai nghia|dinh nghia|thu tuc|quy trinh|dat lich|gia kham|gio kham|may gio|uong thuoc|benh gi)\b")
EXTRA = {
    "cong-chinh": ["cong so 1", "cong 01", "cong benh vien", "cong vao chinh",
                   "cong chanh", "cong so mot", "cong mot"],
    "khoa:eye": ["khoa mat", "nhan khoa", "phong kham mat"],
    "quay-tiep-nhan": ["tiep nhan", "quay huong dan", "ban huong dan", "quay dang ki", "quay tiep don"],
    "khoa:lab": ["xn", "phong xn", "khu lay mau", "phong lay mau"],
    "khoa:pharmacy": ["quay phat thuoc", "khoa duoc", "lay thuoc"],
    "khoa:pedi": ["nhi", "phong kham nhi", "khoa nhi ngoai tru"],
    "khoa:pediWard": ["nhi", "khoa nhi", "khu e", "khu dieu tri nhi"],
    "khoa:imaging": ["chup x quang", "phong ct", "phong mri", "cong huong tu", "chup cat lop", "mri"],
    "khoa:general": ["phong kham tong quat", "khu kham benh"],
}


@lru_cache(maxsize=8)
def _aliases(rows):
    """Khóa là tên và bí danh của danh mục, không chứa câu hỏi."""
    names = {}
    for key, label, aliases in rows:
        for name in [label, *aliases, *EXTRA.get(key, [])]:
            word = fold(name)
            if word:
                names.setdefault(word, set()).add(key)
    return [(word, re.compile(r"\b" + re.escape(word) + r"\b"), keys) for word, keys in names.items()]


def _mentions(text, locations):
    """Ưu tiên tên dài nhất. “Răng Hàm Mặt” không được khớp thêm “Mắt”."""
    rows = tuple((loc["id"], loc["name"], tuple(loc.get("aliases", []))) for loc in locations)
    # Dấu phân cách tránh khớp một phần của từ, kể cả khi tên viết tắt.
    spans = {}
    for word, pattern, keys in _aliases(rows):
        if word not in text:
            continue
        for m in pattern.finditer(text):
            spans[m.span()] = keys
    chosen = []
    for (a, b), ids in sorted(spans.items(), key=lambda item: item[0][0]-item[0][1]):
        if not any(a < end and start < b for start, end, _ in chosen):
            chosen.append((a, b, sorted(ids)))
    return sorted(chosen)


def _safe_previous(previous, labels):
    state = previous.get("trip")
    if not isinstance(state, dict):
        return "", "", False
    def node(field):
        value = state.get(field)
        return value if isinstance(value, str) and value in labels else ""
    return node("start"), node("goal"), state.get("wheelchair") is True


def match_trip(q, previous, labels, get_locations):
    s = fold(re.sub("[\u200b\u2060\ufeff]", "", q))
    # “để khám bệnh” sau một tên khoa chỉ là mục đích, không phải điểm đến thứ hai.
    s = re.sub(r"(?<=\w) de kham benh(?: a| nhe)?$", "", s)
    if not previous.get("trip") and re.fullmatch(r"cong (?:chinh|chanh|(?:so )?(?:mot|01|1))(?: ne| a)?", s):
        s = "dang o " + s
    start, goal, wheel = _safe_previous(previous, labels)
    waiting = isinstance(previous.get("trip"), dict) and not (start and goal)
    current = POSITION.search(s)
    # “từ” trong câu tra nghĩa và “tôi” viết không dấu không phải chỉ đường.
    requested = REQUEST.search(s)
    if current and current[0] == "tu" and not requested and not re.search(r"\b(?:den|toi|sang|qua|di|bao xa)\b", s[current.end():]):
        current = None
    back = REVERSE.search(s)
    accessible = ACCESS.search(s)
    correction = re.search(r"^(?:(?:a|oi|minh|toi|em|tui|t) )*(?:nham|doi y|dinh chinh|y (?:toi|minh|em) la)\b", s)
    replace_start = re.search(r"\b(?:doi|sua|chuyen) (?:lai )?(?:diem di|diem xuat phat|noi di|vi tri hien tai|noi xuat phat)\b", s)
    replace_goal = re.search(r"\b(?:doi|sua|chuyen) (?:lai )?(?:diem den|dich den|noi den)\b", s)
    from_there = re.search(r"\btu (?:do|cho do|noi do|khoa do|day|diem den)\b", s)
    follow = waiting or bool(start or goal) and (back or accessible or re.search(
        r"^(?:con |the |vay |sang |den |toi khoa |qua |di |doi |chuyen |khong dung xe lan|duong ngan nhat)", s))
    follow = follow or replace_start or replace_goal or (correction and bool(start or goal))
    two_points = re.search(r"\b(?:den|sang|qua|toi)\b", s[1:]) or "→" in q
    if OTHER.search(s) or not (current or requested or follow or two_points or accessible):
        return None
    found = _mentions(s, get_locations())
    # "đứng" và "đừng" đều thành "dung" khi bỏ dấu.
    excluded = re.compile(r"\b(?:khong|ko|k)(?: (?:phai|muon|di|qua|toi|sang|den|ghe|chon|la|can|o|tu))* $")
    found = [m for m in found if not excluded.search(s[:m[0]])]
    if replace_start or replace_goal or (correction and follow and not current and found):
        options = sorted({key for _,_,keys in found for key in keys if key in labels})
        choice = options[0] if len(options) == 1 else ""
        if replace_start:
            start = choice
        else:
            goal = choice
        return start, goal, wheel, options if not choice else []
    if from_there:
        previous_place = goal or ("khoa:" + str(previous.get("dept", "")))
        options = sorted({key for a,_,keys in found if a >= from_there.end() for key in keys if key in labels})
        return (previous_place if previous_place in labels else "", options[0] if len(options)==1 else "",
                wheel, options if len(options)>1 else [])
    if not found and not requested and current and current[0] in ("o", "tai"):
        return None
    if not (current or requested or follow or accessible) and len(found)<2:
        return None
    if not found and not (requested or current or (start and goal and (back or accessible or s in ("duong ngan nhat","khong dung xe lan")))):
        return None
    if accessible:
        wheel = not bool(re.search(r"\bkhong (?:can |dung |di )?xe lan\b", s))
    if s == "duong ngan nhat":
        wheel = False
    if back and start and goal and not found:
        start, goal = goal, start
    elif found or current or requested:
        origin, target = [], []
        # Sau chủ ngữ “tôi”, chỉ coi “tới” là đích nếu có động từ hoặc có nơi đi.
        verbs = re.sub(r"^toi\b", "   ", s)
        destination = GOAL.search(verbs)
        if current and destination and destination.start() < current.start() and not any(m[1] <= current.start() for m in found):
            destination = GOAL.search(verbs, current.end())
        if current and (not destination or destination.start() >= current.end()):
            origin = [m for m in found if m[0] >= current.end() and (not destination or m[0] < destination.start())]
            target = [m for m in found if destination and m[0] >= destination.end()]
            if not destination and len(origin) == 2:
                origin, target = origin[:1], origin[1:]
            if not target and any(m[1] <= current.start() for m in found):
                target = [m for m in found if m[1] <= current.start()]
            if destination and not target:
                goal = ""
            if not origin:
                start = ""
        elif current:
            origin = [m for m in found if m[0] >= current.end()]
            target = [m for m in found if m[1] <= current.start()]
            if not origin:
                start = ""
            if not target:
                goal = ""
        elif len(found)>=2:
            origin, target = found[:1], found[1:]
        elif found:
            if (goal or waiting) and not start and not destination and not requested:
                origin = found
            elif destination and found[0][1] <= destination.start():
                origin, goal = found, ""
            else:
                target = found
        elif requested and not found and not re.search(r"\b(?:do|nay|3d|ban do|so do)\b", s):
            goal = ""
        for side, mentions in (("start", origin), ("goal", target)):
            if not mentions:
                continue
            choices = sorted({key for _, _, keys in mentions for key in keys if key in labels})
            value = choices[0] if len(choices)==1 else ""
            if side == "start":
                start = value
            else:
                goal = value
        if current and not target and not goal and not destination and "trip" not in previous:
            # Ví dụ vừa hỏi vị trí khoa Mắt, rồi bổ sung “Tôi đang ở cổng 1”.
            last = "khoa:" + str(previous.get("dept", ""))
            if last in labels and last != start:
                goal = last
        if not goal and re.search(r"\b(?:khoa do|phong do|cho do|den do|toi do)\b", s):
            last = "khoa:" + str(previous.get("dept", ""))
            if last in labels:
                goal = last
        if not start or not goal:
            missing = origin if not start else target
            options = sorted({key for _, _, keys in missing for key in keys if key in labels})
            return start, goal, wheel, options
    return start, goal, wheel, []


def navigation_reply(match, ctx, labels, plan):
    start, goal, wheel, choices = match
    trip = dict(start=start, goal=goal, wheelchair=wheel)
    context = dict(dept=goal.removeprefix("khoa:") if goal.startswith("khoa:") else "",
                   insured=ctx["insured"], trip=trip)
    if not start or not goal:
        need = "điểm xuất phát" if not start else "điểm đến"
        title = "Bạn đang đứng ở đâu?" if not start else "Bạn muốn đến khoa hoặc phòng nào?"
        if choices:
            title = f"Bạn muốn chọn {need} nào?"
        if not choices:
            choices = (["cong-chinh", "cong-tay", "loi-ma-lo", "quay-tiep-nhan", "khoa:pharmacy"] if not start else
                       ["khoa:general", "khoa:lab", "khoa:eye", "khoa:ent"])
        known = ("Điểm đến đã chọn là " + labels[goal] + ". " if goal else
                 "Bạn đang ở " + labels[start] + ". " if start else "")
        if not start:
            known += "Trợ lý không tự định vị. "
        return dict(title=title, text=known+f"Hãy chọn {need} hoặc nhập tên trên biển chỉ dẫn.",
                    intent="clarify", handledBy="navigation", resolved=False, ctx=context,
                    chips=[labels[key] for key in choices], actions=[])
    route = plan(start, goal, wheel)
    title = f"{labels[start]} → {labels[goal]}"
    text = route["summary"]
    if route.get("inference"):
        text += " " + route["inference"]
    for i, step in enumerate(route["steps"], 1):
        text += f"\n{i}. {step['fromLabel']} → {step['toLabel']} ({step['meters']} m). {step['instruction']}"
    return dict(title=title, text=text, intent="route", handledBy="atlas", ctx=context,
                route=route, resolved=route["ok"], sample=False, source=route["source"],
                actions=[], chips=["Đảo chiều", "Đường ngắn nhất" if wheel else "Đi xe lăn"])
