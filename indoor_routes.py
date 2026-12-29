"""Bố trí mô phỏng tách riêng với dữ liệu đo và các lối đã phê duyệt."""
from collections import defaultdict
from functools import lru_cache
import heapq
import json
import math
from pathlib import Path

LAYOUT = json.loads((Path(__file__).parent / "static" / "campus-layout.json").read_text(encoding="utf8"))
ROOMS = LAYOUT["rooms"]
LEVELS = ("Tầng trệt", "Lầu 1", "Lầu 2")
LIFT = LAYOUT["lift"]
ENTRIES = LAYOUT["entrances"]
BRIDGE = LAYOUT["bridge"]
SIN, COS = math.sin(LAYOUT["angle"]), math.cos(LAYOUT["angle"])


def world(vertex):
    u, v, floor = vertex
    x, z = LAYOUT["origin"]
    return [round(x + u*COS + v*SIN, 4), round(z - u*SIN + v*COS, 4), round(floor*LAYOUT["rise"], 3)]


def info(key):
    room = ROOMS[key]
    x, z, _ = world((*room["door"], room["floor"]))
    block = "Khu E" if room.get("block") == "E" else "Khối chính"
    return dict(x=x, z=z, floor=room["floor"], area=block, label=block + " · " + LEVELS[room["floor"]])


def geometry():
    """Tách các đoạn ngang/dọc ở mọi giao điểm và nhánh tới cửa phòng."""
    lines = []
    places = {}
    def line(floor, points):
        for a, b in zip(points, points[1:]):
            assert (a[0] == b[0]) != (a[1] == b[1])
            lines.append(((*a, floor), (*b, floor)))

    for floor in range(len(LEVELS)):
        for segment in LAYOUT["hallways"]:
            line(floor, segment)
    for key, data in ENTRIES.items():
        line(0, data["line"])
        places["door:"+key] = (*data["line"][0], 0)
    line(1, BRIDGE)
    for key, room in ROOMS.items():
        u, v = room["door"]
        floor = room["floor"]
        places[key] = (u, v, floor)
        if room.get("block") == "E":
            line(floor, [BRIDGE[-1], [u, BRIDGE[-1][1]], [u, v]])
        else:
            line(floor, [[u, 11 if v<30 else 44], [u, v]])
    vertices = set(p for segment in lines for p in segment)
    graph = defaultdict(dict)
    for a, b in lines:
        on_line = sorted(p for p in vertices if all(min(x,y)<=z<=max(x,y) for x,y,z in zip(a,b,p)))
        for p, q in zip(on_line, on_line[1:]):
            graph[p][q] = graph[q][p] = math.dist(p,q)
    for floor in range(len(LEVELS)):
        for lower in range(floor):
            a, b = (*LIFT, floor), (*LIFT, lower)
            graph[a][b] = graph[b][a] = (floor-lower)*LAYOUT["rise"]
    return places, graph


DOORS, GRAPH = geometry()


@lru_cache(maxsize=600)
def shortest(a, b):
    if a > b:
        cost, path = shortest(b,a)
        return cost, path[::-1]
    start, end = DOORS[a], DOORS[b]
    queue = [(0, start, (start,))]
    seen = set()
    while queue:
        cost, vertex, path = heapq.heappop(queue)
        if vertex in seen:
            continue
        seen.add(vertex)
        if vertex == end:
            return cost, path
        for p, meters in GRAPH[vertex].items():
            if p not in seen:
                heapq.heappush(queue, (cost+meters,p,path+(p,)))
    raise ValueError("Sơ đồ mô phỏng thiếu lối nối")


def distance(points):
    return sum(math.dist(p,q) for p,q in zip(points,points[1:]))


def simplify(vertices):
    # Chỉ bỏ các điểm thẳng hàng giữa hai ngã rẽ.
    kept = [vertices[0]]
    for a,b,c in zip(vertices,vertices[1:],vertices[2:]):
        if not (a[0]==b[0]==c[0] or a[1]==b[1]==c[1]):
            kept.append(b)
    return kept + [vertices[-1]]


def inside(a,b,labels,instruction):
    _, path = shortest(a,b)
    stops = {0:(a,labels[a]), len(path)-1:(b,labels[b])}
    for i,vertex in enumerate(path):
        u,v,f = vertex
        if [u,v] == LIFT:
            stops[i] = (f"lift:{f}", "Thang máy · "+LEVELS[f])
        if f==1 and [u,v] in BRIDGE[1:3]:
            east = [u,v] == BRIDGE[2]
            stops[i] = ("bridge:e","Đầu cầu khu E") if east else ("bridge:a","Đầu cầu khối chính")
    result = []
    indices = sorted(stops)
    for first,last in zip(indices,indices[1:]):
        src,name = stops[first]
        dest,label = stops[last]
        f, target_floor = path[first][2],path[last][2]
        pts = [world(p) for p in simplify(path[first:last+1])]
        kind = "corridor"
        if f!=target_floor:
            kind = "lift"
            verb = "lên" if target_floor>f else "xuống"
            detail = f"Đi thang máy {verb} {LEVELS[target_floor].lower()}."
        elif src.startswith("bridge:") and dest.startswith("bridge:"):
            kind = "bridge"
            detail = "Qua cầu nối đến " + ("khu E." if dest.endswith(":e") else "khối chính.")
        else:
            detail = instruction(pts,None).replace("đường nội bộ","hành lang")
        result.append({"from":src,"to":dest,"fromLabel":name,"toLabel":label,
                       "floor":f,"toFloor":target_floor,"points":pts,"kind":kind,"instruction":detail})
    return result


def plan(start, goal, places, outside, instruction):
    labels = {k:row["label"] for k,row in places.items()}
    labels.update({"door:"+k:v["label"] for k,v in ENTRIES.items()})
    if start in ROOMS and goal in ROOMS:
        steps = inside(start,goal,labels,instruction)
    else:
        reverse = start in ROOMS
        landmark, room = (goal,start) if reverse else (start,goal)
        options = []
        for k in ENTRIES:
            street = outside(landmark,k)
            if not street and landmark!=k:
                continue
            door = "door:"+k
            point = [places[k]["x"],places[k]["z"],0]
            boundary = [point,world(DOORS[door])]
            total = sum(distance(s["points"]) for s in street) + distance(boundary) + shortest(door,room)[0]
            options.append((total,k,boundary))
        if not options:
            return None
        _,k,boundary = min(options)
        door = "door:"+k
        street = outside(k,landmark) if reverse else outside(landmark,k)
        for step in street:
            step.update(kind="outside",floor=0,toFloor=0,points=[[*p,0] for p in step["points"]])
        origin,target = (door,k) if reverse else (k,door)
        entry = {"from":origin,"to":target,"fromLabel":labels[origin],"toLabel":labels[target],
                 "floor":0,"toFloor":0,"points":boundary[::-1] if reverse else boundary,
                 "kind":"entry","instruction":"Ra sân theo lối mô phỏng." if reverse else "Từ sân đi vào sảnh mô phỏng."}
        steps = (inside(room,door,labels,instruction)+[entry]+street if reverse else
                 street+[entry]+inside(door,room,labels,instruction))
    # Phân bổ làm tròn để tổng bảng chỉ dẫn luôn bằng độ dài toàn tuyến làm tròn.
    total = 0
    for step in steps:
        end = total + distance(step["points"])
        step.update(meters=round(end)-round(total),wheelchair=None,sample=False,
                    simulated=step["kind"]!="outside")
        total = end
    along = sum(s["meters"] for s in steps if s["kind"]=="outside")
    rise = sum(s["meters"] for s in steps if s["kind"]=="lift")
    return dict(steps=steps,ok=True,reason="simulation",estimated=True,distance=round(total),
                outdoorMeters=along,modelMeters=round(total)-along,liftMeters=rise,
                layoutVersion=LAYOUT["version"])
