"""Kiểm thử offline, dùng MongoDB thử riêng. Không cần tài khoản Google."""
import json
import os
from pathlib import Path
import subprocess
from unittest.mock import patch

import claude_ai as engine
import claude_verify as verify
import gemini_decision as gem
import lean_runtime as lean
from test_terms import MongoApiCase


class VerificationTests(MongoApiCase):
    def setUp(self):
        # Không đọc khóa Claude Desk, dù máy đang bật cấu hình thật.
        self.assertFalse((gem.settings_dir() / "gemini-claude-desk.enabled").exists())
        self.assertFalse(gem.gemini_status()["configured"])
        gem._CACHE.clear()
        self.addCleanup(gem._CACHE.clear)

    def test_lean_policy(self):
        if not lean.lean_status()["configured"]:
            self.skipTest("Cần Lean 4")
        self.assertTrue(lean.lean_check()["ok"])
        self.assertEqual([lean.release_action(i, j) for i in [False, True] for j in [False, True]],
                         [(s, True) for s in ["block", "repair", "pass", "pass"]])

    def test_invalid_policy_no_repair(self):
        with patch.object(lean, "_STATE", {}), patch.object(lean, "_executable", return_value=str(Path(__file__))), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "BTAI_REPLY pass pass pass pass", "")):
            self.assertFalse(lean.lean_check()["ok"])
            self.assertEqual(lean.release_action(False, True), ("block", False))

    def test_recompute_corrupt_route_or_definition(self):
        if not lean.lean_status()["verified"]:
            self.skipTest("Cần Lean 4 đã kiểm chứng")
        original = engine._draft
        def broken(q, u, mode, ctx, *, local_only):
            r = original(q, u, mode, ctx, local_only=local_only)
            if not local_only:
                if "route" in r:
                    r["route"]["distance"] += 1
                else:
                    r.pop("source")
                r["chips"] = ["INVALID_SENTINEL"]
            return r
        with patch.object(engine, "_draft", side_effect=broken) as build:
            for q, path in [("t đang đứng ở cổng chính muốn tới khoa mắt", "/api/chat"),
                            ("BHYT là gì?", "/api/claude/chat")]:
                r = self.ask(q, path=path)
                self.assertEqual(r["rattle"]["action"], "repair")
                self.assertTrue(r["rattle"]["rechecked"])
                self.assertNotIn("INVALID_SENTINEL", json.dumps(r))
                self.assertTrue(r["source"])
                if "route" in r:
                    self.assertEqual(r["route"]["distance"], 60)
            self.assertEqual(build.call_count, 4)

    def test_no_leak_if_rebuild_also_bad(self):
        r = self.ask("Giờ làm việc")
        r["text"] = "028 3754 2955, 0912345678"
        r["related"] = [{"title": "INVALID_SENTINEL", "text": "INVALID_SENTINEL"}]
        r["ctx"] = {"dept": "INVALID_SENTINEL"}
        with patch.object(engine, "_draft", return_value=r) as build:
            resp = self.http.post("/api/claude/verify/rattle", json={"q": "Giờ làm việc"})
            self.assertEqual(build.call_count, 2)
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("INVALID_SENTINEL", resp.text)
        self.assertNotIn("0912345678", resp.text)
        data = resp.json()
        self.assertEqual(data["rattle"]["verdict"], "blocked")
        self.assertFalse(data["answer"]["resolved"])
        self.assertFalse(data["answer"]["ctx"])

    def test_malformed_and_nested(self):
        base = self.ask("Thủ tục khám lần đầu")
        for fields in ({"text": None}, {"actions": [["Gọi", "tel:999"]]},
                       {"related": [{"text": "Đã xác nhận lịch"}]}, {"title": "Liều dùng"},
                       {"route": {"steps": [None]}}):
            r = verify.enforce("demo", {**base, **fields}, "patient", lambda: None)
            self.assertEqual(r["rattle"]["action"], "block")
            self.assertEqual(r["intent"], "unverified")
        with patch.object(engine, "_draft", return_value=None):
            self.assertEqual(self.http.post("/api/chat", json={"q": "demo"}).json()["rattle"]["action"], "block")

    def test_private_emergency_and_dictionary_do_not_call_google(self):
        with patch.object(gem, "_post") as request, patch.dict(os.environ, GEMINI_API_KEY="demo-test"):
            for q, intent in [("BHYT là gì?", "definition"), ("Đang khó thở", "emergency"),
                              ("Lịch làm demo@example.invalid", "private"),
                              ("Từ cổng chính đến khoa mắt", "route"), ("Xin quy trình nội bộ", "denied")]:
                r = self.ask(q)
                self.assertEqual(r["intent"], intent)
                self.assertEqual(r["rattle"]["action"], "pass")
            request.assert_not_called()

    def test_external_only_fixed_topics_and_validated_index(self):
        doc = dict(title="Giờ làm việc (dữ liệu mẫu)", audience="patient", text="PRIVATE_DOC", source="ORIGIN")
        fake = {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"index":1}'}]}}]}
        with patch.dict(os.environ, GEMINI_API_KEY="DEMO_KEY"), patch.object(gem, "_post") as send:
            send.return_value.status_code = 200
            send.return_value.json.return_value = fake
            decision = gem.gemini_decide("lịch làm PRIVATE_QUERY", [doc], "patient")
            self.assertEqual((decision["decision"], decision["index"]), ("answer", 1))
            self.assertNotIn("DEMO_KEY", send.call_args.args[0])
            payload = json.dumps(send.call_args.kwargs["json"])
            self.assertFalse(any(s in payload for s in ["PRIVATE_QUERY", "PRIVATE_DOC", "ORIGIN", "DEMO_KEY"]))
            self.assertTrue(gem.gemini_decide("lịch làm", [doc], "patient")["cached"])
            self.assertEqual(gem.gemini_decide("lịch làm", [doc], "staff")["decision"], "local")
            self.assertEqual(gem.gemini_decide("lịch làm", [{**doc, "audience":"staff"}], "patient")["decision"], "local")
            self.assertEqual(send.call_count, 1)
            gem._CACHE.clear()
            fake["candidates"][0]["content"]["parts"][0]["text"] = '{"index":99}'
            self.assertEqual(gem.gemini_decide("lịch làm", [doc], "patient")["decision"], "error")

    def test_google_outage_and_abstention(self):
        with patch.dict(os.environ, GEMINI_API_KEY="DEMO_KEY"), patch.object(gem, "_post") as send:
            send.return_value.status_code = 429
            result = self.ask("lịch làm")
            self.assertEqual(result["gemini"]["decision"], "error")
            self.assertEqual(result["handledBy"], "rag")
            self.assertTrue(result["source"])
            self.assertNotIn("DEMO_KEY", json.dumps(result))
            gem._CACHE.clear()
            send.return_value.status_code = 200
            send.return_value.json.return_value = {
                "candidates":[{"finishReason":"STOP","content":{"parts":[{"text":'{"index":0}'}]}}]}
            result = self.ask("lịch làm")
            self.assertEqual(result["gemini"]["decision"], "abstain")
            self.assertFalse(result["resolved"])
            self.assertNotIn("07:00", result["text"])
