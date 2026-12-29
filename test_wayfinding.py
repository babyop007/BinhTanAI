"""Kiểm tra chỉ đường trên API thật, dùng MongoDB thử riêng như bộ từ điển."""
import unittest
from unittest.mock import patch
from test_terms import MongoApiCase
import claude_store as store


class Directions(MongoApiCase):
    def test_two_points(self):
        for q, start, goal in [
            ("Tôi đang đứng ở cổng chính, muốn đến khoa Xét nghiệm", "cong-chinh", "khoa:lab"),
            ("Tôi muốn đến khoa Răng Hàm Mặt từ Cổng 1", "cong-chinh", "khoa:dental"),
            ("Từ quầy tiếp nhận tôi muốn đến khoa Mắt", "quay-tiep-nhan", "khoa:eye"),
            ("Toi dang dung o nha thuoc muon sang khoa TMH", "khoa:pharmacy", "khoa:ent"),
            ("Khoa mắt → nhà thuốc", "khoa:eye", "khoa:pharmacy"),
            ("Đi từ CĐHA tới phòng XN bao xa?", "khoa:imaging", "khoa:lab"),
            ("Từ phòng chụp cộng hưởng từ đi qua nhà thuốc thế nào?", "khoa:imaging", "khoa:pharmacy"),
            ("Tôi muốn đi từ quầy tiếp nhận đến khoa nhi nội trú", "quay-tiep-nhan", "khoa:pediWard"),
            ("Đang ở khoa Răng Hàm Mặt muốn đi tới khoa mắt", "khoa:dental", "khoa:eye"),
        ]:
            with self.subTest(q=q):
                r = self.ask(q)
                self.assertEqual(r["intent"], "route")
                path = r["route"]
                self.assertTrue(path["ok"])
                self.assertEqual((path["from"], path["to"]), (start, goal))
                self.assertGreater(path["distance"],0)
                self.assertNotIn("145 m", r["text"])
                self.assertFalse(path["sample"])
                self.assertTrue(all(not st['sample'] for st in path['steps']))
                self.assertEqual(path["reason"],"simulation")
                self.assertIn(str(path["distance"])+" m", r["text"])
                self.assertIn("mô phỏng", r["text"])
                self.assertEqual(path, self.http.post("/api/claude/route", json={"from":start, "to":goal}).json())

    def test_first_message_keeps_both_points(self):
        for q in ("t đang đứng ở cổng chính muốn tới khoa mắt",
                  "t dang dung o cong chinh muon toi khoa mat",
                  "Tôi đang đứng ở cổng chính, tôi muốn tới khoa Mắt",
                  "t ở cổng chánh muốn đi tới khoa mắt",
                  "đứng ở cổng số một, muốn tới khoa Mắt để khám bệnh",
                  "T đang đứng ở cổng ch\u200bính muốn tới khoa Mắt"):
            with self.subTest(q=q):
                result = self.ask(q, {})
                self.assertEqual(result["intent"], "route")
                self.assertEqual(result["ctx"]["trip"], {"start":"cong-chinh","goal":"khoa:eye","wheelchair":False})
                self.assertEqual(result["route"]["distance"],60)
                self.assertNotIn("chọn điểm",result["text"].lower())
        with patch("claude_ai.store.list_locations",return_value=[]):
            r = self.ask("t đang đứng ở cổng chính muốn tới khoa mắt")
            self.assertEqual((r["route"]["from"],r["route"]["to"]),("cong-chinh","khoa:eye"))

    def test_first_message_then_goal(self):
        for q in ("t ở cổng chính","Cổng chính","t đang đứng ở cổng chính"):
            r = self.ask(q,{})
            self.assertEqual(r["ctx"]["trip"]["start"],"cong-chinh")
            follow = self.ask("muốn tới khoa mắt", r["ctx"])
            self.assertEqual(follow["route"]["from"],"cong-chinh")
            self.assertEqual(follow["route"]["to"],"khoa:eye")
        new = self.ask("muốn tới khoa mắt", {})
        self.assertEqual(new["intent"],"clarify")
        self.assertEqual(new["ctx"]["trip"]["start"],"")

    def test_ask_for_missing_points(self):
        empty = self.ask("Chỉ đường 3D")
        choice = self.ask("Cổng chính", empty["ctx"])
        self.assertEqual(choice["ctx"]["trip"]["start"], "cong-chinh")
        self.assertEqual(self.ask("Khoa Mắt", choice["ctx"])["route"]["to"], "khoa:eye")
        x = self.ask("Tôi đang đứng ở nhà thuốc")
        y = self.ask("Chỉ đường đến khoa Mắt")
        self.assertEqual(x["intent"], "clarify")
        self.assertEqual(y["intent"], "clarify")
        a = self.ask("Khoa Mắt", x["ctx"])["route"]
        b = self.ask("Quầy tiếp nhận", y["ctx"])["route"]
        self.assertEqual(a["from"], "khoa:pharmacy")
        self.assertEqual(b["from"], "quay-tiep-nhan")
        self.assertEqual(a["to"], b["to"])
        self.assertEqual(self.ask("Còn khoa Nội?", x["ctx"])["route"]["to"], "khoa:internal")
        self.assertEqual(self.ask("Tôi đang ở cổng 1", {"dept":"eye"})["route"]["to"], "khoa:eye")
        for q in ("Tôi đang ở cổng 2 muốn tới khoa mắt", "Đang đứng ở sảnh chính muốn đến TMH",
                  "Tôi đứng ở cổng 1 đến khoa ABC", "Tôi đứng ở cổng 1 đến khoa Nhi"):
            r = self.ask(q)
            self.assertEqual(r["intent"], "clarify", q)
            self.assertNotIn("route", r)
        r = self.ask("Khoa Nhi nội trú", r["ctx"])
        self.assertEqual(r["route"]["to"], "khoa:pediWard")

    def test_alternatives_and_safety(self):
        a = self.ask("Từ Khoa Khám bệnh đến Xét nghiệm bao nhiêu mét?")
        self.assertTrue(a["route"]["estimated"])
        b = self.ask("Đi xe lăn", a["ctx"])
        self.assertFalse(b["route"]["wheelchairVerified"])
        self.assertIn("Chưa xác minh lối đi xe lăn", b["text"])
        c = self.ask("Đảo chiều", b["ctx"])
        self.assertTrue(c["route"]["wheelchair"])
        self.assertEqual(c["route"]["to"], a["route"]["from"])
        self.assertNotIn("Ngược chiều", c["text"])
        d = self.ask("Đường ngắn nhất", c["ctx"])
        self.assertEqual(d["route"]["distance"],a["route"]["distance"])
        z = self.ask("Từ Nhà thuốc đến Nhà thuốc")
        self.assertEqual(z["route"]["distance"], 0)
        with patch("claude_ai.list_edges", return_value=[]):
            r = self.ask("Từ nhà thuốc tới quầy tiếp nhận")
            self.assertTrue(r["route"]["estimated"])
            self.assertTrue(r["resolved"])
            self.assertEqual(r["route"]["distance"],29)
        for q, intent in [("Đang ở cổng 1 khó thở muốn tới khoa Mắt","emergency"),
                          ("Chỉ đường đến khoa Mắt 0987654321","private"),
                          ("Tôi đứng ở nhà thuốc nên uống thuốc gì?", "clinical"),
                          ("BHYT là gì?", "definition")]:
            self.assertEqual(self.ask(q, a["ctx"])["intent"], intent)

    def test_public_map(self):
        import campus_atlas as atlas
        from claude_ai import plan_route
        geo = self.http.get("/api/claude/map").json()
        self.assertFalse(geo["edges"])
        self.assertEqual(len(geo["nodes"]), 28)
        self.assertEqual(geo["geometry"], "/campus-osm.json")
        self.assertEqual(self.http.get(geo["geometry"]).json(), atlas.GEO)
        self.assertEqual(len(atlas.GEO["courts"]), 2)
        self.assertEqual(len(atlas.GEO["annexes"]), 4)
        self.assertNotIn("6735777924", atlas.NETWORK)
        self.assertEqual(atlas.PLACES["khoa:pediWard"]["floor"],1)
        self.assertEqual(atlas.PLACES["khoa:pediWard"]["anchor"],"")
        self.assertEqual(atlas.PLACES["ho-so"]["floor"],2)
        self.assertEqual(atlas.PLACES["khoa:lab"]["floor"], None)
        self.assertFalse(any("x" in n or "z" in n for n in geo["nodes"] if n["scope"]!="outside"))
        with patch("claude_ai.list_edges", return_value=store.list_edges()):
            for a in geo["nodes"]:
                for b in geo["nodes"]:
                    x, y = a["id"], b["id"]
                    walk = plan_route(x,y)
                    reverse = plan_route(y,x)
                    accessible = plan_route(x,y,True)
                    self.assertTrue(walk["ok"])
                    self.assertEqual(walk["distance"],reverse["distance"])
                    if x==y:
                        self.assertEqual(walk["distance"],0)
                        self.assertFalse(walk["steps"])
                        continue
                    if a["scope"]==b["scope"]=="outside":
                        self.assertFalse(accessible["ok"])
                        self.assertEqual(walk["distance"],walk["outdoorMeters"])
                    else:
                        self.assertTrue(accessible["estimated"])
                        self.assertFalse(accessible["wheelchairVerified"])
                        self.assertTrue(walk["estimated"])
                        self.assertEqual(walk["modelMeters"]+walk["outdoorMeters"],walk["distance"])
                    self.assertEqual(walk["distance"],sum(st["meters"] for st in walk["steps"]))
                    self.assertEqual(walk["steps"][0]["from"],x)
                    self.assertEqual(walk["steps"][-1]["to"],y)
                    self.assertEqual([p for st in walk["steps"] for p in st["points"]],
                                     [p for st in reverse["steps"] for p in st["points"]][::-1])
                    for left,right in zip(walk["steps"],walk["steps"][1:]):
                        self.assertEqual(left["points"][-1],right["points"][0])
                        self.assertEqual(left["to"],right["from"])
        before = self.db.edges.count_documents({})
        store._connect_demo_map(self.db)
        self.assertEqual(before, self.db.edges.count_documents({}))

    def test_landmarks_and_floors(self):
        a = self.ask("Tôi đang đứng ở cổng phía tây, muốn đến Khoa Khám bệnh")
        self.assertEqual(a["route"]["outdoorMeters"],68)
        self.assertEqual(a["route"]["distance"],113)
        self.assertIn("Tòa A",a["text"])
        self.assertIn("Lầu 1",a["text"])
        self.assertIn("sân trước",a["text"].lower())
        b = self.ask("Từ cổng chính đến Tiêm chủng")
        self.assertEqual(b["route"]["outdoorMeters"],8)
        self.assertIn("Khu Khám bệnh Dịch vụ",b["text"])
        self.assertEqual(self.ask("Từ lối Mã Lò đến cổng tây")["route"]["distance"],156)
        c = self.ask("Từ sân trước đến tổ hồ sơ bệnh án")
        self.assertIn("Lầu 2",c["text"])
        self.assertEqual(c["route"]["liftMeters"],8)
        d = self.ask("Từ cổng 1 tới khoa nhi nội trú")
        self.assertIn("Khu E",d["text"])
        self.assertEqual(d["route"]["outdoorMeters"],8)
        self.assertIn("bridge",[s["kind"] for s in d["route"]["steps"]])

    def test_survey_has_priority_and_demo_is_ignored(self):
        from claude_ai import plan_route
        a,b = "cong-chinh","khoa:lab"
        edge = {"from":a,"to":b,"verified":True,"wheelchair":False,
                "sample":False,"meters":36,"instruction":"Tuyến khảo sát riêng"}
        with patch("claude_ai.list_edges", return_value=[dict(edge,sample=True,meters=4),edge]):
            result=plan_route(a,b)
            self.assertEqual(result["reason"],"survey")
            self.assertEqual(result["distance"],36)
            self.assertFalse(plan_route(a,b,True)["wheelchairVerified"])
            self.assertFalse(plan_route(a,"invalid")["ok"])

    def test_floor_queries(self):
        for q,level,word in [("Lầu 1 có những khoa nào?",1,"Khoa Khám bệnh"),
                             ("Tầng 2 có phòng nào?",2,"Tổ Hồ sơ bệnh án"),
                             ("Sơ đồ tầng trệt",0,"Xét nghiệm"),
                             ("Phòng Tổ chức cán bộ ở đâu?",2,"Hành chính"),
                             ("Tổ hồ sơ bệnh án ở lầu mấy?",2,"Lầu 2")]:
            with self.subTest(q=q):
                reply = self.ask(q)
                self.assertEqual(reply["route"]["focusFloor"],level)
                self.assertEqual(reply["route"]["reason"],"directory")
                self.assertIn(word,reply["text"])
                self.assertFalse(reply["route"]["steps"])
        other=self.ask("Từ cổng 1 đến tổ hồ sơ bệnh án")
        self.assertEqual(other["route"]["reason"],"simulation")
        self.assertEqual(other["route"]["goalInfo"]["floor"],2)

if __name__ == "__main__":
    unittest.main(verbosity=2)
