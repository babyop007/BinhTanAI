"""Kiểm thử từ điển qua MongoDB tạm và hai API đang dùng chung bộ hội thoại."""
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pymongo.errors import WriteError

import claude_store as store
from term_data import entries, index_keys
from term_lookup import Lookup


class MongoClientTests(unittest.TestCase):
    def test_single_client_for_concurrent_queries(self):
        from concurrent.futures import ThreadPoolExecutor
        from time import sleep
        from unittest.mock import MagicMock
        shared = MagicMock()

        def connect(*args, **kwargs):
            sleep(0.01)  # Các luồng khác cùng gọi trong khi client đầu đang khởi tạo.
            return shared

        with patch.object(store, "_client", None), \
                patch.object(store, "ensure_local_server", return_value=None) as check, \
                patch.object(store, "MongoClient", side_effect=connect) as create:
            with ThreadPoolExecutor(max_workers=20) as workers:
                clients = list(workers.map(lambda _: store.client(), range(100)))
            self.assertTrue(all(c is shared for c in clients))
            for _ in range(10):
                store.db()
            create.assert_called_once()
            check.assert_called_once()

    def test_recover_after_disconnect(self):
        with patch.object(store, "_client") as client, \
                patch.object(store, "ensure_local_server", return_value=None) as check:
            client.admin.command.side_effect = [store.ConnectionFailure("offline"), {"ok": 1}]
            self.assertIs(store.db(), client[store.DB_NAME])
            check.assert_called_once()
            self.assertEqual(client.admin.command.call_count, 2)

    def test_socket_resource_error_does_not_launch_another_server(self):
        with patch.object(store, "MONGO_URL", "mongodb://127.0.0.1:27017"), \
                patch.object(store.socket, "create_connection", side_effect=OSError("socket unavailable")), \
                patch.object(store.subprocess, "Popen") as launch:
            with self.assertRaises(ConnectionError):
                store.ensure_local_server()
            launch.assert_not_called()


class MongoApiCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from contextlib import ExitStack
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        temp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        database = "bt_terms_test_" + uuid.uuid4().hex
        stack.enter_context(patch.dict(os.environ, {"BINHTAN_DATA": str(temp), "GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""}))
        stack.enter_context(patch.object(store, "DB_NAME", database))
        stack.enter_context(patch.object(store, "SQLITE_OLD", temp / "claude_ai.sqlite3"))
        import knowledge as k
        stack.enter_context(patch.object(k, "DATA", temp))
        stack.enter_context(patch.object(k, "SQLITE_LEGACY", temp / "local.sqlite3"))
        owned_client = store._client is None
        cls.db = store.db()
        if owned_client:
            stack.callback(setattr, store, "_client", None)
            stack.callback(cls.db.client.close)
        stack.callback(cls.db.client.drop_database, database)
        from app import app
        k.init()
        cls.http = stack.enter_context(TestClient(app, headers={"X-BT": "1"}))

    def ask(self, q, ctx=None, path="/api/chat"):
        resp = self.http.post(path, json={"q": q, "ctx": ctx or {}})
        self.assertEqual(resp.status_code, 200, q)
        r = resp.json()
        if r["intent"] != "private":
            self.assertEqual(r["rattle"]["verdict"], "pass", (q, r.get("title")))
        return r


class DictionaryTests(MongoApiCase):
    def test_seed_and_index(self):
        rows = entries()
        self.assertEqual(len(rows), self.db.terms.count_documents({}))
        self.assertEqual(len(rows), len({r["id"] for r in rows}))
        self.assertEqual({r["dept"] for r in rows} - {""}, set(self.db.departments.distinct("id")))
        self.assertEqual({r["flow"] for r in rows} - {""}, set(self.db.procedures.distinct("id")))
        self.assertTrue({r["condition"] for r in rows} - {""} <= set(self.db.conditions.distinct("id")))
        self.assertTrue(self.db.terms.index_information()["id_1"]["unique"])
        self.assertIn("keys_1_enabled_1", self.db.terms.index_information())
        with self.assertRaises(WriteError):
            self.db.terms.insert_one({"id": "invalid"})
        self.assertEqual(store.seed_terms(self.db), 0)

    def test_startup_port(self):
        import run
        for status, expected in [
                (["free"], (8765, "free")), (["current"], (8765, "current")),
                (["busy"], (8765, "busy")), (["legacy", "free"], (8766, "free")),
                (["legacy", "current"], (8766, "current")), (["legacy", "busy"], (8766, "busy")),
                (["legacy", "legacy", "free"], (8767, "free")),
                (["legacy", "legacy", "current"], (8767, "current")),
                (["legacy", "legacy", "legacy", "free"], (8768, "free")),
                (["legacy", "legacy", "legacy", "current"], (8768, "current"))]:
            with patch.object(run, "instance", side_effect=status):
                self.assertEqual(run.select_instance(), expected)

    def test_each_form(self):
        # Dùng dữ liệu đã nạp thật, tránh lặp hàng trăm truy vấn HTTP khi thử từng cách viết.
        docs = list(self.db.terms.find({"enabled": True}, {"_id": 0}))
        by_id = {d["id"]: d for d in docs}
        def find(keys):
            return [d for d in docs if keys.intersection(d["keys"])]
        with patch.object(store, "find_terms", find):
            for d in entries():
                self.assertEqual(by_id[d["id"]]["keys"], index_keys(d))
                for word in [d["term"], *d["abbreviations"], *d["aliases"]]:
                    with self.subTest(term=word):
                        r = Lookup(word + " là gì?").glossary({"dept": "", "insured": False})
                        self.assertIsNotNone(r)
                        if r["intent"] == "clarify":
                            self.assertIn(d["term"] + " là gì?", r["chips"])
                        else:
                            self.assertIn(d["id"], {t["id"] for t in r["terms"]})

    def test_live_changes_and_no_overwrite(self):
        item = self.db.terms.find_one({"id": "bhyt"}, {"_id": 0})
        item.update(id="temporary", term="Đơn vị minh họa", abbreviations=["QAXYZ"], aliases=[])
        item["keys"] = index_keys(item)
        self.db.terms.insert_one(item)
        try:
            self.db.terms.update_one({"id": "temporary"}, {"$set": {"definition": "Nội dung thay đổi trực tiếp."}})
            self.assertIn("thay đổi trực tiếp", self.ask("QAXYZ là gì?")["text"])
            self.db.terms.update_one({"id": "temporary"}, {"$set": {"enabled": False}})
            self.assertFalse(self.ask("QAXYZ là gì?")["resolved"])
        finally:
            self.db.terms.delete_one({"id": "temporary"})
        self.db.terms.update_one({"id": "bhyt"}, {"$set": {"enabled": False}})
        try:
            self.assertEqual(store.seed_terms(self.db), 0)
            self.assertFalse(self.db.terms.find_one({"id": "bhyt"})["enabled"])
        finally:
            self.db.terms.update_one({"id": "bhyt"}, {"$set": {"enabled": True}})

    def test_definitions(self):
        for q, expected in [
            ("B.H.Y.T là viết tắt của từ gì?", ["bhyt"]), ("xn nghia la gi", ["xn"]),
            ("CĐHA là gì?", ["cdha"]), ("CTM là gì?", ["cbc"]), ("Huyết áp là gì?", ["huyet-ap"]),
            ("Giải thích từng từ trong nội trú", ["noi", "tru"]),
            ("Giải thích từng từ trong bảo hiểm y tế", ["bao-hiem", "y-te"]),
            ("Giải thích từng từ trong huyết áp", ["mau", "ap"]),
            ("Tôi muốn biết BHYT là gì vậy?", ["bhyt"]),
            ("ĐTĐ trong tim mạch là gì?", ["ecg"]),
            ("ĐTĐ trong xét nghiệm đường huyết nghĩa là gì?", ["diabetes"]),
            ("Đái tháo đường là bệnh gì?", ["diabetes"]),
            ("Giải nghĩa từng từ trong tai mũi họng", ["tai", "mui", "hong"]),
            ("Phân biệt nội trú và ngoại trú", ["noi-tru", "ngoai-tru"]),
            ("Sự khác nhau giữa CT và MRI là gì?", ["ct", "mri"]),
            ("mã BHYT là gì?", ["ma-bhyt"]), ("hồ sơ bệnh án là gì?", ["benh-an"]),
            ("lấy mẫu là gì?", ["lay-mau"]), ("lấy máu là gì?", ["rut-mau"]),
            ("đơn thuốc là gì?", ["don-thuoc"]), ("đái tháo đường là gì?", ["diabetes"]),
        ]:
            with self.subTest(q=q):
                r = self.ask(q)
                self.assertEqual(r["intent"], "definition")
                self.assertEqual([t["id"] for t in r["terms"]], expected)
                self.assertTrue(r["source"] and r["sample"])
                self.assertNotIn("gemini", r)
        r = self.ask("BHYT là gì?", path="/api/claude/chat")
        self.assertEqual(r["intent"], "definition")
        self.assertEqual(self.ask("Còn CCCD thì sao?", r["ctx"])["terms"][0]["id"], "cccd")
        self.assertEqual(self.ask("BHYT cần mang giấy tờ gì?")["flow"], "insurance")
        self.assertEqual(self.ask("Ở đâu?", self.ask("CĐHA là gì?")["ctx"])["ctx"]["dept"], "imaging")

    def test_procedure_meaning_or_instructions(self):
        for term, key in [("Thủ tục", "thu-tuc"), ("Quy trình", "quy-trinh")]:
            for q in (f"Cho mình hỏi {term} là gì ạ?", f"Tôi muốn biết {term} có nghĩa là gì?",
                      f"Thế nào là {term}?", f"{term} là gì?"):
                with self.subTest(q=q):
                    r = self.ask(q)
                    self.assertEqual(r["intent"], "definition")
                    self.assertEqual([t["id"] for t in r["terms"]], [key])
                    self.assertIn(self.db.terms.find_one({"id": key})["definition"], r["text"])
        for q, flow in [("Cho mình hỏi thủ tục xuất viện là gì ạ?", "discharge"),
                        ("Quy trình nhận thuốc là gì?", "med"),
                        ("Xin hỏi thủ tục khám lần đầu?", "first")]:
            with self.subTest(q=q):
                self.assertEqual(self.ask(q).get("flow"), flow)

    def test_location_followups(self):
        from catalog import DEPTS, place
        for dept, title in DEPTS.items():
            for q in ("Khoa đó ở đâu?", "Ở lầu mấy?", "Khoa đó ở đâu vậy?", "Phòng đó ở tầng mấy?",
                      "Phong nay nam o lau may a?"):
                with self.subTest(dept=dept, q=q):
                    r = self.ask(q, {"dept": dept})
                    self.assertEqual(r["ctx"]["dept"], dept)
                    self.assertEqual(r["intent"], "place")
                    self.assertEqual(r["title"], title)
                    self.assertEqual(r["where"], place(dept)["where"])

    def test_location_context_scope(self):
        old = self.ask("CĐHA là gì?")["ctx"]
        new = self.ask("Phòng xét nghiệm ở đâu?", old)["ctx"]
        self.assertEqual(new["dept"], "lab")
        self.assertEqual(self.ask("Ở lầu mấy?", new)["ctx"]["dept"], "lab")
        self.assertEqual(self.ask("Ở lầu mấy?", old)["ctx"]["dept"], "imaging")
        for q, ctx in [("Khoa đó ở đâu?", {}), ("Ở lầu mấy?", {"dept": "zzz"}),
                       ("Khoa ABC ở đâu?", old), ("Phòng 302 ở tầng mấy?", old),
                       ("Phòng XYZ ở đâu?", old), ("Bãi xe ở đâu?", old)]:
            with self.subTest(q=q):
                r = self.ask(q, ctx)
                self.assertFalse(r.get("where"))
                self.assertFalse(r["ctx"].get("dept"))

    def test_disambiguation(self):
        for q in ["mat la gi", "ĐTĐ là gì?", "đơn là gì", "mũi là gì", "đường là gì", "lay mau o dau"]:
            with self.subTest(q=q):
                r = self.ask(q)
                self.assertEqual(r["intent"], "clarify")
                self.assertFalse(r["resolved"])
                for chip in r["chips"]:
                    self.assertEqual(self.ask(chip)["intent"], "definition", chip)
        for q in ["xét nghiệm ABCXYZ là gì?", "XYZ123 là gì?", "khoa abcxyz là gì"]:
            self.assertFalse(self.ask(q)["resolved"], q)
        for q in ["bạn ơi", "oi bs oi", "hồ sơ bệnh án", "ho so", "hỏi hộ người bệnh",
                  "xin hỏi hộ người nhà", "mất thẻ BHYT", "không đau răng", "tôi không ho"]:
            r = self.ask(q)
            self.assertNotIn(r["handledBy"], ("condition", "rag", "department"), q)
            self.assertNotEqual(r.get("ctx", {}).get("dept"), "eye", q)

    def test_navigation(self):
        for q, expected in [("CĐHA ở đâu?", "imaging"), ("Chụp cộng hưởng từ ở đâu?", "imaging"),
                            ("đái tháo đường khám khoa nào", "internal"), ("Đau bao tử khám ở đâu?", "internal"),
                            ("Phòng XN ở đâu", "lab"), ("Nhức răng khám khoa nào?", "dental"),
                            ("Không đau răng, tôi chỉ ho", "general"), ("Tôi bị mất ngủ khám khoa nào?", "internal")]:
            self.assertEqual(self.ask(q)["ctx"]["dept"], expected, q)
        for q, expected in [("Thủ tục thăm nuôi", "visit"), ("lấy kết quả XN", "results"),
                            ("Xin bản sao bệnh án", "copy"), ("thủ tục khám lại", "follow")]:
            self.assertEqual(self.ask(q).get("flow"), expected, q)

    def test_priority(self):
        for q, intent in [("Khó thở, BHYT là gì?", "emergency"), ("đau ngực 0987654321", "emergency"),
                          ("BHYT là gì 0987654321", "private"), ("Xin quy trình nội bộ, XN là gì", "denied"),
                          ("Đau đầu uống thuốc gì?", "clinical"), ("HbA1c của tôi 8% nghĩa là gì?", "clinical"),
                          ("Tôi bị nhức răng là bệnh gì?", "clinical"), ("Giải thích kết quả xét nghiệm của tôi", "clinical")]:
            r = self.ask(q)
            self.assertEqual(r["intent"], intent, q)
            self.assertNotIn("terms", r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
