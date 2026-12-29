"""Thông tin công bố và mạng đường ngoài nhà. Không suy ra phòng từ vị trí tòa nhà."""
from __future__ import annotations

from collections import defaultdict
import heapq
import json
import math
import re
from pathlib import Path

from catalog import BASE, DEPTS, OUT, NHI, VAX
import indoor_routes as indoor

GEO = json.loads((Path(__file__).parent / "static" / "campus-osm.json").read_text(encoding="utf8"))
OSM = "https://www.openstreetmap.org/way/458857428"
PHOTO = "https://thanhnienviet.vn/benh-vien-da-khoa-binh-tan-doi-ten-giu-vung-hang-i-khang-dinh-cam-ket-vi-suc-khoe-cong-dong-209250828111049655.htm"
RECORDS = BASE + "hoi-dap-tra-loi/170"
STAFF = "https://bvbinhtan.vn/tin-tuc/104/phong-to-chuc-can-bo-ket-noi-ho-tro-vuon-xa"
FRONT = "san-truoc"
# The numbered gate is an interpretation of the entrance photo and the mapped driveway.
LANDMARKS = {
    "cong-chinh": ("Cổng chính", "8096074104", ["cổng số 1", "cổng 1", "cổng chính Hương lộ 2"]),
    "cong-tay": ("Cổng phía tây", "5769581821", ["cổng tây", "cổng phía tây Hương lộ 2"]),
    "loi-ma-lo": ("Lối Mã Lò phía bắc", "11335410147", ["lối mã lò", "cổng mã lò", "cổng phía đông"]),
    FRONT: ("Sân trước khối chính", "5769581836", ["sân trước", "sân trước tòa chính"]),
    "san-tay": ("Ngã rẽ sân phía tây", "5769581828", ["sân tây", "sân phía tây"]),
    "san-dong": ("Ngã rẽ sân phía đông", "5769581832", ["sân đông", "sân phía đông"]),
    "loi-tay-nam": ("Cuối lối tây nam", "9966221664", ["lối tây nam"]),
    "san-sau": ("Sân sau phía đông", "5769630727", ["sân sau"]),
}
EXTRA = {
    "ho-so": ("Tổ Hồ sơ bệnh án", ["tổ hồ sơ", "phòng hồ sơ bệnh án"]),
    "to-chuc": ("Phòng Tổ chức cán bộ", ["tổ chức cán bộ", "phòng tccb"]),
}
OUTPATIENT = {"internal", "surgery", "ob", "pedi", "derm", "tcm", "ent", "eye", "dental"}


def directory():
    records = {}
    def row(key, label, kind="department", where="", floor=None, source="", anchor="", scope="unknown"):
        entry = dict(id=key, label=label, kind=kind, where=where, floor=floor,
                     source=source, anchor=anchor, scope=scope)
        if key in LANDMARKS:
            entry["x"], entry["z"] = GEO["points"][LANDMARKS[key][1]]
        records[key] = entry

    for key, (label, ref, _) in LANDMARKS.items():
        row(key, label, "public", "Ngoài trời", source="https://www.openstreetmap.org/node/" + ref,
            anchor=key, scope="outside")
    row("quay-tiep-nhan", "Quầy tiếp nhận", "public")
    for d, label in DEPTS.items():
        key = "khoa:" + d
        if d == "general" or d in OUTPATIENT:
            reception = "Đăng ký tại Khoa Khám bệnh · " if d != "general" else ""
            row(key, label, where=reception + "Tòa A · Lầu 1 · Cổng 1", floor=1,
                source=OUT, anchor=FRONT, scope="reception" if reception else "area")
        elif d == "vaccine":
            row(key, label, where="Khu Khám bệnh Dịch vụ · Khu A · Lầu 1", floor=1,
                source=VAX, anchor=FRONT, scope="area")
        elif d == "pediWard":
            row(key, label, where="Khu E · Lầu 1", floor=1, source=NHI, scope="unplaced")
        else:
            row(key, label)
    row("ho-so", EXTRA["ho-so"][0], "office", "Tòa nhà chính · Lầu 2", 2, RECORDS, FRONT, "area")
    row("to-chuc", EXTRA["to-chuc"][0], "office", "Khu Hành chính · Lầu 2", 2, STAFF, scope="unplaced")
    return records


PLACES = directory()
for room_id in indoor.ROOMS:
    PLACES[room_id]["simulation"] = indoor.info(room_id)
BY_NODE = {v[1]: key for key, v in LANDMARKS.items()}
NETWORK = defaultdict(list)
for path in GEO["paths"]:
    for a, b in zip(path, path[1:]):
        if a in GEO["closed"] or b in GEO["closed"]:
            continue
        length = math.dist(GEO["points"][a], GEO["points"][b])
        NETWORK[a].append((b, length))
        NETWORK[b].append((a, length))


def locations(mongo):
    """Retain vocabulary from MongoDB but only resolve known destinations."""
    by_id = {x["id"]: x.copy() for x in mongo if x["id"] in PLACES}
    # Tên đang hiển thị trên bản đồ luôn tra được, kể cả khi thiếu bí danh trong MongoDB.
    extra = {**LANDMARKS, **EXTRA}
    for key, place in PLACES.items():
        name = place["label"]
        loc = by_id.setdefault(key, dict(id=key, name=name))
        aliases = extra[key][-1] if key in extra else []
        loc["aliases"] = list(loc.get("aliases", [])) + [name, *aliases]
    return list(by_id.values())


def outside(start, goal):
    """Shortest connected centerline, stopping at named junctions. No straight-line gaps."""
    if not start or not goal or start == goal:
        return []
    a, b = LANDMARKS[start][1], LANDMARKS[goal][1]
    queue = [(0, a, [a])]
    seen = set()
    while queue:
        total, u, refs = heapq.heappop(queue)
        if u in seen:
            continue
        seen.add(u)
        if u == b:
            return legs(refs)
        for v, length in NETWORK[u]:
            if v not in seen:
                heapq.heappush(queue, (total + length, v, refs + [v]))
    return []


def bearing(a, b):
    return math.degrees(math.atan2(b[0]-a[0], a[1]-b[1])) % 360


def turn(previous, current):
    angle = (current-previous+180) % 360 - 180
    return ("rẽ phải" if angle > 0 else "rẽ trái") if abs(angle) >= 37 else ""


def instruction(pts, incoming):
    """Các hướng rẽ lấy từ góc giữa hai đoạn tim đường kế tiếp."""
    first = bearing(*pts[:2])
    compass = ("bắc","đông bắc","đông","đông nam","nam","tây nam","tây","tây bắc")
    aim = "theo đường nội bộ hướng " + compass[int((first+22.5)//45) % 8]
    change = turn(incoming, first) if incoming is not None else ""
    prefix = change + ", đi " if change else "đi "
    parts = [(prefix + aim).capitalize()]
    meters, last = 0, first
    for j in range(1, len(pts)-1):
        meters += math.dist(pts[j-1], pts[j])
        direction = bearing(pts[j], pts[j+1])
        bend = turn(last, direction)
        if bend:
            parts.append(f"Sau khoảng {round(meters)} m, {bend}")
            meters = 0
        last = direction
    return ". ".join(parts) + "."


def legs(refs):
    result = []
    distance = 0
    begin = 0
    for i in range(1, len(refs)):
        if refs[i] not in BY_NODE:
            continue
        pts = [GEO["points"][r] for r in refs[begin:i+1]]
        start, goal = BY_NODE[refs[begin]], BY_NODE[refs[i]]
        cumulative = distance + sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))
        label = PLACES[goal]["label"]
        incoming = bearing(GEO["points"][refs[begin-1]], pts[0]) if begin else None
        result.append(dict(**{"from":start}, to=goal, fromLabel=PLACES[start]["label"], toLabel=label,
                           points=pts, meters=round(cumulative)-round(distance), wheelchair=None,
                           sample=False, instruction=instruction(pts, incoming)))
        begin, distance = i, cumulative
    return result


def describe(key):
    p = PLACES[key]
    if p["scope"] == "outside":
        return ""
    if not p["where"]:
        return p["label"] + " chưa có vị trí chính xác trên sơ đồ. Hãy đối chiếu phiếu hoặc hỏi quầy hướng dẫn."
    sentence = p["label"] + " ở " + p["where"].replace(" · ", ", ") + "."
    if p["scope"] == "reception":
        sentence = "Đăng ký khám " + p["label"] + " tại Khoa Khám bệnh, Tòa A, Lầu 1, Cổng 1. Xem số phòng trên phiếu khám."
    if p["scope"] == "unplaced":
        sentence += " Chưa định vị được khu này trên bản đồ."
    return sentence


def directory_reply(s, ctx):
    """Tra lầu hoặc khu theo tên công bố, không buộc người hỏi nhập điểm đi."""
    title, text, source, selected, floor = "", "", "", "", None
    query = re.search(r"\b(?:lau|tang) (tret|0|1|2|mot|hai)\b", s)
    listing = re.search(r"\b(?:khoa (?:nao|gi)|phong (?:nao|gi)|co gi|nhung khoa|cac khoa|danh sach|so do|ban do)\b", s)
    if query and listing and not re.search(r"\b(?:den|sang|qua|bao xa|chi duong|dung o)\b", s):
        floor = {"tret":0, "0":0, "1":1, "2":2, "mot":1, "hai":2}[query[1]]
        title = indoor.LEVELS[floor] + " · Sơ đồ mô phỏng"
        names = [PLACES[k]["label"] + (" (khu E)" if v.get("block")=="E" else "")
                 for k,v in indoor.ROOMS.items() if v["floor"]==floor]
        text = "Trong mô hình, " + indoor.LEVELS[floor].lower() + " có " + ", ".join(names) + "."
        text += " Vị trí các cửa phòng được ước tính. Hãy theo biển chỉ dẫn khi đến bệnh viện."
        source = (OSM, OUT, RECORDS)[floor]
    elif re.search(r"\b(?:o dau|nam dau|tang may|lau may|cho nao|khu nao|vi tri)\b", s) and not re.search(
            r"\b(?:tu|den|sang|dung o|bao xa|chi duong|thu tuc|xin cap|lam sao)\b",s):
        matches = [k for k,pattern in (("ho-so", r"\b(?:to|phong) ho so benh an\b"),
                                        ("to-chuc", r"\b(?:to chuc can bo|phong tccb)\b")) if re.search(pattern,s)]
        if len(matches)!=1:
            return None
        selected = matches[0]
        row = PLACES[selected]
        title, text, source = row["label"], describe(selected), row["source"]
        floor = row["simulation"]["floor"]
    if not text:
        return None
    view = {"atlas":True, "from":"", "to":selected, "startInfo":None, "goalInfo":PLACES.get(selected),
            "fromLabel":"", "toLabel":title, "reason":"directory", "ok":False, "wheelchair":False,
            "steps":[], "distance":None, "outdoorMeters":None, "summary":text, "focusFloor":floor}
    return dict(intent="place", title=title, text=text, handledBy="directory", route=view,
                source=source, sample=False, resolved=True, actions=[], chips=[],
                ctx=dict(dept="", insured=ctx["insured"], trip=dict(start="", goal=selected, wheelchair=False)))


def plan(start, goal, wheelchair, survey):
    p, q = PLACES.get(start), PLACES.get(goal)
    result = {"atlas": True, "from": start, "to": goal, "fromLabel": p["label"] if p else "",
              "toLabel": q["label"] if q else "", "startInfo": p, "goalInfo": q,
              "sample": False, "wheelchair": wheelchair, "distance": None, "outdoorMeters": None,
              "steps": [], "ok": False, "reason": "unknown_location", "source": OSM,
              "summary": "Chưa xác định được địa điểm. Vui lòng chọn lại trên danh sách."}
    if not p or not q:
        return result
    source = q["source"] or p["source"] or OSM
    result.update(source=source)
    here = [describe(key) for key in dict.fromkeys((start, goal))]
    if survey["ok"]:
        result.update(survey)
        if start == goal:
            text = "Hai lựa chọn trùng nhau (0 m)."
        else:
            text = f"Tuyến đã duyệt dài {survey['distance']} m. Chưa có tọa độ để vẽ tuyến này."
            result.update(reason="survey")
    elif start in indoor.ROOMS or goal in indoor.ROOMS:
        estimate = indoor.plan(start,goal,PLACES,outside,instruction)
        if not estimate:
            result.update(reason="no_path",summary="Mô hình chưa kết nối được hai điểm.")
            return result
        result.update(estimate)
        def where(node):
            label = node["label"]
            if not node.get("simulation"):
                return label
            detail = node["where"] if node["scope"]=="area" else node["simulation"]["label"]
            return f"{label} ({detail})"
        result["summary"] = (f"Lộ trình mô phỏng khoảng {estimate['distance']} m từ {where(p)} đến {where(q)}. "
                             "Vị trí phòng và đường đi được ước tính. Hãy theo biển chỉ dẫn tại bệnh viện.")
        if wheelchair:
            result["wheelchairVerified"] = False
            result["summary"] += " Chưa xác minh lối đi xe lăn thực tế."
        return result
    elif wheelchair:
        result.update(reason="access_unknown")
        text = "Chưa xác minh lối đi xe lăn giữa hai điểm. Hãy hỏi nhân viên về lối không bậc và thang máy."
    else:
        steps = outside(p["anchor"], q["anchor"])
        if steps:
            length = sum(s["meters"] for s in steps)
            result.update(steps=steps, outdoorMeters=length)
            if p["scope"] == q["scope"] == "outside":
                result.update(ok=True, reason="outside", distance=length)
                text = f"Khoảng {length} m theo tim đường nội bộ trên bản đồ."
            else:
                result.update(reason="partial")
                text = (f"Chỉ tính đoạn ngoài trời từ {steps[0]['fromLabel']} đến {steps[-1]['toLabel']}, "
                        f"khoảng {length} m. Chưa có số đo đoạn trong nhà và tổng quãng đường.")
            text += " Đối chiếu biển chỉ dẫn và lối dành cho người đi bộ tại chỗ."
        else:
            result.update(reason="indoor_unknown")
            text = "Chưa có tuyến đã đo giữa hai điểm."
    result["summary"] = " ".join(s for s in [*here, text] if s)
    if "cong-chinh" in (start, goal) or any(v["anchor"] == FRONT and v["id"].startswith("khoa:") for v in (p, q)):
        result["inference"] = "Vị trí Cổng 1 và sân phía trước khu A được suy ra từ ảnh mặt tiền và bản đồ."
        result["photo"] = PHOTO
    return result
