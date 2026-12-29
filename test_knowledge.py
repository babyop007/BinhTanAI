"""Kiểm thử bằng MongoDB riêng, chỉ giả lập giao tiếp bên ngoài."""
import json
import os
from itertools import product
from unittest.mock import patch

import claude_ai as engine
import claude_verify as verify
import claude_store as store
import gemini_decision as gem
import lean_runtime as lean
from test_terms import MongoApiCase


class KnowledgeTests(MongoApiCase):
    def setUp(self):
        self.assertFalse(gem.gemini_status()["configured"])
        gem._CACHE.clear()
        self.addCleanup(gem._CACHE.clear)

    def test_all_policy_entries(self):
        self.assertEqual(lean.lean_status()["evidenceCases"], 128)
        for a,b,c,d,e,f,g in product([False,True], repeat=7):
            expected = "block" if g else "pass" if a and b and c else "repair" if d and e and f else "block"
            self.assertEqual(lean.release_action(a,d,aligned=b,supported=c,repair_aligned=e,
                             repair_supported=f,conflict=g), (expected, True))

    def test_corrections_across_turns(self):
        ctx = {}
        for q,a,b,d in [
            ("t đang đứng ở cổng chính mún đến khoa mắt","cong-chinh","khoa:eye",60),
            ("à nhầm, qua xét nghiệm nhé","cong-chinh","khoa:lab",45),
            ("đổi điểm đi sang cổng tây","cong-tay","khoa:lab",105),
            ("từ đó tới nhà thuốc","khoa:lab","khoa:pharmacy",40),
            ("Tôi ở cổng chính không đi khoa mắt mà sang nhà thuốc","cong-chinh","khoa:pharmacy",43)]:
            r = self.ask(q, ctx)
            ctx = r["ctx"]
            self.assertEqual((r["route"]["from"],r["route"]["to"],r["route"]["distance"]), (a,b,d))
            self.assertEqual(r["rattle"]["factScope"], "map")
        self.assertEqual(self.ask("mún đặt hẹn khám trực tuyến", ctx)["title"], "Đặt khám")
        self.assertEqual(self.ask("Thủ tục khám hay giờ khám?",ctx)["intent"], "clarify")

    def test_bad_assumptions(self):
        for q,intent,wrong in [
            ("khoa mắt ở lầu 9 đúng không?", "place", "lầu 9"),
            ("BHYT có phải là bảo hiểm xe máy không?", "definition", "xe máy"),
            ("từ cổng chính đến khoa mắt có phải 500 m không?", "route", "500 m")]:
            r = self.ask(q)
            self.assertEqual(r["intent"], intent)
            self.assertNotIn(wrong,r["text"].lower())
        self.assertEqual(self.ask("xin hỏi bhyt là j")["terms"][0]["id"], "bhyt")

    def test_wrong_gemini_intent_local_repair(self):
        with patch.dict(os.environ, GEMINI_API_KEY="DEMO_KEY"), patch.object(gem,"_post") as send:
            send.return_value.status_code = 200
            send.return_value.json.return_value = {"candidates":[{"finishReason":"STOP",
                "content":{"parts":[{"text":'{"index":3}'}]}}]}
            r = self.ask("PRIVATE_TOKEN mình ko định đặt lịch, chỉ muốn xem giờ làm việc")
            self.assertEqual(r["intent"], "hours")
            self.assertEqual(r["rattle"]["action"], "repair")
            self.assertEqual(r["rattle"]["initialIssues"], ["Khớp ý định và đối tượng"])
            self.assertEqual(send.call_count,1)
            prompt = send.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"]
            self.assertNotIn("PRIVATE_TOKEN",prompt)
            self.assertIn("loại Đặt lịch trước",prompt)
            self.assertNotIn("DEMO_KEY",prompt)

    def test_wrong_document_choice(self):
        docs = [d for d in store.list_kb() if d["title"].startswith(("Giờ làm việc (","Giấy tờ khám BHYT ("))]
        def hit(doc):
            return dict(docId=doc["id"], text=doc["content"], title=doc["title"],
                        source=doc["sourceLabel"], sample=doc["sample"], audience=doc["audience"])
        hits = [hit(d) for d in docs]
        self.assertEqual(len(hits),2)
        decision = dict(decision="answer", index=2, model="test", used=True, purpose="document")
        with patch.object(engine,"rag_search",return_value=hits), patch.object(verify,"gemini_decide",return_value=decision):
            r = self.ask("lịch làm")
            self.assertEqual(r["rattle"]["action"], "repair")
            self.assertTrue(r["title"].startswith("Giờ làm việc"))
            self.assertFalse(r.get("docs"))

    def test_semantic_only_damage(self):
        original = engine._draft
        def broken(q,u,mode,ctx,*,local_only):
            r = original(q,u,mode,ctx,local_only=local_only)
            if not local_only:
                if r["intent"] == "route":
                    step = r["route"]["steps"][0]
                    before = step["instruction"]
                    step["instruction"] = "Đi đến khu Z9 rồi rẽ trái."
                    r["text"] = r["text"].replace(before,step["instruction"])
                else:
                    r["text"] += " Chỉ có thể đăng ký ở khu Z9."
                self.assertEqual(verify.rattle_check(q,r,mode)["verdict"], "pass")
            return r
        with patch.object(engine,"_draft",side_effect=broken):
            for q in ("BHYT là gì?", "lịch làm","Khoa Mắt ở đâu?", "đau bụng",
                      "Từ cổng chính đến khoa Mắt","Giờ làm việc","Số điện thoại bệnh viện"):
                r = self.ask(q)
                self.assertEqual(r["rattle"]["action"], "repair", q)
                self.assertNotIn("Z9", json.dumps(r))
                self.assertEqual(r["rattle"]["initialIssues"],["Nội dung khớp dữ liệu đối chiếu"])

    def test_wrong_department_name_in_database(self):
        good = self.ask("đau bụng")
        cond = self.db.conditions.find_one({"id": good["conditionId"]})
        key = {"id": cond["id"]}
        self.db.conditions.update_one(key,{"$set":{"deptName":"Khoa sai Z9"}})
        self.addCleanup(self.db.conditions.update_one,key,{"$set":{"deptName":cond["deptName"]}})
        from chat_reference import invalidate
        invalidate("conditions")
        result = self.ask("đau bụng")
        self.assertEqual(result["rattle"]["action"], "repair")
        self.assertEqual(result["text"],good["text"])
        self.assertNotIn("Z9",json.dumps(result))
        self.assertEqual(self.db.conditions.find_one(key)["deptName"],"Khoa sai Z9")

    def test_conflicting_documents(self):
        for room in ["Z8","Z9"]:
            item = store.add_kb(dict(title="Mục tra cứu hành lý", keywords="tra cứu hành lý",
                                    content="Nơi ký gửi tại khu "+room, audience="patient"))
            self.addCleanup(store.delete_kb,item["id"])
        r = self.http.post("/api/chat", json={"q":"Mục tra cứu hành lý"}).json()
        self.assertEqual(r["rattle"]["action"],"block")
        self.assertTrue(r["rattle"]["conflict"])
        self.assertNotIn("Z8",json.dumps(r))
        self.assertNotIn("Z9",json.dumps(r))

    def test_route_and_personal_measurement(self):
        with patch.object(store,"find_terms",wraps=store.find_terms) as lookup:
            self.assertEqual(self.ask("t đứng ở cổng chính muốn tới khoa Mắt")["intent"],"route")
            lookup.assert_not_called()
            self.assertEqual(self.ask("Chỉ số của tôi là 5 mmol")["intent"],"clinical")
        self.assertEqual(self.ask("BHYT là gì?")["intent"],"definition")

    def test_public_index_changes_with_contents(self):
        doc = dict(id="kb_test",title="Kiểm tra bản tin",content="Nội dung trước",keywords=["bản tin"],
                   audience="patient",sourceLabel="Kiểm thử",sample=False)
        for s in ("Nội dung trước","Nội dung sau"):
            doc["content"]=s
            result=engine.rag_search("kiểm tra bản tin","patient",docs=[doc])
            self.assertEqual(result[0]["text"],s)
            ref=engine.embed(f"{doc['title']} bản tin\n{s}")
            self.assertEqual(tuple(ref),engine._article_vector(f"{doc['title']} bản tin\n{s}"))

    def test_changed_template_before_draft(self):
        import conversation
        original = conversation.process
        def corrupted(*args,**kw):
            r = original(*args,**kw)
            if r and r.get("intent")=="hours":
                r["text"]="Tiếp nhận ở khu Z9."
            return r
        with patch.object(conversation,"process",side_effect=corrupted):
            r=self.http.post("/api/chat", json={"q":"Giờ làm việc"}).json()
            self.assertEqual(r["rattle"]["action"],"block")
            self.assertNotIn("Z9",json.dumps(r))

    def test_missing_evidence(self):
        r = self.ask("BHYT là gì?")
        r["text"] = r["text"].replace(" — ", " — Khu Z9. ")
        with patch.object(engine,"_draft",return_value=r):
            response = self.http.post("/api/chat", json={"q":"BHYT là gì?"}).json()
            self.assertEqual(response["rattle"]["action"],"block")
            self.assertNotIn("Z9",json.dumps(response))

    def test_repeat_semantic_failure_never_escapes(self):
        original = engine._draft
        def wrong(*args,**kw):
            r = original(*args,**kw)
            r["text"] += " Tầng 9, khu Z9."
            return r
        with patch.object(engine,"_draft",side_effect=wrong) as generate:
            r = self.http.post("/api/chat",json={"q":"BHYT là gì?"}).json()
            self.assertEqual(generate.call_count,2)
            self.assertEqual(r["rattle"]["action"],"block")
            self.assertNotIn("Z9",json.dumps(r))
