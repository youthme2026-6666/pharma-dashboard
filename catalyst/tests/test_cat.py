import datetime as dt
import json
import os
import shutil
import sys
import tempfile
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import cat  # noqa: E402


class Grammar(unittest.TestCase):
    def test_windows(self):
        D = dt.date
        self.assertEqual(cat.parse_win("2027-H1"), (D(2027, 1, 1), D(2027, 6, 30), "H"))
        self.assertEqual(cat.parse_win("2026-Q4"), (D(2026, 10, 1), D(2026, 12, 31), "Q"))
        self.assertEqual(cat.parse_win("2027-02"), (D(2027, 2, 1), D(2027, 2, 28), "M"))
        self.assertEqual(cat.parse_win("2026-12-23"), (D(2026, 12, 23), D(2026, 12, 23), "D"))
        self.assertEqual(cat.parse_win("2027-02-01~2027-02-05"), (D(2027, 2, 1), D(2027, 2, 5), "W"))
        self.assertEqual(cat.parse_win(">2027"), (D(2028, 1, 1), None, "O"))
        self.assertEqual(cat.parse_win("未公布"), (None, None, "O"))
        self.assertEqual(cat.parse_win("mid-2027")[2], "H")
        with self.assertRaises(ValueError):
            cat.parse_win("明年春天")

    def test_months(self):
        self.assertEqual(cat.add_months(dt.date(2027, 1, 31), 1), dt.date(2027, 2, 28))
        self.assertEqual(cat.add_months(dt.date(2026, 11, 30), 14), dt.date(2028, 1, 30))


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cx = cat.Ctx("2026-12-01")
        cls.ev = cat.assemble(cls.cx)

    def find(self, cid):
        return cat.find(self.ev, cid)

    def test_no_errors(self):
        self.assertEqual([i for i in self.cx.issues if i["level"] == "error"], [])

    def test_overlay_merges_into_pyramid_trial(self):
        e = self.find("harmoni3_sq_tl")
        self.assertEqual(e["id"], "t.harmoni_3_sq.readout")
        self.assertTrue(e["past"])
        self.assertEqual(len(e["hist"]), 2)
        self.assertEqual(e["punct"]["r"], "ontime")

    def test_punctuality_early_and_tolerance(self):
        self.assertEqual(self.find("neladalkib_appr")["punct"]["r"], "early")   # 提前 10 天
        self.assertEqual(self.find("harmoni_crl")["punct"]["r"], "ontime")      # 提前 1 天在容差内

    def test_rule_derivation(self):
        g = self.ev["reta_filing~decision"]
        self.assertEqual((g["s"], g["e"]), (dt.date(2027, 3, 1), dt.date(2028, 3, 31)))
        p = self.ev["t.harmoni_3_nsq.readout~present"]
        self.assertEqual(p["s"], dt.date(2027, 6, 4))     # ASCO 2027
        self.assertEqual(p["e"], dt.date(2027, 9, 14))    # WCLC 2027
        self.assertTrue(self.ev["t.harmoni_3_nsq.readout~decision"]["cond"])

    def test_exposure_signs(self):
        ex = {x["t"]: x["k"] for x in self.ev["t.harmoni_3_nsq.readout"]["ex"]}
        self.assertEqual(ex["9926.HK"], "own")
        self.assertEqual(ex["SMMT"], "partner")
        self.assertEqual(ex["MRK"], "control")
        self.assertEqual(ex["BNTX"], "class")

    def test_status(self):
        # 用造的事件测规则，不依赖维护会话会改的真实时间窗（2026-12-01 为今天）
        D = dt.date
        st = lambda **e: cat.status_of(self.cx, e)
        self.assertEqual(st(s=D(2026, 7, 1), e=D(2026, 12, 31), p="H"), "closing")
        self.assertEqual(st(s=D(2026, 11, 30), e=D(2026, 11, 30), p="D", res="pending"), "due")
        self.assertEqual(st(s=D(2026, 7, 1), e=D(2026, 10, 31), p="Q"), "overdue")
        self.assertEqual(st(s=D(2026, 12, 10), e=D(2026, 12, 10), p="D"), "imminent")
        self.assertEqual(st(s=D(2027, 1, 1), e=D(2027, 6, 30), p="H"), "upcoming")
        self.assertEqual(st(), "open")
        self.assertEqual(st(past=True, s=D(2026, 11, 17)), "done")

    def test_covers_suppresses_guidance_and_registry_events(self):
        cx = cat.Ctx("2026-12-01")
        g = [x for x in cx.guidance if x["drug"] in cx.drugs and x["win"] >= "2027"][0]
        cx.guidance = [g]
        ev = cat.build_events(cx)
        gid = [k for k, v in ev.items() if v.get("from") == "guidance"]
        self.assertEqual(len(gid), 1)
        cx.cur = {"events": cx.cur["events"] + [{"id": "zz_fulfilled", "kind": "decision", "title": "指引已兑现", "date": "2026-11-17",
                                                  "covers": [gid[0]], "src": [{"u": "https://example.org", "n": "x"}]}]}
        ev = cat.build_events(cx)
        self.assertNotIn(gid[0], ev)
        self.assertIn("zz_fulfilled", ev)

    def test_set_window_clears_pending_outcome(self):
        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, "data"))
            cur = {"events": [{"id": "x_pdufa", "kind": "decision", "title": "x", "date": "2026-11-30",
                               "outcome": {"res": "pending", "text": "目标日已过"}},
                              {"id": "y_done", "kind": "decision", "title": "y", "date": "2026-11-30",
                               "outcome": {"res": "approved", "text": "获批"}}]}
            with open(os.path.join(tmp, "data", "curated.json"), "w", encoding="utf-8") as f:
                json.dump(cur, f)
            args = type("A", (), {"win": "2027-02-28", "by": "延期", "src": "https://example.org", "basis": "official", "asof": "2026-11-25"})
            with unittest.mock.patch.object(cat, "D", lambda p: os.path.join(tmp, p)):
                args.id = "x_pdufa"
                cat.cmd_set_window(args)
                args.id = "y_done"
                cat.cmd_set_window(args)
            with open(os.path.join(tmp, "data", "curated.json"), encoding="utf-8") as f:
                out = {c["id"]: c for c in json.load(f)["events"]}
            self.assertNotIn("outcome", out["x_pdufa"])
            self.assertEqual(out["x_pdufa"]["date"], "2027-02-28")
            self.assertEqual(out["y_done"]["outcome"]["res"], "approved")   # 已有结果的不动
        finally:
            shutil.rmtree(tmp)

    def test_covers_suppresses_auto_event(self):
        self.assertNotIn("harmoni_2.OS", self.ev)

    def test_page_has_no_hardcoded_content(self):
        with open(os.path.join(ROOT, "web", "template.html"), encoding="utf-8") as f:
            s = f.read()
        for w in ("HARMONi", "ivonescimab", "AVANZAR", "康方", "Summit", "礼来"):
            self.assertNotIn(w, s)


class Precedents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cx = cat.Ctx("2026-12-01")
        cls.ev = cat.assemble(cls.cx)

    def test_judged_links_are_past_and_recalled(self):
        n = 0
        for e in self.ev.values():
            for l in (e.get("pre") or {}).get("links", []):
                p = self.ev[l["p"]]
                self.assertTrue(p.get("past"))
                if "cand" in e:  # 已揭晓的事件不再算候选，只查待揭晓的
                    groups = {cat.gkey(self.ev[c["id"]]) for c in e["cand"]}
                    self.assertIn(cat.gkey(p), groups)
                self.assertIn(e["id"], p["cited"])
                n += 1
        self.assertGreater(n, 10)

    def test_revealed_judged_event_no_false_warning(self):
        cx = cat.Ctx("2026-12-21")
        ev = cat.assemble(cx)
        revealed = [e for e in ev.values() if e.get("past") and (e.get("pre") or {}).get("links")]
        self.assertTrue(revealed)
        ids = {e["id"] for e in revealed}
        self.assertFalse([i for i in cx.issues if i["id"] in ids and "不在确定性候选里" in i["msg"]])

    def test_candidates_never_future_or_self(self):
        for e in self.ev.values():
            for c in e.get("cand", []):
                self.assertNotEqual(c["id"], e["id"])
                self.assertTrue(self.ev[c["id"]].get("past"))

    def test_import_rejects_invented_number(self):
        path = os.path.join(ROOT, "data", "precedents.json")
        with open(path, encoding="utf-8") as f:
            before = f.read()
        e = next(x for x in self.ev.values() if x.get("cand"))
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump({e["id"]: {"line": "能否过线", "bar": "HR 0.123 以下", "links": [{"p": e["cand"][0]["id"], "type": "bench", "why": "基准", "w": "中"}]}}, tmp, ensure_ascii=False)
        tmp.close()
        try:
            class A: pass
            a = A(); a.file = tmp.name; a.by = "测试"; a.version = None; a.today = "2026-12-01"
            self.assertEqual(cat.cmd_import_precedents(a), 1)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), before)
        finally:
            os.unlink(tmp.name)


class Digest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cx = cat.Ctx("2026-12-01")
        cls.ev = cat.assemble(cls.cx)

    def test_every_clinical_reveal_within_a_year_has_a_read_or_is_listed(self):
        """一年内的临床揭晓要有读法；还没写的列进核对清单（info）和任务书，由维护会话补。
        登记号每天同步会把新的试验挪进一年内，所以这里不要求“全都有”，只要求没有的都被列出来。"""
        T = self.cx.today
        listed = {i["id"] for i in self.cx.issues if "简报读法" in i["msg"]}
        for e in self.ev.values():
            if cat.is_upcoming_clinical(e) and e.get("w", 1) >= 2 and e.get("s") and (e["s"] - T).days <= 365:
                self.assertTrue("dg" in e or (e.get("cid") or e["id"]) in listed, e["id"])

    def test_read_fields_within_limits(self):
        lim = self.cx.cfg["digest"]["limits"]
        for e in self.ev.values():
            for f, n in lim.items():
                self.assertLessEqual(len((e.get("dg") or {}).get(f) or ""), n, e["id"])
            self.assertLessEqual(len((e.get("dg") or {}).get("tk") or []), 3)

    def test_window_change_marks_read_stale(self):
        cx = cat.Ctx("2026-12-01")
        ev = cat.assemble(cx)
        e = cat.find(ev, "harmoni3_nsq_tl")
        self.assertNotIn("stale", e["dg"])
        e["s"], e["e"] = dt.date(2027, 7, 1), dt.date(2027, 12, 31)
        cat.attach_digest(cx, ev)
        self.assertIn("stale", e["dg"])

    def test_import_rejects_invented_number_and_foreign_ticker(self):
        path = os.path.join(ROOT, "data", "digest.json")
        with open(path, encoding="utf-8") as f:
            before = f.read()
        for bad in ({"h": "测试", "say": "HR 0.123", "tk": []}, {"h": "测试", "say": "无数字", "tk": ["AAPL"]}):
            tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
            json.dump({"harmoni3_nsq_tl": bad}, tmp, ensure_ascii=False)
            tmp.close()
            try:
                class A: pass
                a = A(); a.file = tmp.name; a.by = "测试"; a.version = None; a.today = "2026-12-01"
                self.assertEqual(cat.cmd_import_digest(a), 1)
                with open(path, encoding="utf-8") as f:
                    self.assertEqual(f.read(), before)
            finally:
                os.unlink(tmp.name)


class Registry(unittest.TestCase):
    def test_completion_date_becomes_readout_window(self):
        cx = cat.Ctx("2026-12-03")
        ev = cat.assemble(cx)
        trials = cx.trials if isinstance(cx.trials, dict) else {t["id"]: t for t in cx.trials}
        # 不挑“还没有时间窗”的事件：登记号每天同步后，没有公司指引的读出都已经按登记推过窗口了
        e = next(x for x in ev.values() if x["kind"] == "readout" and not x.get("past")
                 and not (x.get("basis") in ("company", "official", "statutory") and x.get("s"))
                 and (trials.get(x.get("trial") or "") or {}).get("nct"))
        nct = trials[e["trial"]]["nct"]
        n = cat.apply_registry(cx, ev, snap={nct: {"pcd": "2027-03", "pcd_type": "ESTIMATED", "status": "ACTIVE_NOT_RECRUITING"}})
        self.assertGreaterEqual(n, 1)
        self.assertEqual(e["basis"], "registry")
        self.assertEqual(e["s"], cat.dt.date(2027, 4, 1))
        self.assertEqual(e["nct"], nct)


class DashboardFin(unittest.TestCase):
    """公司页“经营”“产品”：从看板统一格式数据摘录最近 9 期，没有单季用半年；产品拆分对齐同样的期间。"""

    def write(self, root, name, rows):
        import csv
        os.makedirs(os.path.join(root, "data", "x"), exist_ok=True)
        with open(os.path.join(root, "data", "x", name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    def test_quarters_and_products(self):
        root = tempfile.mkdtemp()
        try:
            inc = [{"fiscal_year": "2026", "fiscal_period": q, "period_end": e, "months": "3", "currency": "USD", "source": "SEC",
                    "revenue": r, "rnd": "10", "cost_of_sales": "", "gross_profit": "", "sga": "", "operating_income": "", "net_income": ""}
                   for q, e, r in (("Q1", "2026-03-31", "100"), ("Q2", "2026-06-30", "110"), ("Q3", "2026-09-30", "120"))]
            inc.append(dict(inc[-1], fiscal_period="9M", months="9", revenue="330"))
            self.write(root, "income.csv", inc)
            self.write(root, "segments.csv", [{"period_end": "2026-09-30", "months": "3", "axis": "product", "member": "A", "name_zh": "甲",
                                               "name_en": "A", "group": "", "value": "70"},
                                              {"period_end": "2026-06-30", "months": "3", "axis": "product", "member": "A", "name_zh": "甲",
                                               "name_en": "A", "group": "", "value": "60"}])
            x = cat.dashboard_fin(root, "x")
            self.assertEqual(x["per"], "Q")
            self.assertEqual([p[0] for p in x["p"]], ["2026Q1", "2026Q2", "2026Q3"])
            self.assertEqual(x["inc"]["revenue"], [100.0, 110.0, 120.0])
            self.assertEqual(x["prod"]["items"][0]["v"], [None, 60.0, 70.0])
            self.assertIsNone(cat.dashboard_fin(root, "nobody"))
            # 收入构成只有全年（20-F 公司、A 股年报）：产品栏用全年期间和全年营收
            inc.append(dict(inc[0], fiscal_year="2025", fiscal_period="FY", period_end="2025-12-31", months="12", revenue="400"))
            self.write(root, "income.csv", inc)
            self.write(root, "segments.csv", [{"fiscal_year": "2025", "fiscal_period": "FY", "period_end": "2025-12-31", "months": "12",
                                               "axis": "product", "member": "A", "name_zh": "甲", "name_en": "A", "group": "", "value": "300"}])
            x = cat.dashboard_fin(root, "x")
            self.assertEqual((x["per"], x["prod"]["per"], x["prod"]["p"], x["prod"]["rev"]), ("Q", "Y", [["2025FY", "2025-12-31"]], [400.0]))
            self.assertEqual(x["prod"]["items"][0]["v"], [300.0])
        finally:
            shutil.rmtree(root, ignore_errors=True)


class CoAssets(unittest.TestCase):
    """公司页“管线”列全：公司管线采集的全部在研 / 上市资产（没对上药物库的也要），去掉已在药物清单里的和同名的。"""

    def test_snapshot_and_filter(self):
        root = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(root, "disease_pyramid", "data"))
            src = lambda d: {"url": "https://sec.example/%s" % d, "date": d}
            rows = [{"aid": "v.x1", "asset": "VX-1", "ind": "pain", "ikey": "pain", "phase": "p2", "status": "active", "src": src("2026-01-01")},
                    {"aid": "v.x1", "asset": "VX-1", "ind": "pain", "ikey": "pain", "phase": "p3", "status": "active", "src": src("2026-05-01")},
                    {"aid": "v.x1", "asset": "VX-1", "ind": "gout", "ikey": "gout", "phase": "p1", "status": "unlisted", "src": src("2026-05-01")},
                    {"aid": "v.old", "asset": "OLD", "ind": "x", "ikey": "x", "phase": "p2", "status": "stopped", "src": src("2025-01-01")},
                    {"aid": "v.tk", "asset": "TRIKAFTA", "ind": "CF", "ikey": "cf", "phase": "approved", "status": "approved", "src": src("2026-02-01")}]
            assets = [{"id": "v.x1", "co": "vertex", "name": "VX-1", "names": [["vx1", "code"]], "drug": None, "mod": "sm"},
                      {"id": "v.old", "co": "vertex", "name": "OLD", "drug": None},
                      {"id": "v.tk", "co": "vertex", "name": "TRIKAFTA", "drug": None}]
            for n, x in (("pipeline.json", rows), ("assets.json", assets)):
                with open(os.path.join(root, "disease_pyramid", "data", n), "w", encoding="utf-8") as f:
                    json.dump(x, f)
            co = cat.pyramid_coassets(root)["vertex"]
            self.assertEqual([a["id"] for a in co["a"]], ["v.tk", "v.x1"])          # 停止、只剩“未再列出”的不要；按阶段排
            x1 = co["a"][1]
            self.assertEqual((x1["ph"], x1["i"][0][:3]), ("p3", ["pain", "p3", "active"]))   # 同一适应证取最新一条
            self.assertEqual(co["u"][x1["i"][0][4]], "https://sec.example/2026-05-01")
            cx = type("C", (), {})()
            cx.coassets, cx.co2t, cx.drug_names = {"vertex": co}, {}, {}
            cx.drugs = {"d_tk": {"name": "TRIKAFTA/KAFTRIO", "en": "elexacaftor"}}
            got = cat.coassets_of(cx, {"id": "VRTX", "pyr": ["vertex"]}, {"d_tk"})
            self.assertEqual([a["id"] for a in got["xa"]], ["v.x1"])               # 和药物清单同名的 TRIKAFTA 不重复列
            self.assertEqual(got["xu"][got["xa"][0]["i"][0][4]], "https://sec.example/2026-05-01")
            self.assertEqual(cat.coassets_of(cx, {"id": "X", "pyr": ["nobody"]}, set()), {})
        finally:
            shutil.rmtree(root, ignore_errors=True)


class Guidance(unittest.TestCase):
    """公司原话里的“预计何时” → 事件种类和时间窗；只认将来时，时间取离动作最近的那个。"""

    def test_phrases(self):
        g = cat.guide_events
        self.assertEqual(g("Vertex remains on track to complete enrollment in both Phase 3 studies by the end of 2026 and to share results in mid-2027."),
                         [("readout", "mid-2027", "mid-2027")])
        self.assertEqual(g("Vertex is on track to share results from the study in the first half of 2027."), [("readout", "2027-H1", "first half of 2027")])
        self.assertEqual(g("C5 siRNA gMG: on track for FDA submission in Q1 2027")[0][:2], ("filing", "2027-Q1"))
        self.assertEqual(g("under review with the US FDA, with PDUFA date anticipated in November 2026.")[0][0], "decision")
        self.assertEqual(g("Positive results were reported in March 2026."), [])           # 已经发生的不算
        self.assertEqual(g("The company expects to initiate Phase 3 studies in 2026."), [])    # 启动试验不是揭晓

    def test_registry_discovery_matches_drug_and_sponsor(self):
        sys.path.insert(0, ROOT)
        from adapters import ctgov
        rec = {"ints": ["Drug: VX-147", "Drug: Placebo"], "sponsor": "Vertex Pharmaceuticals Incorporated"}
        self.assertTrue(ctgov.matches(rec, ["VX-147", "inaxaplin"], ["Vertex"]))
        self.assertFalse(ctgov.matches(rec, ["VX-14"], ["Vertex"]))                     # 整词才算
        self.assertFalse(ctgov.matches(rec, ["VX-147"], ["Lilly"]))                     # 不是这家公司申办
        self.assertEqual(ctgov.usable_names(["15 mg", "once daily", "Rinvoq", "upadacitinib", "ABC"]), ["Rinvoq", "upadacitinib"])
        lib = {"ints": ["Drug: Milvexian", "Drug: Apixaban"], "sponsor": "Janssen Research & Development, LLC", "collabs": ["Bristol-Myers Squibb"]}
        self.assertTrue(ctgov.matches(lib, ["milvexian"], ["Bristol", "Myers", "Squibb"]))             # 合作方也算
        self.assertTrue(ctgov.matches(lib, ["milvexian"], ["Johnson"]))                                # 强生的试验用 Janssen 申办
        self.assertFalse(ctgov.matches(lib, ["milvexian"], ["Amgen"]))
        self.assertEqual(ctgov.usable_names(["islatravir (", "MK-8591D"]), ["islatravir", "MK-8591D"])  # 截断的半个括号去掉


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cx = cat.Ctx("2026-12-03")
        cls.ev = cat.assemble(cls.cx)

    def test_seed_records_pass(self):
        self.assertEqual([i for i in self.cx.issues if str(i["id"]).startswith("res.")], [])
        self.assertFalse(self.cx.results["keynote_189"]["auto"])

    def test_every_readout_with_endpoints_has_a_page(self):
        for e in self.ev.values():
            if e.get("past") and e["kind"] in cat.RES_READ_KINDS and e.get("eps"):
                self.assertIn(e.get("rk"), self.cx.results, e["id"])

    def test_failed_primary_is_surfaced(self):
        r = self.cx.results["keynote_d46_evoke_03"]
        self.assertEqual(r["verdict"]["met"], "no")
        self.assertEqual(r["flags"][0]["lvl"], "bad")
        auto = self.cx.results["harmoni_tl"]
        self.assertIn(False, [p.get("met") for p in auto["primary"]])
        self.assertEqual(auto["flags"][0]["lvl"], "bad")

    def _rec(self, **kw):
        import copy
        it = copy.deepcopy(cat.load("data/results.json")["items"]["keynote_189"])
        it.update(kw)
        return it

    def test_rejects_invented_number(self):
        it = self._rec(verdict={"met": "yes", "t": "OS HR 0.37，碾压"})
        self.assertTrue(any("0.37" in m for m in cat.check_result(self.cx, self.ev, "x", it)))

    def test_rejects_yes_when_primary_failed(self):
        it = self._rec()
        it["primary"][0]["met"] = False
        errs = cat.check_result(self.cx, self.ev, "x", it)
        self.assertTrue(any("结论却写" in m for m in errs))
        self.assertTrue(any("bad" in m for m in errs))

    def test_curve_must_fall(self):
        it = self._rec()
        it["curves"]["OS"]["arm"] = [[22.0, 50], [60, 69.2]]
        self.assertTrue(any("比例不升" in m for m in cat.check_result(self.cx, self.ev, "x", it)))


class CtGov(unittest.TestCase):
    def test_change_detection(self):
        from adapters import ctgov
        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, "data"))
            cx = cat.Ctx("2026-12-01")
            ctgov.sync(cx, tmp, fixture=os.path.join(ROOT, "tests", "fixtures", "ctgov_old.json"))
            _, changes, errors = ctgov.sync(cx, tmp, fixture=os.path.join(ROOT, "tests", "fixtures", "ctgov_new.json"))
            ch = [c for c in changes if c["nct"] == "NCT05899608"]
            self.assertEqual(len(ch), 1)
            self.assertEqual(ch[0]["to"]["pcd"], "2027-05")
            self.assertEqual(ch[0]["suggest"]["basis"], "registry")
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()


class Funding(unittest.TestCase):
    """资金层快照：pull-funding 只留页面要的字段；快照太旧、代码不在股票清单里时 build 提醒。"""
    def test_snapshot_and_checks(self):
        cx = cat.Ctx()
        if not cx.funding:
            self.skipTest("没有资金层快照")
        f = cat.funding_of(cx)
        self.assertTrue(f["companies"])
        for c in f["companies"]:
            self.assertIn(c["id"], cx.tickers, c["id"])
            self.assertNotIn("fin_tags", c.get("metrics") or {})
            self.assertLessEqual(len((c.get("market_data") or {}).get("weekly") or []), 60)
            if c.get("risk"):
                self.assertIn(c["risk"], ("紧", "留意", "宽", "自给"))
        old = dict(cx.funding, asof=(cx.today - dt.timedelta(days=cat.FUNDING_STALE_DAYS + 5)).isoformat())
        cx.funding, cx.issues = old, []
        cat.funding_of(cx)
        self.assertTrue(any(i["id"] == "funding" and i["level"] == "warn" for i in cx.issues))


class PromoteApproved(unittest.TestCase):
    def test_past_approval_lifts_stale_phase(self):
        import types
        issues = []
        cx = types.SimpleNamespace(drugs={"a": {"name": "A", "phase": "filed"}, "b": {"name": "B", "phase": "p3"}, "c": {"name": "C", "phase": "filed"}},
                                   us_approved=set(), issue=lambda lv, i, m: issues.append((lv, i)))
        ev = {"x": {"id": "x", "drug": "a", "kind": "decision", "res": "approved", "past": True, "basis": "official", "region": "us", "s": dt.date(2026, 8, 28)},
              "y": {"id": "y", "drug": "b", "kind": "decision", "res": "crl", "past": True, "basis": "official"},
              "z": {"id": "z", "drug": "c", "kind": "decision", "res": "approved", "past": True, "basis": "official", "region": "cn"}}
        cat.promote_approved(cx, ev)
        self.assertEqual([cx.drugs[k]["phase"] for k in "abc"], ["approved", "p3", "approved"])   # 完全回复函不算
        self.assertEqual(cx.us_approved, {"a"})                                                    # 中国批准不算美国已批准
        self.assertEqual([i for _, i in issues], ["x", "z"])
