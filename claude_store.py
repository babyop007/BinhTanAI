"""Lớp lưu trữ MongoDB cho Bình Tân AI (bản Claude).

- Mọi kho tri thức, quy trình, tuyến đường, thống kê đều đọc/ghi MongoDB (mặc định
  mongodb://127.0.0.1:27017, DB binhtan_ai; đổi bằng BVBT_MONGO_URL).
- Nếu URL là localhost và chưa có mongod, tự khởi động runtime/mongodb/bin/mongod.exe
  với dbpath trong thư mục dữ liệu app (BINHTAN_DATA/mongo-data).
- Lược đồ cố định: mỗi collection có $jsonSchema required + additionalProperties=false.
- Khi DB rỗng: nhập dữ liệu từ SQLite cũ claude_ai.sqlite3 nếu có, sau đó bù dữ liệu
  mẫu đủ dòng/cột (mọi dòng mẫu đều sample=true và ghi rõ nguồn "Dữ liệu mẫu").
"""
from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from chat_reference import invalidate, reference, public_chat

from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument
from pymongo.errors import CollectionInvalid, ConnectionFailure, PyMongoError
from pymongo import UpdateOne
from mongo_batch import Batch

ROOT = Path(__file__).parent
DATA = Path(os.environ.get("BINHTAN_DATA", Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "BinhTanAI"))
SQLITE_OLD = DATA / "claude_ai.sqlite3"
MONGO_URL = (os.environ.get("BVBT_MONGO_URL") or "mongodb://127.0.0.1:27017").strip()
DB_NAME = (os.environ.get("BVBT_MONGO_DB") or "binhtan_ai").strip()
VN_TZ = timezone(timedelta(hours=7))

_TERM_PROPERTIES = {
    **{field: {"bsonType": "string", "minLength": 1, "maxLength": 500}
       for field in ("id", "term", "definition", "sourceLabel", "updated")},
    "kind": {"enum": ["word", "condition", "symptom", "department", "service", "place",
                      "document", "insurance", "person", "test", "measure"]},
    **{field: {"bsonType": "string", "maxLength": 300}
       for field in ("example", "sourceHref", "dept", "condition", "flow", "routeAs")},
    **{field: {"bsonType": "array", "minItems": int(field == "keys"), "uniqueItems": True,
               "items": {"bsonType": "string", "minLength": 1, "maxLength": 120}}
       for field in ("aliases", "abbreviations", "cues", "keys")},
    "enabled": {"bsonType": "bool"}, "sample": {"bsonType": "bool"},
}

_client: MongoClient | None = None
_client_lock = Lock()
_server_proc: subprocess.Popen | None = None
_last_start_attempt = 0.0
_last_error = ""

# ---- lược đồ cố định: tên cột (field) và kiểu cho từng collection -----------------
SCHEMAS: dict[str, dict] = {
    "terms": {
        "bsonType": "object", "additionalProperties": False,
        "required": list(_TERM_PROPERTIES), "properties": _TERM_PROPERTIES,
    },
    "kb": {
        "bsonType": "object",
        "additionalProperties": False,
        "required": ["id", "title", "content", "keywords", "audience", "sourceLabel", "sourceHref", "sample", "updated"],
        "properties": {
            "id": {"bsonType": "string"},
            "title": {"bsonType": "string"},
            "content": {"bsonType": "string"},
            "keywords": {"bsonType": "array", "items": {"bsonType": "string"}},
            "audience": {"enum": ["patient", "staff", "both"]},
            "sourceLabel": {"bsonType": "string"},
            "sourceHref": {"bsonType": "string"},
            "sample": {"bsonType": "bool"},
            "updated": {"bsonType": "string"},
        },
    },
    "procedures": {
        "bsonType": "object",
        "additionalProperties": False,
        "required": ["id", "title", "stepsTotal", "approved", "updated"],
        "properties": {
            "id": {"bsonType": "string"},
            "title": {"bsonType": "string"},
            "stepsTotal": {"bsonType": "int"},
            "approved": {"bsonType": "bool"},
            "updated": {"bsonType": "string"},
        },
    },
    "edges": {
        "bsonType": "object",
        "additionalProperties": False,
        "required": ["id", "from", "to", "meters", "wheelchair", "instruction", "verified", "sample", "updated"],
        "properties": {
            "id": {"bsonType": "int"},
            "from": {"bsonType": "string"},
            "to": {"bsonType": "string"},
            "meters": {"bsonType": "int", "minimum": 1, "maximum": 2000},
            "wheelchair": {"bsonType": "bool"},
            "instruction": {"bsonType": "string"},
            "verified": {"bsonType": "bool"},
            "sample": {"bsonType": "bool"},
            "updated": {"bsonType": "string"},
        },
    },
    "events": {
        "bsonType": "object",
        "additionalProperties": False,
        "required": ["occurredAt", "day", "mode", "intent", "resolved", "latencyMs"],
        "properties": {
            "occurredAt": {"bsonType": "string"},
            "day": {"bsonType": "string"},
            "mode": {"enum": ["patient", "staff"]},
            "intent": {"bsonType": "string"},
            "resolved": {"bsonType": "bool"},
            "latencyMs": {"bsonType": "int"},
        },
    },
    "unanswered": {
        "bsonType": "object",
        "additionalProperties": False,
        "required": ["questionHash", "day", "mode", "intent", "count", "lastAt"],
        "properties": {
            "questionHash": {"bsonType": "string"},
            "day": {"bsonType": "string"},
            "mode": {"enum": ["patient", "staff"]},
            "intent": {"bsonType": "string"},
            "count": {"bsonType": "int"},
            "lastAt": {"bsonType": "string"},
        },
    },
    # ---- các lớp dữ liệu truy vấn trực tiếp của chatbot (không phải agent) ----
    "conditions": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["id", "name", "aliases", "symptoms", "triage", "dept", "deptName", "steps", "documents", "urgentSigns", "needsMedicalStaff", "sourceLabel", "sourceHref", "sample", "updated"],
        "properties": {
            "id": {"bsonType": "string"}, "name": {"bsonType": "string"},
            "aliases": {"bsonType": "array", "items": {"bsonType": "string"}},
            "symptoms": {"bsonType": "array", "items": {"bsonType": "string"}},
            "triage": {"enum": ["routine", "priority", "emergency"]},
            "dept": {"bsonType": "string"}, "deptName": {"bsonType": "string"},
            "steps": {"bsonType": "array", "items": {"bsonType": "string"}},
            "documents": {"bsonType": "array", "items": {"bsonType": "string"}},
            "urgentSigns": {"bsonType": "array", "items": {"bsonType": "string"}},
            "needsMedicalStaff": {"bsonType": "bool"},
            "sourceLabel": {"bsonType": "string"}, "sourceHref": {"bsonType": "string"},
            "sample": {"bsonType": "bool"}, "updated": {"bsonType": "string"},
        },
    },
    "departments": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["id", "name", "aliases", "role", "where", "arrival", "registration", "hours", "documents", "services", "sourceLabel", "sourceHref", "sample", "updated"],
        "properties": {
            "id": {"bsonType": "string"}, "name": {"bsonType": "string"},
            "aliases": {"bsonType": "array", "items": {"bsonType": "string"}},
            "role": {"bsonType": "string"}, "where": {"bsonType": "string"},
            "arrival": {"bsonType": "string"}, "registration": {"bsonType": "string"},
            "hours": {"bsonType": "string"},
            "documents": {"bsonType": "array", "items": {"bsonType": "string"}},
            "services": {"bsonType": "array", "items": {"bsonType": "string"}},
            "sourceLabel": {"bsonType": "string"}, "sourceHref": {"bsonType": "string"},
            "sample": {"bsonType": "bool"}, "updated": {"bsonType": "string"},
        },
    },
    "locations": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["id", "name", "aliases", "kind", "dept", "where", "note", "sample", "updated"],
        "properties": {
            "id": {"bsonType": "string"}, "name": {"bsonType": "string"},
            "aliases": {"bsonType": "array", "items": {"bsonType": "string"}},
            "kind": {"enum": ["entrance", "counter", "department", "service"]},
            "dept": {"bsonType": "string"}, "where": {"bsonType": "string"},
            "note": {"bsonType": "string"},
            "sample": {"bsonType": "bool"}, "updated": {"bsonType": "string"},
        },
    },
    "meta": {
        "bsonType": "object",
        "additionalProperties": False,
        "required": ["name", "value"],
        "properties": {"name": {"bsonType": "string"}, "value": {"bsonType": "string"}},
    },
    # ---- dữ liệu của app Codex, chuyển từ SQLite local.sqlite3 sang MongoDB ----
    "users": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["name", "role", "salt", "pw"],
        "properties": {
            "name": {"bsonType": "string"}, "role": {"bsonType": "string"},
            "salt": {"bsonType": "string"}, "pw": {"bsonType": "string"},
        },
    },
    "memberships": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["name", "dept", "active"],
        "properties": {"name": {"bsonType": "string"}, "dept": {"bsonType": "string"}, "active": {"bsonType": "int"}},
    },
    "records": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["id", "title", "body", "src", "level", "state", "kind", "expires", "version", "updated", "owner"],
        "properties": {
            "id": {"bsonType": "int"}, "title": {"bsonType": "string"}, "body": {"bsonType": ["binData", "string"]},
            "src": {"bsonType": "string"}, "level": {"bsonType": "string"}, "state": {"bsonType": "string"},
            "kind": {"bsonType": "string"}, "expires": {"bsonType": "string"}, "version": {"bsonType": "int"},
            "updated": {"bsonType": "string"}, "owner": {"bsonType": "string"},
        },
    },
    "history": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["rid", "version", "record"],
        "properties": {"rid": {"bsonType": "int"}, "version": {"bsonType": "int"}, "record": {"bsonType": ["binData", "string"]}},
    },
    "codex_events": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["ts", "kind", "dept", "score"],
        "properties": {"ts": {"bsonType": "string"}, "kind": {"bsonType": "string"}, "dept": {"bsonType": "string"}, "score": {"bsonType": ["int", "null"]}},
    },
    "audit": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["ts", "actor", "action", "item"],
        "properties": {"ts": {"bsonType": "string"}, "actor": {"bsonType": "string"}, "action": {"bsonType": "string"}, "item": {"bsonType": "string"}},
    },
    "preferences": {
        "bsonType": "object", "additionalProperties": False,
        "required": ["name", "value"],
        "properties": {"name": {"bsonType": "string"}, "value": {"bsonType": "string"}},
    },
}

# ---- dữ liệu mẫu: đủ dòng, đủ cột, ghi rõ nguồn mẫu ------------------------------
SAMPLE_NOTE = "Dữ liệu mẫu (chưa được bệnh viện phê duyệt)"
KB_SEED = [
    ("Bảng giá dịch vụ (dữ liệu mẫu)", "Giá minh họa, KHÔNG phải giá công bố: khám bệnh 150.000đ; siêu âm 220.000đ; X-quang 180.000đ; xét nghiệm công thức máu 90.000đ. Giá thật xem tại quầy hoặc trang công khai của bệnh viện.", ["gia kham", "bang gia mau", "chi phi", "bao nhieu tien"], "patient"),
    ("Danh bạ nội bộ (dữ liệu mẫu)", "Số máy lẻ minh họa: hành chính 102; điều dưỡng 103; dược 104; kỹ thuật 105. Không dùng để liên lạc thật.", ["danh ba noi bo", "may le", "so noi bo", "lien lac noi bo"], "staff"),
    ("Biểu mẫu thường dùng (dữ liệu mẫu)", "Mẫu phiếu đề nghị minh họa: ghi rõ khoa, người đề nghị, nội dung; nộp tại bộ phận hành chính. Đây là mẫu, chưa được phê duyệt.", ["bieu mau", "mau phieu", "phieu de nghi"], "staff"),
    ("Giờ làm việc (dữ liệu mẫu)", "Giờ minh họa: sáng 07:00–11:30, chiều 13:00–16:30, thứ Hai đến thứ Sáu; thứ Bảy, Chủ nhật và ngày lễ chỉ tiếp nhận theo phân công. Vui lòng gọi kênh liên hệ của bệnh viện để xác nhận.", ["gio lam viec", "gio kham", "lich lam", "may gio"], "patient"),
    ("Giấy tờ khám BHYT (dữ liệu mẫu)", "Danh sách minh họa: căn cước gắn chip hoặc VNeID, thẻ BHYT nếu chưa tra được trên căn cước, giấy chuyển tuyến nếu có. Quy định thực tế cần đối chiếu tại quầy.", ["bhyt", "giay to", "can mang", "kham bhyt"], "patient"),
    ("Đặt khám YouMed (dữ liệu mẫu)", "Các bước minh họa: kiểm tra đúng Bệnh viện Đa khoa Bình Tân trên YouMed, chọn dịch vụ và khung giờ còn nhận, hoàn tất trên hệ thống, kiểm tra trạng thái xác nhận trước khi đi.", ["dat kham", "dat lich", "youmed", "book"], "patient"),
    ("Quy trình khám lần đầu (dữ liệu mẫu)", "Mô tả minh họa: hỏi bàn hướng dẫn nơi đăng ký và giấy tờ, đăng ký chuyên khoa nhận phiếu, đến phòng trên phiếu và theo dõi lượt gọi, thực hiện chỉ định nếu có, hoàn tất thanh toán và nhận thuốc nếu có.", ["kham lan dau", "quy trinh kham", "cac buoc"], "patient"),
    ("Đau bụng — nên đến đâu (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: bạn có thể đến Khoa Khám bệnh, đăng ký tại quầy tiếp nhận để được bác sĩ khám. Nếu đau dữ dội kéo dài, bụng cứng, nôn ra máu, đi ngoài phân đen, sốt cao hoặc choáng, hãy đến Cấp cứu ngay hoặc gọi 028.3754.1784.", ["dau bung", "dau bao tu", "dau da day", "di kham", "kham benh"], "patient"),
    ("Đau đầu — nên đến đâu (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: đăng ký khám tại Khoa Khám bệnh để bác sĩ đánh giá. Nếu đau đầu dữ dội đột ngột, yếu liệt tay chân, méo miệng, nói khó, co giật hoặc sốt cao kèm cứng cổ, hãy đến Cấp cứu ngay.", ["dau dau", "nhuc dau", "dau nua dau"], "patient"),
    ("Sốt — nên đến đâu (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: người lớn sốt đến Khoa Khám bệnh; trẻ em đến Khu Khám Nhi. Nếu sốt cao kèm co giật, khó thở, lơ mơ hoặc sốt kéo dài nhiều ngày, hãy đến Cấp cứu ngay.", ["sot", "bi sot", "sot cao", "cam sot"], "patient"),
    ("Ho — nên đến đâu (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: ho kéo dài bạn có thể đăng ký khám tại Khoa Khám bệnh. Nếu khó thở, đau ngực, ho ra máu hoặc môi tím tái, hãy đến Cấp cứu ngay.", ["ho", "ho khan", "ho co dom"], "patient"),
    ("Đau họng — nên đến đâu (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: đau họng, khó nuốt mới xuất hiện nên đăng ký khám tại Khoa Khám bệnh để bác sĩ đánh giá. Nếu khó thở hoặc không nuốt được nước bọt, hãy đến Cấp cứu ngay.", ["dau hong", "viem hong", "kho nuot"], "patient"),
    ("Chóng mặt, buồn nôn — nên đến đâu (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: chóng mặt nhẹ có thể đăng ký khám tại Khoa Khám bệnh. Nếu ngất xỉu, yếu liệt, nói khó, đau ngực hoặc nôn ra máu, hãy đến Cấp cứu ngay.", ["chong mat", "buon non", "non", "ngat xiu"], "patient"),
    ("Tiêu chảy, đi ngoài nhiều (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: đi ngoài nhiều lần bạn có thể đăng ký khám tại Khoa Khám bệnh. Nếu đi ngoài ra máu, mất nước nhiều (khát nước, tiểu ít), lơ mơ hoặc sốt cao, hãy đến Cấp cứu ngay.", ["tieu chay", "di ngoai nhieu", "di tieu chay"], "patient"),
    ("Táo bón (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: táo bón kéo dài bạn có thể đăng ký khám tại Khoa Khám bệnh để bác sĩ hướng dẫn. Nếu đau bụng dữ dội, nôn nhiều hoặc không đi tiêu được kèm bụng chướng, hãy đến Cấp cứu ngay.", ["tao bon", "kho di tieu"], "patient"),
    ("Đau lưng (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: đau lưng mới hoặc kéo dài bạn có thể đăng ký khám tại Khoa Khám bệnh. Nếu kèm tiểu không kiểm soát, yếu liệt tay chân, tê vùng bẹn hoặc đau sau chấn thương nặng, hãy đến Cấp cứu ngay.", ["dau lung", "dau cot song"], "patient"),
    ("Đau khớp, đau xương khớp (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: đau khớp kéo dài bạn có thể đăng ký khám tại Khoa Khám bệnh. Nếu khớp sưng nóng đỏ nhiều, biến dạng sau chấn thương hoặc sốt kèm đau khớp dữ dội, hãy đến Cấp cứu ngay.", ["dau khop", "dau xuong khop", "dau khớp"], "patient"),
    ("Đau răng — nên đến đâu (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: đau răng, sâu răng bạn có thể đăng ký khám tại Khoa Răng Hàm Mặt. Nếu sưng mặt lan nhanh, khó há miệng hoặc khó thở, hãy đến Cấp cứu ngay.", ["dau rang", "sau rang", "nha khoa", "rang ham mat"], "patient"),
    ("Đau mắt, đỏ mắt (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: đỏ mắt, đau mắt bạn có thể đăng ký khám tại Khoa Mắt để bác sĩ đánh giá. Nếu đau nhức nhiều, nhìn mờ đột ngột sau chấn thương hoặc mất thị lực, hãy đến Cấp cứu ngay.", ["dau mat", "do mat", "mo mat"], "patient"),
    ("Ù tai, đau tai (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: ù tai, đau tai bạn có thể đăng ký khám tại Khoa Tai Mũi Họng. Nếu chảy máu tai hoặc chảy mủ kèm sốt, hãy đến khám sớm.", ["u tai", "dau tai", "tai mui hong"], "patient"),
    ("Ngứa, dị ứng da (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: nổi mẩn, ngứa bạn có thể đăng ký khám tại Khoa Khám bệnh. Nếu nổi mề đay toàn thân kèm khó thở, sưng môi, sưng lưỡi hoặc chóng mặt, hãy đến Cấp cứu ngay.", ["ngua", "di ung", "noi man", "me day"], "patient"),
    ("Bỏng, trầy xước, vết thương (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: vết thương nhỏ bạn có thể đăng ký khám tại Khoa Khám bệnh để được xử lý. Nếu chảy máu nhiều không cầm, bỏng rộng, vết thương sâu hoặc chấn thương nặng, hãy đến Cấp cứu ngay.", ["bong", "tray xuoc", "vet thuong", "bi thuong"], "patient"),
    ("Trẻ em đau, sốt — nên đến đâu (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: trẻ sốt, ho, tiêu chảy bạn có thể đăng ký khám tại Khu Khám Nhi. Nếu trẻ co giật, khó thở, li bì khó đánh thức, nôn nhiều hoặc bỏ bú, hãy đến Cấp cứu ngay.", ["tre em", "tre nho", "kham nhi", "be sot", "tre bi benh"], "patient"),
    ("Phụ nữ mang thai (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: khám thai bạn có thể đăng ký tại Khoa Sản Phụ Khoa. Nếu ra huyết âm đạo, đau bụng dưới dữ dội, đau đầu nhiều, nhìn mờ hoặc thai động bất thường, hãy đến Cấp cứu ngay.", ["mang thai", "co thai", "bau", "kham thai", "san phu khoa"], "patient"),
    ("Tiểu buốt, tiểu nhiều (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: tiểu buốt, tiểu nhiều bạn có thể đăng ký khám tại Khoa Khám bệnh. Nếu tiểu ra máu nhiều, sốt cao kèm đau hông lưng hoặc không tiểu được, hãy đến Cấp cứu ngay.", ["tieu buot", "tieu nhieu", "tieu ra mau"], "patient"),
    ("Không ngủ được, căng thẳng kéo dài (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: mất ngủ, lo âu kéo dài bạn có thể đăng ký khám tại Khoa Khám bệnh để bác sĩ tư vấn. Nếu có ý nghĩ tự làm hại bản thân, hãy liên hệ người thân và đến Cấp cứu ngay.", ["mat ngu", "khong ngu duoc", "cang thang", "lo au"], "patient"),
    ("Tê tay, tê chân (dữ liệu mẫu)", "Trợ lý không chẩn đoán nguyên nhân. Hướng dẫn minh họa: tê tay chân kéo dài bạn có thể đăng ký khám tại Khoa Khám bệnh. Nếu tê kèm yếu liệt, nói khó hoặc méo miệng xuất hiện đột ngột, hãy đến Cấp cứu ngay.", ["te tay", "te chan", "te bi"], "patient"),
    ("Đi khám bệnh lần đầu cần làm gì (dữ liệu mẫu)", "Hướng dẫn minh họa: mang căn cước, thẻ BHYT nếu có; đến quầy tiếp nhận sảnh chính để đăng ký, nhận phiếu ghi khoa và phòng, theo dõi gọi lượt, thực hiện chỉ định (xét nghiệm, chẩn đoán hình ảnh) nếu bác sĩ yêu cầu, thanh toán và nhận thuốc nếu có. Hỏi bàn hướng dẫn nếu chưa rõ.", ["di kham benh", "muon di kham", "kham benh lan dau", "can lam gi", "di kham"], "patient"),
    ("Vị trí khoa sau khi đã khảo sát (dữ liệu mẫu)", "Sơ đồ minh họa: Cổng chính → Quầy tiếp nhận → Khoa Khám bệnh → Xét nghiệm hoặc Chẩn đoán hình ảnh; Nhà thuốc đối diện sảnh chính. Số phòng, tầng thực tế phải được bệnh viện xác nhận.", ["vi tri khoa", "o dau", "so do", "chi duong"], "both"),
]

EDGE_SEED = [
    ("cong-chinh", "quay-tiep-nhan", 60, True, "Từ cổng chính đi thẳng vào sảnh, quầy tiếp nhận ở bên phải."),
    ("quay-tiep-nhan", "khoa:general", 40, True, "Từ quầy tiếp nhận đi theo biển Khoa Khám bệnh."),
    ("khoa:general", "khoa:lab", 80, True, "Đi theo hành lang chính tới khu Xét nghiệm."),
    ("khoa:general", "khoa:lab", 50, False, "Đi cầu thang bộ xuống tầng trệt (không dùng xe lăn)."),
    ("khoa:general", "khoa:imaging", 90, True, "Đi theo biển Chẩn đoán hình ảnh."),
    ("quay-tiep-nhan", "khoa:pharmacy", 70, True, "Đi qua sảnh chính tới Nhà thuốc."),
    ("khoa:general", "khoa:pedi", 65, True, "Đi theo biển Khu Khám Nhi."),
    ("khoa:pharmacy", "cong-chinh", 75, True, "Từ Nhà thuốc đi thẳng ra cổng chính."),
]


def _stamp() -> str:
    return datetime.now(VN_TZ).isoformat(timespec="seconds")


def _port_open(host: str, port: int, timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (ConnectionRefusedError, TimeoutError):
        return False
    except OSError as exc:
        # Hết cổng tạm hay tài nguyên mạng không có nghĩa là mongod đã dừng.
        raise ConnectionError(f"Không kiểm tra được cổng MongoDB: {exc}") from exc


def _mongod_bin() -> Path | None:
    env = os.environ.get("BVBT_MONGOD_BIN")
    candidates = [Path(env)] if env else []
    candidates += [
        ROOT / "runtime" / "mongodb" / "bin" / "mongod.exe",
        ROOT / "runtime" / "mongodb" / "bin" / "mongod",
        ROOT.parent.parent / "work" / "mongo" / "mongodb-win32-x86_64-windows-7.0.14" / "bin" / "mongod.exe",
        Path("/opt/mongodb/bin/mongod"),
    ]
    sys_mongod = shutil.which("mongod")
    if sys_mongod:
        candidates.append(Path(sys_mongod))
    return next((p for p in candidates if p.exists()), None)


def ensure_local_server() -> str | None:
    """Khởi động mongod cục bộ nếu URL là localhost và cổng chưa mở. Trả về lỗi nếu không được."""
    global _server_proc, _last_start_attempt
    m = re.match(r"^mongodb://(?:[^@/]+@)?([^:/,]+)(?::(\d+))?", MONGO_URL)
    host = m.group(1) if m else ""
    port = int(m.group(2) or 27017) if m else 27017
    if host not in ("127.0.0.1", "localhost"):
        return None
    if _port_open(host, port):
        return None
    if _server_proc is not None and _server_proc.poll() is None:
        return "MongoDB đang chạy nhưng chưa sẵn sàng."
    if time.time() - _last_start_attempt < 8:
        return "MongoDB chưa sẵn sàng."
    _last_start_attempt = time.time()
    bin_path = _mongod_bin()
    if not bin_path:
        return "Không tìm thấy mongod.exe (đặt BVBT_MONGOD_BIN hoặc BVBT_MONGO_URL tới MongoDB Atlas)."
    db_path = DATA / "mongo-data"
    db_path.mkdir(parents=True, exist_ok=True)
    args = [
        str(bin_path), "--dbpath", str(db_path), "--bind_ip", "127.0.0.1", "--port", str(port),
        "--logpath", str(db_path / "mongod.log"), "--logappend",
    ]
    cache_gb = os.environ.get("BVBT_MONGO_CACHE_GB", "").strip()
    if cache_gb:
        args.extend(["--wiredTigerCacheSizeGB", cache_gb])
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        _server_proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    except OSError as exc:
        return f"Không khởi động được mongod: {exc}"
    for _ in range(40):
        if _port_open(host, port):
            return None
        time.sleep(0.5)
    return "mongod đã chạy nhưng chưa mở cổng sau 20 giây (xem mongo-data/mongod.log)."


def _require_server():
    err = ensure_local_server()
    if err:
        raise ConnectionError(err)


def client() -> MongoClient:
    global _client
    # MongoClient quản lý nhóm kết nối dùng chung cho các luồng. Chỉ dò cổng
    # khi khởi tạo, tránh tạo một kết nối TCP mới cho mỗi lần truy cập kho.
    if _client is None:
        with _client_lock:
            if _client is None:
                _require_server()
                _client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=4000, connectTimeoutMS=4000, tz_aware=True)
    return _client


_ping_guard = Lock()
_healthy = (None, 0.0)


def _check_pool(c):
    """Một luồng kiểm tra nhóm kết nối. PyMongo vẫn theo dõi kết nối của từng thao tác."""
    global _healthy
    if _healthy[0] is c and time.monotonic() < _healthy[1]:
        return
    with _ping_guard:
        if _healthy[0] is c and time.monotonic() < _healthy[1]:
            return
        try:
            c.admin.command("ping")
        except ConnectionFailure:
            with _client_lock:
                _require_server()
            c.admin.command("ping")
        _healthy = (c, time.monotonic() + 1)


def db():
    global _last_error
    try:
        c = client()
        _check_pool(c)
        _last_error = ""
        return c[DB_NAME]
    except (ConnectionFailure, PyMongoError, ConnectionError) as exc:
        _last_error = str(exc)[:240]
        raise ConnectionError(f"Không kết nối được MongoDB ({MONGO_URL}): {_last_error}")


def status() -> dict:
    try:
        d = db()
        counts = {name: d[name].count_documents({}) for name in SCHEMAS}
        return {"connected": True, "url": MONGO_URL, "database": DB_NAME, "counts": counts, "error": ""}
    except Exception as exc:
        return {"connected": False, "url": MONGO_URL, "database": DB_NAME, "counts": {}, "error": str(exc)[:240]}


def _ensure_collections(d):
    existing = set(d.list_collection_names())
    for name, schema in SCHEMAS.items():
        schema["properties"] = {"_id": {"bsonType": "objectId"}, **schema["properties"]}
        if name not in existing:
            try:
                d.create_collection(name, validator={"$jsonSchema": schema}, validationLevel="strict", validationAction="error")
            except CollectionInvalid:
                pass
            except PyMongoError as exc:
                # MongoDB không hỗ trợ transaction trên standalone; lỗi validation vẫn cần lộ ra.
                raise RuntimeError(f"Không tạo được collection {name}: {exc}") from exc
        else:
            try:
                d.command("collMod", name, validator={"$jsonSchema": schema}, validationLevel="strict", validationAction="error")
            except PyMongoError:
                pass
    d["kb"].create_index([("audience", ASCENDING), ("sample", ASCENDING)])
    d["procedures"].create_index([("id", ASCENDING)], unique=True)
    d["edges"].create_index([("id", ASCENDING)], unique=True)
    d["events"].create_index([("day", ASCENDING)])
    d["unanswered"].create_index([("day", DESCENDING), ("count", DESCENDING)])
    d["unanswered"].create_index([("questionHash", ASCENDING), ("day", ASCENDING), ("mode", ASCENDING)], unique=True)
    d["meta"].create_index([("name", ASCENDING)], unique=True)
    d["conditions"].create_index([("id", ASCENDING)], unique=True)
    d["conditions"].create_index([("dept", ASCENDING), ("triage", ASCENDING)])
    d["departments"].create_index([("id", ASCENDING)], unique=True)
    d["locations"].create_index([("id", ASCENDING)], unique=True)
    d["terms"].create_index("id", unique=True)
    d["terms"].create_index([("keys", ASCENDING), ("enabled", ASCENDING)])
    d["users"].create_index([("name", ASCENDING)], unique=True)
    d["memberships"].create_index([("name", ASCENDING)], unique=True)
    d["records"].create_index([("id", ASCENDING)], unique=True)
    d["records"].create_index([("state", ASCENDING), ("updated", DESCENDING)])
    d["history"].create_index([("rid", ASCENDING), ("version", DESCENDING)])
    d["codex_events"].create_index([("ts", ASCENDING)])
    d["codex_events"].create_index([("kind", ASCENDING)])
    d["audit"].create_index([("ts", DESCENDING)])
    d["preferences"].create_index([("name", ASCENDING)], unique=True)


def _import_old_sqlite(d) -> dict:
    """Nhập dữ liệu người dùng đã thêm trong bản SQLite cũ (nếu có)."""
    if not SQLITE_OLD.exists():
        return {"kb": 0, "edges": 0}
    import sqlite3

    counts = {"kb": 0, "edges": 0}
    try:
        old = sqlite3.connect(SQLITE_OLD)
        old.row_factory = sqlite3.Row
        for row in old.execute("select * from kb order by id"):
            r = dict(row)
            n = int(str(r["id"]).split("-")[-1]) if str(r["id"]).startswith("kb-") and str(r["id"]).split("-")[-1].isdigit() else 0
            doc = {
                "id": f"kb-{n}" if n else r["id"],
                "title": r["title"], "content": r["content"],
                "keywords": [w.strip() for w in (r["keywords"] or "").split(",") if w.strip()][:20],
                "audience": r["audience"] if r["audience"] in ("patient", "staff", "both") else "patient",
                "sourceLabel": r["source_label"] or "Kho tri thức nội bộ (bổ sung bởi quản trị viên)",
                "sourceHref": r["source_href"] or "/lien-he", "sample": bool(r["sample"]), "updated": r["updated"] or _stamp(),
            }
            if not d["kb"].find_one({"id": doc["id"]}):
                d["kb"].insert_one(doc)
                counts["kb"] += 1
        max_edge = 0
        for row in old.execute("select * from edges order by id"):
            r = dict(row)
            doc = {
                "id": int(r["id"]), "from": r["from_id"], "to": r["to_id"], "meters": int(r["meters"]),
                "wheelchair": bool(r["wheelchair"]), "instruction": r["instruction"],
                "verified": bool(r["verified"]), "sample": bool(r["sample"]), "updated": r["updated"] or _stamp(),
            }
            if not d["edges"].find_one({"id": doc["id"]}):
                d["edges"].insert_one(doc)
                counts["edges"] += 1
            max_edge = max(max_edge, doc["id"])
        old.close()
    except Exception:
        pass
    return counts


def _connect_demo_map(d):
    """Bù tuyến bị bỏ qua khi lớp 17 khoa được tạo trước EDGE_SEED."""
    if _meta(d, "demo-links-v1") == "1":
        return
    from catalog import DEPTS
    rows = list(d["edges"].find({}))
    # Chỉ sửa đúng mạng hình sao do bản cũ sinh tự động. Không phục hồi
    # cạnh đã xóa hoặc thêm tuyến mẫu vào bản đồ quản trị viên đã sửa.
    generated = (len(rows) == len(DEPTS)
                 and {e["to"] for e in rows} == {"khoa:" + key for key in DEPTS}
                 and all(e["from"] == "quay-tiep-nhan" and e["verified"] and e["sample"]
                         and e["meters"] == 55 + (e["id"] % 5) * 10
                         and e["instruction"].startswith("Từ quầy tiếp nhận đi theo biển chỉ dẫn tới ")
                         for e in rows))
    if generated:
        existing = {(e["from"], e["to"]) for e in rows}
        eid = max(e["id"] for e in rows)
        for a, b, meters, accessible, hint in EDGE_SEED:
            if (a, b) in existing:
                continue
            eid += 1
            d["edges"].insert_one({"id": eid, "from": a, "to": b, "meters": meters,
                                   "wheelchair": accessible, "instruction": hint, "verified": True,
                                   "sample": True, "updated": _stamp()})
    _set_meta(d, "demo-links-v1", "1")


def init() -> dict:
    """Tạo collection + lược đồ; nạp dữ liệu mẫu đủ dòng nếu DB rỗng. Trả về trạng thái."""
    d = db()
    _ensure_collections(d)
    imported = _import_old_sqlite(d)
    if _meta(d, "kb-seed-v3") != "1":
        # Bù các dòng mẫu còn thiếu (không ghi đè dòng admin đã thêm).
        existing_titles = {x["title"] for x in d["kb"].find({}, {"title": 1})}
        next_n = _next_kb_number(d)
        for title, content, kw, aud in KB_SEED:
            if title in existing_titles:
                continue
            d["kb"].insert_one({
                "id": f"kb-{next_n}", "title": title, "content": content, "keywords": kw, "audience": aud,
                "sourceLabel": SAMPLE_NOTE, "sourceHref": "/", "sample": True, "updated": _stamp(),
            })
            next_n += 1
        _set_meta(d, "kb-seed-v3", "1")
    if _meta(d, "layers-v1") != "1":
        import clinic_layers as cl
        for col, rows in (("departments", cl.DEPARTMENTS_SEED), ("locations", cl.LOCATIONS_SEED), ("conditions", cl.CONDITIONS_SEED)):
            existing = {x["id"] for x in d[col].find({}, {"id": 1})}
            for row in rows:
                if row["id"] not in existing:
                    d[col].insert_one(dict(row))
        # Mở rộng mạng tuyến đường: mỗi khoa có tuyến từ Quầy tiếp nhận (cùng tuyến mẫu).
        have = {(e["from"], e["to"]) for e in d["edges"].find({}, {"from": 1, "to": 1})}
        eid = max([int(e["id"]) for e in d["edges"].find({}, {"id": 1})] or [0]) + 1
        for dep in cl.DEPARTMENTS_SEED:
            target = "khoa:" + dep["id"]
            if ("quay-tiep-nhan", target) not in have:
                d["edges"].insert_one({"id": eid, "from": "quay-tiep-nhan", "to": target, "meters": 55 + (eid % 5) * 10, "wheelchair": True,
                    "instruction": f"Từ quầy tiếp nhận đi theo biển chỉ dẫn tới {dep['name']} (vị trí mẫu: {dep['where']}).", "verified": True, "sample": True, "updated": _stamp()})
                eid += 1
        _set_meta(d, "layers-v1", "1")
    if _meta(d, "layers-v2") != "1":
        import clinic_layers as cl
        for row in cl.CONDITIONS_SEED:
            d["conditions"].update_one({"id": row["id"]}, {"$set": {"aliases": row["aliases"]}})
        _set_meta(d, "layers-v2", "1")
    if _meta(d, "seeded_v2") != "1":
        from catalog import STEPS

        for pid, (title, steps) in STEPS.items():
            if not d["procedures"].find_one({"id": pid}):
                d["procedures"].insert_one({"id": pid, "title": title, "stepsTotal": len(steps), "approved": True, "updated": _stamp()})
        if d["edges"].count_documents({}) == 0:
            for i, (a, b, m, wc, ins) in enumerate(EDGE_SEED, start=1):
                d["edges"].insert_one({"id": i, "from": a, "to": b, "meters": m, "wheelchair": wc, "instruction": ins, "verified": True, "sample": True, "updated": _stamp()})
        _set_meta(d, "seeded_v2", "1")
        _set_meta(d, "source", "mongodb")
    _connect_demo_map(d)
    if _meta(d, "terms-v1") != "1":
        seed_terms(d)
        _set_meta(d, "terms-v1", "1")
    return {"imported": imported, **status()}


def seed_terms(d):
    """Có thể chạy lại sau khi bị ngắt mà vẫn giữ mọi chỉnh sửa tại chỗ."""
    from term_data import entries

    stamp = _stamp()
    ops = [UpdateOne({"id": row["id"]}, {"$setOnInsert": dict(row, updated=stamp)}, upsert=True)
           for row in entries()]
    return d["terms"].bulk_write(ops, ordered=False).upserted_count


def _term_queries(d, groups):
    lookup = {}
    for idx, keys in enumerate(groups):
        for word in keys:
            lookup.setdefault(word, set()).add(idx)
    result = [[] for _ in groups]
    if not lookup:
        return result
    for row in d["terms"].find({"keys": {"$in": sorted(lookup)}, "enabled": True}, {"_id": 0}):
        targets = set()
        for word in row["keys"]:
            targets.update(lookup.get(word, ()))
        for idx in targets:
            result[idx].append(row)
    return result


_terms_batch = Batch(_term_queries)


def find_terms(keys: set[str]) -> list[dict]:
    """Chỉ tra các cụm từ cần thiết, đọc lại cả cờ enabled ở mỗi lần tra."""
    if not keys:
        return []
    d = db()
    if public_chat() and len(keys) <= 240:
        return _terms_batch.submit(d, keys)
    return _term_queries(d, [keys])[0]


def _meta(d, name: str, default: str = "") -> str:
    row = d["meta"].find_one({"name": name})
    return row["value"] if row else default


def _set_meta(d, name: str, value: str):
    d["meta"].update_one({"name": name}, {"$set": {"value": str(value)}}, upsert=True)


def _next_kb_number(d) -> int:
    nums = []
    for x in d["kb"].find({}, {"id": 1}):
        sid = str(x.get("id", ""))
        if sid.startswith("kb-") and sid[3:].isdigit():
            nums.append(int(sid[3:]))
    return max(nums or [0]) + 1


# ---- KB ---------------------------------------------------------------------------
def list_kb() -> list[dict]:
    d = db()
    # Chỉ các yêu cầu chat khách mới bật public_reads.
    return reference(d, "kb", lambda: _read_kb(d, True)) if public_chat() else _read_kb(d, False)


def _read_kb(d, public):
    out = []
    criteria = {"audience": {"$in": ["patient", "both"]}} if public else {}
    for r in d["kb"].find(criteria, {"_id": 0}).sort("id", ASCENDING):
        r["sample"] = bool(r.get("sample"))
        r["keywords"] = list(r.get("keywords") or [])
        out.append(r)
    return out


def add_kb(payload: dict) -> dict:
    d = db()
    title = str(payload.get("title", "")).strip()[:160]
    content = str(payload.get("content", "")).strip()[:2000]
    if not title or not content:
        raise ValueError("Cần nhập tiêu đề và nội dung.")
    keywords = [w.strip() for w in re.split(r"[,\n]", str(payload.get("keywords", ""))) if w.strip()][:20]
    audience = payload.get("audience") if payload.get("audience") in ("patient", "staff", "both") else "patient"
    source_label = str(payload.get("sourceLabel", "")).strip()[:160] or "Kho tri thức nội bộ (bổ sung bởi quản trị viên)"
    href = str(payload.get("sourceHref", "")).strip()
    if not (href.startswith("/") or href.startswith("https://")):
        href = "/lien-he"
    doc = {
        "id": f"kb-{_next_kb_number(d)}", "title": title, "content": content, "keywords": keywords,
        "audience": audience, "sourceLabel": source_label, "sourceHref": href[:240], "sample": False, "updated": _stamp(),
    }
    d["kb"].insert_one(doc)
    invalidate("kb")
    doc.pop("_id", None)
    return doc


def delete_kb(kb_id: str) -> bool:
    removed = db()["kb"].delete_one({"id": kb_id}).deleted_count > 0
    invalidate("kb")
    return removed


# ---- procedures -------------------------------------------------------------------
def procedures() -> list[dict]:
    d = db()
    return [
        {"id": r["id"], "title": r["title"], "steps": int(r["stepsTotal"]), "approved": bool(r["approved"])}
        for r in d["procedures"].find({}, {"_id": 0}).sort("id", ASCENDING)
    ]


def set_procedure(pid: str, approved: bool) -> bool:
    res = db()["procedures"].update_one({"id": pid}, {"$set": {"approved": bool(approved), "updated": _stamp()}})
    return res.matched_count > 0


# ---- edges ------------------------------------------------------------------------
def _reference_rows(name):
    d = db()
    return reference(d, name, lambda: list(d[name].find({}, {"_id": 0}).sort("id", ASCENDING)))


def list_conditions() -> list[dict]:
    return _reference_rows("conditions")


def list_departments() -> list[dict]:
    return _reference_rows("departments")


def list_locations() -> list[dict]:
    return _reference_rows("locations")


def list_edges() -> list[dict]:
    d = db()
    return reference(d, "edges", lambda: [
        {"id": int(r["id"]), "from": r["from"], "to": r["to"], "meters": int(r["meters"]), "wheelchair": bool(r["wheelchair"]),
         "instruction": r["instruction"], "verified": bool(r["verified"]), "sample": bool(r["sample"])}
        for r in d["edges"].find({}, {"_id": 0}).sort("id", ASCENDING)
    ])


def add_edge(payload: dict, sample: bool = False) -> dict | None:
    from claude_ai import NODE_LABELS

    a, b = str(payload.get("from", "")), str(payload.get("to", ""))
    if a not in NODE_LABELS or b not in NODE_LABELS or a == b:
        return None
    try:
        meters = int(payload.get("meters"))
    except (TypeError, ValueError):
        return None
    if not 1 <= meters <= 2000:
        return None
    instruction = str(payload.get("instruction", "")).strip()[:300]
    if not instruction:
        return None
    d = db()
    last = d["edges"].find_one({}, {"id": 1}, sort=[("id", DESCENDING)])
    new_id = int(last["id"]) + 1 if last else 1
    doc = {"id": new_id, "from": a, "to": b, "meters": meters, "wheelchair": bool(payload.get("wheelchair")),
           "instruction": instruction, "verified": True, "sample": bool(sample), "updated": _stamp()}
    d["edges"].insert_one(doc)
    invalidate("edges")
    doc.pop("_id", None)
    return doc


def delete_edge(edge_id: int) -> bool:
    removed = db()["edges"].delete_one({"id": int(edge_id)}).deleted_count > 0
    invalidate("edges")
    return removed


# ---- analytics --------------------------------------------------------------------
def question_hash(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()[:24]


def _write_chat_events(d, rows):
    # Chỉ mang thông tin thống kê qua hàng đợi này. Không có câu hỏi hay câu trả lời.
    events, counters, missing = zip(*rows)
    d["events"].insert_many(list(events), ordered=False)
    d["codex_events"].insert_many(list(counters), ordered=False)
    updates = [job for job in missing if job is not None]
    if updates:
        d["unanswered"].bulk_write(updates, ordered=False)


_event_batch = Batch(_write_chat_events)


def record_event(mode: str, intent: str, resolved: bool, question: str, latency_ms: int, now: float | None = None, *, dept=None):
    now = now or time.time()
    dt = datetime.fromtimestamp(now, tz=VN_TZ)
    day = dt.strftime("%Y-%m-%d")
    d = db()
    event = {
        "occurredAt": dt.isoformat(timespec="seconds"), "day": day, "mode": mode, "intent": intent,
        "resolved": bool(resolved), "latencyMs": int(latency_ms),
    }
    update = None
    if not resolved:
        update = UpdateOne(
            {"questionHash": question_hash(question), "day": day, "mode": mode},
            {"$inc": {"count": 1}, "$set": {"lastAt": dt.isoformat(timespec="seconds"), "intent": intent}},
            upsert=True,
        )
    if dept is None:
        d["events"].insert_one(event)
        if update is not None:
            d["unanswered"].bulk_write([update])
        return
    stat = dict(ts=datetime.fromtimestamp(now).isoformat(timespec="seconds"), kind=intent, dept=dept, score=None)
    _event_batch.submit(d, (event, stat, update))


def analytics(days: int = 30) -> dict:
    days = max(1, min(365, days))
    since = (datetime.now(VN_TZ) - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    d = db()
    events = list(d["events"].find({"day": {"$gte": since}}, {"_id": 0}))
    total = len(events)
    resolved = sum(1 for e in events if e.get("resolved"))
    by_mode: dict[str, int] = {}
    by_intent: dict[str, dict] = {}
    by_day: dict[str, int] = {}
    for e in events:
        by_mode[e["mode"]] = by_mode.get(e["mode"], 0) + 1
        it = by_intent.setdefault(e["intent"], {"intent": e["intent"], "count": 0, "resolved": 0})
        it["count"] += 1
        it["resolved"] += 1 if e.get("resolved") else 0
        by_day[e["day"]] = by_day.get(e["day"], 0) + 1
    unanswered = []
    for u in d["unanswered"].find({"day": {"$gte": since}}, {"_id": 0}).sort([("count", DESCENDING), ("lastAt", DESCENDING)]).limit(50):
        unanswered.append({"questionHash": u["questionHash"], "day": u["day"], "mode": u["mode"], "intent": u["intent"], "count": int(u["count"]), "lastAt": u["lastAt"]})
    return {
        "generatedAt": _stamp(), "days": days, "total": total, "resolved": resolved,
        "resolvedRate": round(resolved / total, 3) if total else 0,
        "avgLatencyMs": round(sum(int(e.get("latencyMs", 0)) for e in events) / total) if total else 0,
        "byMode": by_mode, "byIntent": sorted(by_intent.values(), key=lambda x: -x["count"]),
        "byDay": sorted(({"day": k2, "count": v} for k2, v in by_day.items()), key=lambda x: x["day"]),
        "unanswered": unanswered,
        "storage": "mongodb",
    }
