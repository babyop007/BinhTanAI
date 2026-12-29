"""Gộp các thao tác MongoDB đang chờ, không lưu kết quả giữa hai đợt."""
from threading import Event, Lock
from time import sleep


class _Group:
    def __init__(self):
        self.inputs = []
        self.ready = Event()
        self.result = None
        self.error = None


class Batch:
    """Một nhóm chỉ gồm yêu cầu đến trước lúc bắt đầu truy vấn, trên cùng một DB."""
    def __init__(self, operation, delay=0.0015, limit=40):
        self.operation, self.delay, self.limit = operation, delay, limit
        self.waiting = {}
        self.lock = Lock()

    def submit(self, db, value):
        key = (id(db.client), db.name)
        with self.lock:
            group = self.waiting.get(key)
            leader = group is None
            if leader:
                group = self.waiting[key] = _Group()
            index = len(group.inputs)
            group.inputs.append(value)
            if len(group.inputs) >= self.limit:
                del self.waiting[key]
        if leader:
            try:
                sleep(self.delay)
                with self.lock:
                    if self.waiting.get(key) is group:
                        del self.waiting[key]
                group.result = self.operation(db, group.inputs)
            except Exception as exc:
                group.error = exc
            finally:
                group.ready.set()
        else:
            group.ready.wait()
        if group.error:
            raise group.error
        return group.result[index] if group.result is not None else None
