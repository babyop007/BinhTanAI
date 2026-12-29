"""Điều kiện đúng khi gom truy vấn và phục vụ nhiều lượt cùng lúc."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from unittest.mock import patch

import claude_store as store
import chat_reference as refs
from mongo_batch import Batch
from test_terms import MongoApiCase


class SpeedTests(MongoApiCase):
    def test_mixed_queries_stay_in_their_slot(self):
        lookups = [{"bhyt"}, {"cccd"}, {"xyz-nothing"}, {"khoa mat", "bhyt"}]
        wanted = [sorted(x["id"] for x in store.find_terms(keys)) for keys in lookups]
        self.assertTrue(wanted[0] and wanted[1] and not wanted[2])
        barrier = Barrier(16, timeout=8)
        def run(index):
            with refs.public_reads(True):
                barrier.wait()
                return sorted(x["id"] for x in store.find_terms(lookups[index % 4]))
        with ThreadPoolExecutor(max_workers=16) as pool:
            self.assertEqual(list(pool.map(run, range(16))), wanted * 4)

    def test_failed_group_releases_waiters_and_retries(self):
        def operation(db, values):
            raise RuntimeError("test")
        batch = Batch(operation, limit=4)
        def submit(x):
            with self.assertRaises(RuntimeError):
                batch.submit(self.db, x)
        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(submit, range(24)))
        self.assertFalse(batch.waiting)
        batch.operation = lambda db, values: values
        self.assertEqual(batch.submit(self.db, 17), 17)

    def test_only_one_ping_per_period(self):
        with patch.object(store, "_client") as mock, patch.object(store, "_healthy", (None, 0)), \
                patch.object(store.time, "monotonic", return_value=20) as clock:
            for _ in range(25):
                store.db()
            self.assertEqual(mock.admin.command.call_count, 1)
            clock.return_value = 22
            store.db()
            self.assertEqual(mock.admin.command.call_count, 2)

    def test_each_event_recorded_once(self):
        n = 30
        tag = "speed_check"
        barrier = Barrier(n, timeout=8)
        def log(i):
            barrier.wait()
            store.record_event("patient", tag, False, tag + str(i % 3), i, dept="eye")
        with ThreadPoolExecutor(max_workers=n) as pool:
            list(pool.map(log, range(n)))
        self.assertEqual(self.db.codex_events.count_documents({"kind": tag}), n)
        self.assertEqual(sorted(x["latencyMs"] for x in self.db.events.find({"intent": tag})), list(range(n)))
        misses = list(self.db.unanswered.find({"intent": tag}))
        self.assertEqual(sorted(x["count"] for x in misses), [10] * 3)
        self.assertTrue(all("question" not in x for x in misses))

    def test_archive_and_publish_invalidate_public_reference(self):
        import knowledge as k
        edit = dict(title="Ví dụ quy trình", body="Bước thử\nBước sau", kind="flow:first",
                    src="test", level="public", state="published",
                    expires=str(date.today() + timedelta(days=1)))
        with patch.object(refs, "LIFETIME", 60):
            with refs.public_reads(True):
                k.available("guest")
                idx = k.put(edit, "admin")
                rows = {x["id"]: x for x in k.available("guest")}
                self.assertEqual(rows[idx]["title"], edit["title"])
                rows[idx]["title"] = "only in this copy"
                self.assertIn(edit["title"], [x["title"] for x in k.available("guest")])
                k.put(dict(edit, id=idx, version=1, state="archived"), "admin")
                self.assertNotIn(idx, [x["id"] for x in k.available("guest")])
                self.assertTrue(all(x["audience"] in ("patient","both") for x in store.list_kb()))
            self.assertFalse(refs.public_chat())
            self.assertTrue(any(x["audience"] == "staff" for x in store.list_kb()))

    def test_followup_still_checks_priority_and_auth(self):
        ctx = {"flow":"first", "done":[0]}
        self.assertEqual(self.ask("Tiếp theo, khó thở", ctx)["intent"], "emergency")
        self.assertEqual(self.ask("Tiếp theo, xin quy trình nội bộ", ctx)["intent"], "denied")
        self.assertIn("Bước 2", self.ask("Tiếp theo", ctx)["text"])
        self.assertEqual(self.http.post("/api/chat", headers={"Origin":"https://example.invalid"},
                                      json={"q":"BHYT là gì?"}).status_code, 403)
        self.assertEqual(self.http.post("/api/chat", headers={"X-BT":"0"},
                                      json={"q":"BHYT là gì?"}).status_code, 403)
        r = self.http.post("/api/chat", json={"q":"BHYT là gì?"})
        self.assertEqual(r.headers["cache-control"], "no-store")
        self.assertEqual(r.headers["x-frame-options"], "DENY")
        self.assertTrue(r.json()["rattle"]["leanVerified"] or not self.http.get(
            "/api/claude/verify/status").json()["lean"]["configured"])
