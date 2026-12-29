"""Dùng chung dữ liệu tham khảo công khai trong các đợt hỏi đồng thời."""
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from time import monotonic

# Không lưu câu hỏi, câu trả lời, các từ đang tra hay ngữ cảnh người dùng.
_active = ContextVar("guest_reference", default=False)
_names = ("public", "bulletin", "conditions", "departments", "locations", "edges", "kb")
_locks = {name: Lock() for name in _names}
_rows = {}
LIFETIME = 0.5


@contextmanager
def public_reads(enabled):
    token = _active.set(enabled)
    try:
        yield
    finally:
        _active.reset(token)


def public_chat():
    return _active.get()


def reference(db, name, read, day=None):
    """Các bản ghi được dùng nội bộ ở chế độ chỉ đọc. Không đưa tài liệu nhân viên vào đây."""
    if not _active.get():
        return read()
    with _locks[name]:
        entry = _rows.get(name)
        if (entry and entry[0] is db.client and entry[1] == db.name
                and entry[2] == day and entry[3] > monotonic()):
            return entry[4]
        result = read()
        _rows[name] = db.client, db.name, day, monotonic() + LIFETIME, result
        return result


def invalidate(name):
    with _locks[name]:
        _rows.pop(name, None)
