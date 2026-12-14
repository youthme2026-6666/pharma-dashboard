"""GPT 总开关和排队给 Claude：默认不调 GPT（一个请求都不发）；美股收入构成、礼来事件、公司管线整理都排队，
回答后照样过原来的确定性核对。不访问网络。"""
import datetime as dt
import glob
import json
import os
import shutil
import tempfile
import unittest

from agent.core import llmq
from agent.pipeline import gpt as G

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TODAY = dt.date(2026, 12, 12)


def read(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def boom(req, timeout=None):
    raise AssertionError("GPT 停用时不应该发出任何请求：%s" % req.full_url)


class EnvMixin:
    def setUp(self):
        self.saved_env = os.environ.pop("USE_GPT", None)
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        if self.saved_env is not None:
            os.environ["USE_GPT"] = self.saved_env
        else:
            os.environ.pop("USE_GPT", None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def answer(self, cid, key, data, by="Claude"):
        p = os.path.join(self.tmp, "ans.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        self.assertEqual(llmq.main(["--root", self.tmp, "answer", cid, key, p, "--by", by]), 0)

    def asks(self):
        return sorted((a[0], a[1]) for a in llmq.list_asks(self.tmp) if not a[4])


class TestSwitch(EnvMixin, unittest.TestCase):
    def test_repo_config_has_gpt_off(self):
        with open(os.path.join(ROOT, "agent", "config.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        self.assertIs(cfg["gpt"]["enabled"], False)
        self.assertFalse(G.gpt_enabled(cfg))
        self.assertFalse(G.gpt_enabled({}))                     # 没写也是关

    def test_disabled_sends_nothing(self):
        g = G.GPT({}, api_key="sk-test", model="", opener=boom)
        self.assertFalse(g.available)
        self.assertIn("停用", g.status)
        with self.assertRaises(G.GPTError):
            g.respond("i", "u")
        self.assertEqual(g.usage["calls"], 0)

    def test_env_overrides_config(self):
        os.environ["USE_GPT"] = "1"
        self.assertTrue(G.GPT({"gpt": {"enabled": False}}, api_key="k").available)
        os.environ["USE_GPT"] = "0"
        self.assertFalse(G.GPT({"gpt": {"enabled": True}}, api_key="k").available)
        os.environ["USE_GPT"] = ""
        self.assertTrue(G.gpt_enabled({"gpt": {"enabled": True}}))

    def test_only_gpt_module_talks_to_openai(self):
        """只有 agent/pipeline/gpt.py 能连 OpenAI，别处都经过它（总开关才管得住）。"""
        hits = []
        for p in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True):
            if "/tests/" in p or "/.cache/" in p:
                continue
            with open(p, encoding="utf-8", errors="replace") as f:
                if "api.openai.com" in f.read():
                    hits.append(os.path.relpath(p, ROOT))
        self.assertEqual(hits, [os.path.join("agent", "pipeline", "gpt.py")])


class TestResponder(EnvMixin, unittest.TestCase):
    def responder(self, gpt=None):
        return llmq.Responder(os.path.join(self.tmp, "state"), "acme", TODAY, gpt=gpt,
                              use_gpt=bool(gpt is not None and gpt.available))

    def test_queue_answer_and_sources(self):
        g = G.GPT({}, api_key="sk-test", opener=boom)            # 有密钥但开关关着：照样排队
        r = self.responder(g).with_key("events", "lilly-events")
        schema = {"type": "object", "additionalProperties": False, "required": ["events"],
                  "properties": {"events": {"type": "array", "items": {"type": "string"}}}}
        with self.assertRaises(llmq.Pending):
            r.respond("找事件", "{}", web_search=True, schema=schema, allowed_domains=["lilly.com"])
        q = read(os.path.join(self.tmp, "state", "acme", "llm", "events.ask.json"))
        self.assertEqual((q["task"], q["web_search"], q["allowed_domains"]), ("lilly-events", True, ["lilly.com"]))
        self.assertIn("sources", q["schema"]["required"])
        self.assertIn("sources", q["instructions"])
        p = os.path.join(self.tmp, "a.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"events": ["x"]}, f)
        self.assertEqual(llmq.main(["--root", self.tmp, "answer", "acme", "events", p]), 1)     # 没填 sources：格式不对
        self.answer("acme", "events", {"events": ["x"], "sources": ["https://investor.lilly.com/a"]})
        out = r.respond("找事件", "{}", web_search=True, schema=schema, allowed_domains=["lilly.com"])
        self.assertEqual((out["data"], out["sources"], out["model"]), ({"events": ["x"]}, ["https://investor.lilly.com/a"], "Claude"))
        self.assertEqual(r.who(), "Claude")
        r.clear("events.")
        self.assertEqual(llmq.list_asks(self.tmp), [])

    def test_refresh_and_supersede(self):
        base = self.responder()
        r = base.with_key("doc-rows-00-aaaa", "pipeline-rows", supersede="doc-rows-00-")
        with self.assertRaises(llmq.Pending):
            r.respond("i", "old text")
        p = os.path.join(self.tmp, "state", "acme", "llm", "doc-rows-00-aaaa.ask.json")
        mtime = os.path.getmtime(p)
        with self.assertRaises(llmq.Pending):
            r.respond("i", "old text")                          # 材料没变：不重写
        self.assertEqual(os.path.getmtime(p), mtime)
        with self.assertRaises(llmq.Pending):
            base.with_key("doc-rows-00-aaaa").respond("i", "new text")       # 同一个 key 材料变了：改写
        self.assertEqual(read(p)["input"], "new text")
        r2 = base.with_key("doc-rows-00-bbbb", "pipeline-rows", supersede="doc-rows-00-")
        with self.assertRaises(llmq.Pending):
            r2.respond("i", "newer text")                       # 这一段文字变了：旧问题删掉
        self.assertEqual(self.asks(), [("acme", "doc-rows-00-bbbb")])

    def test_no_queue_in_backtest(self):
        r = llmq.Responder(os.path.join(self.tmp, "state"), "acme", TODAY, queue=False).with_key("k")
        self.assertFalse(r.available)
        with self.assertRaises(llmq.Pending):
            r.respond("i", "u")
        self.assertEqual(llmq.list_asks(self.tmp), [])


class TestSecQueued(EnvMixin, unittest.TestCase):
    """美股收入构成拆不开（百时美施贵宝）：排队 → Claude 回答 → 照样过数值核对才记下来。"""

    def test_resolve_pending(self):
        from agent.adapters import sec as A
        from agent.tests.test_sec_adapter import load_filing
        from agent.adapters import sec_xbrl as X
        inst, labels, children = load_filing("bmy_10q")
        _, _, pending = X.filing_breakdown(inst, labels, children, "2026-09-30")
        item = [p for p in pending if p["period"] == ("2026-07-01", "2026-09-30")][0]
        state_root = os.path.join(self.tmp, "state")

        def run():
            r = object.__new__(A.Run)
            r.consumed = []
            r.co, r.cid, r.state = {"name_en": "Bristol-Myers Squibb"}, "bmy", state
            r.seg = {"filings": {"a1": {"filed": "2026-10-30", "pending": [item]}}}
            r.ctx = type("C", (), {"llm": lambda self, cid, kind: llmq.Responder(state_root, cid, TODAY)})()
            r.res = type("R", (), {"notes": [], "warnings": []})()
            return r
        state = {}
        r1 = run()
        self.assertFalse(r1.resolve_pending())
        self.assertTrue(any("排队" in w for w in r1.res.warnings), r1.res.warnings)
        (cid, key), = self.asks()
        self.assertEqual(cid, "bmy")
        self.assertTrue(key.startswith("seg-") and key.endswith("-1"))
        self.answer("bmy", key, {"exclude": ["bmy:NotAMember"], "reason": "错的"})       # 第一次答错：带着原因再问一次
        r2 = run()
        self.assertFalse(r2.resolve_pending())
        self.assertEqual([k for _, k in self.asks()], [key[:-1] + "2"])
        good = ["bmy:NetProductSalesMember", "bmy:AllianceAndOtherRevenuesMember", "bmy:AllianceRevenuesMember",
                "bmy:OtherRevenuesMember", "bmy:SalesRevenueGrossMember", "bmy:GrowthBrandsMember", "bmy:LegacyBrandsMember"]
        q2 = read(os.path.join(state_root, "bmy", "llm", key[:-1] + "2.ask.json"))
        self.assertIn("previous_attempt_failed", q2["input"])
        self.answer("bmy", key[:-1] + "2", {"exclude": good, "reason": "去掉合计和其他口径"})
        r3 = run()
        self.assertTrue(r3.resolve_pending())
        self.assertEqual(sorted(state["segment_exclude"][item["family"]]), sorted(good))
        self.assertIn("Claude 判定（已核对）", [t for t, _ in r3.res.notes])
        self.assertTrue(llmq.has_answers(state_root, "bmy", ("seg-",)))
        r3.clear_consumed()  # 正式流程在统一报表和缓存写入成功后执行
        self.assertEqual(llmq.list_asks(self.tmp), [])             # 用完删掉


    def test_unsplittable_family_is_not_asked_again(self):
        """成员不全（去掉哪些都凑不出总收入）：答空数组就定下来，记下这组成员，下次不再排队；申报变了才再问。"""
        from agent.adapters import sec as A
        item = {"period": ("2020-01-01", "2020-12-31"), "family": "product", "total": 492.9, "total_half": 0.05,
                "members": [["us-gaap:ProductMember", "Net product revenues", 361.5], ["alny:ONPATTROMember", "ONPATTRO", 306.1],
                            ["alny:GIVLAARIMember", "GIVLAARI", 55.1], ["alny:OXLUMOMember", "OXLUMO", 0.3]]}
        state_root = os.path.join(self.tmp, "state")

        def run(it):
            r = object.__new__(A.Run)
            r.consumed = []
            r.co, r.cid, r.state = {"name_en": "Alnylam"}, "alny", state
            r.seg = {"filings": {"a1": {"filed": "2023-02-23", "pending": [it]}}}
            r.ctx = type("C", (), {"llm": lambda self, cid, kind: llmq.Responder(state_root, cid, TODAY)})()
            r.res = type("R", (), {"notes": [], "warnings": []})()
            return r
        state = {}
        self.assertFalse(run(item).resolve_pending())
        (_, key), = self.asks()
        self.assertIn("exclude 返回空数组", read(os.path.join(state_root, "alny", "llm", key + ".ask.json"))["instructions"])
        self.answer("alny", key, {"exclude": [], "reason": "没有合作收入，成员不全"})
        r2 = run(item)
        self.assertFalse(r2.resolve_pending())
        self.assertEqual(self.asks(), [])                              # 答“拆不开”：不再问第二次
        self.assertTrue(any("成员不全" in w for w in r2.res.warnings), r2.res.warnings)
        self.assertIn("product", state["segment_unsplit"])
        r2.clear_consumed()
        r3 = run(item)
        self.assertFalse(r3.resolve_pending())
        self.assertEqual((self.asks(), r3.res.warnings), ([], []))     # 第二天：同一组成员不再排队，只记数据说明
        self.assertTrue(any("拆不开" in "".join(x) for _, x in r3.res.notes))
        changed = dict(item, total=600.0)
        self.assertFalse(run(changed).resolve_pending())
        self.assertEqual(len(self.asks()), 1)                          # 申报变了：再问


class TestLillyEventsQueued(EnvMixin, unittest.TestCase):
    """礼来重大事件：检索和第二次核对（读电头）都排队；答案齐了才收，核对规则不变。"""

    def test_find_events(self):
        from agent.pipeline import run as PR
        from agent.pipeline import tasks as T
        from agent.pipeline.datasets import Store
        from agent.tests.test_tasks import CFG, GOOD
        store = Store(os.path.join(ROOT, "agent", "tests", "fixtures", "seed"))
        base = llmq.Responder(os.path.join(self.tmp, "state"), "lly", TODAY, gpt=G.GPT({}, api_key="k", opener=boom), use_gpt=False)
        ev = {"date": "2026-11-12", "type": "获批", "product": "Mounjaro", "title": "FDA 批准 Mounjaro 新适应症",
              "title_en": "FDA approves Mounjaro for a new indication", "url": GOOD}
        report = PR.Report("auto")
        state = {}
        self.assertEqual(PR.run_events(store, CFG, base, report, state, TODAY), 0)
        self.assertNotIn("events_last_run", state)                 # 排队中：不记检索日期，下次再看
        self.assertEqual(self.asks(), [("lly", "events")])
        self.answer("lly", "events", {"events": [ev], "sources": [GOOD]})
        self.assertEqual(PR.run_events(store, CFG, base, report, state, TODAY), 0)
        (_, ck), = self.asks()
        self.assertTrue(ck.startswith("confirm-"))                 # 核对排队，检索的答案留着
        self.answer("lly", ck, {"dateline": "INDIANAPOLIS, Oct. 12, 2026", "headline": ev["title_en"], "sources": [GOOD]})
        n = PR.run_events(store, CFG, base, report, state, TODAY)
        self.assertEqual(n, 0)                                     # 电头日期对不上：不收（规则没变）
        self.assertEqual(state.get("events_last_run"), TODAY.isoformat())
        self.assertEqual(llmq.list_asks(self.tmp), [])
        self.assertTrue(any("日期对不上" in l for _, lines in report.sections for l in lines))
        # 换一次：电头对得上就收
        store2 = Store(os.path.join(ROOT, "agent", "tests", "fixtures", "seed"))
        g = base.with_key("events", "lilly-events")
        with self.assertRaises(llmq.Pending):
            T.find_events(g, store2, CFG, today=TODAY)
        self.answer("lly", "events", {"events": [ev], "sources": [GOOD]})
        with self.assertRaises(llmq.Pending):
            T.find_events(g, store2, CFG, today=TODAY)
        (_, ck), = self.asks()
        self.answer("lly", ck, {"dateline": "INDIANAPOLIS, Nov. 12, 2026 /PRNewswire/", "headline": ev["title_en"], "sources": [GOOD]})
        new, rejected, meta = T.find_events(g, store2, CFG, today=TODAY)
        self.assertEqual([e["url"] for e in new], [GOOD])
        self.assertEqual(meta["model"], "Claude")

    def test_earnings_note_waits_in_state(self):
        from agent.pipeline import run as PR
        from agent.pipeline.datasets import Store
        from agent.tests.test_tasks import TEXT
        store = Store(os.path.join(ROOT, "agent", "tests", "fixtures", "seed"))
        gpt = llmq.Responder(os.path.join(self.tmp, "state"), "lly", TODAY)
        report, state = PR.Report("auto"), {}
        got = {"k8": {"text": TEXT, "filing_date": "2027-02-05", "url": "https://www.sec.gov/x"}}
        PR.earnings_note(store, gpt, report, state, "2026Q4", got)
        self.assertEqual(state["earnings_note_pending"], {"2026Q4": "2027-02-05"})
        self.answer("lly", "earnings-2026Q4", {"notable": False, "product": "", "title": "", "title_en": "", "evidence": []})
        PR.earnings_note(store, gpt, report, state, "2026Q4", got)
        self.assertNotIn("earnings_note_pending", state)
        self.assertEqual(llmq.list_asks(self.tmp), [])


class TestPipelinesQueued(EnvMixin, unittest.TestCase):
    """公司管线整理：每段排队；答案齐了才写原始记录，照样逐行核对原文。"""

    def setUp(self):
        super().setUp()
        from agent.pipelines import run as R
        self.R = R
        self.old = (R.OUT, R.STATE)
        R.OUT, R.STATE = os.path.join(self.tmp, "out"), os.path.join(self.tmp, "state", "pipelines")

    def tearDown(self):
        self.R.OUT, self.R.STATE = self.old
        super().tearDown()

    def test_process_doc_waits_for_answers(self):
        from agent.tests.test_pipelines import LILLY_10K, row
        R = self.R
        doc = {"url": "https://www.sec.gov/x/lly-10k.htm", "date": "2026-02-12", "title": "10-K", "format": "html", "kind": "sec",
               "fetch": lambda: LILLY_10K.encode()}
        src = {"series": "lilly:10k", "type": "sec", "cik": 59478, "forms": ["10-K"]}
        gpt = llmq.Responder(os.path.join(self.tmp, "state"), "pipelines", TODAY, gpt=G.GPT({}, api_key="k", opener=boom), use_gpt=False)
        ctx = {"gpt": gpt, "force": False, "now": "2026-12-12T00:00:00Z", "workers": 1}
        st = {}
        msg = R.process_doc("lilly", src, doc, ctx, st)
        self.assertTrue(msg.startswith("排队"), msg)
        self.assertEqual(st, {})                                    # 没记“处理过”
        self.assertFalse(os.path.exists(os.path.join(R.OUT, "lilly", "10k_2026-02-12.json")))
        asks = self.asks()
        self.assertTrue(asks and all(c == "pipelines/lilly" and k.startswith("10k_2026-02-12-rows-") for c, k in asks), asks)
        self.assertEqual(llmq.pending_in(os.path.join(self.tmp, "state"), "pipelines/lilly"), len(asks))
        self.assertIsNotNone(R.process_doc("lilly", src, doc, ctx, st))     # 再跑一次：问题不重复
        self.assertEqual(self.asks(), asks)
        rows = [row("Orforglipron", "Obesity(1)", "Submitted", "Orforglipron | | Obesity(1) | Submitted", region="U.S.", trial=""),
                row("Madeupumab", "Gout", "Phase 2", "Madeupumab Gout Phase 2", trial="")]           # 编的：原文里没有，要丢掉
        for i, (_, k) in enumerate(asks):
            self.answer("pipelines/lilly", k, {"rows": rows if i == 0 else []})
        msg = R.process_doc("lilly", src, doc, ctx, st)
        self.assertIn("通过核对 1 行", msg)
        rec = read(os.path.join(R.OUT, "lilly", "10k_2026-02-12.json"))
        self.assertEqual([r["asset"] for r in rec["rows"]], ["Orforglipron"])
        self.assertEqual(st["2026-02-12"]["rows"], 1)
        self.assertEqual(llmq.list_asks(self.tmp), [])

    def test_company_file_keys_stay_the_same_across_days(self):
        """公司网站上的文件用抓取当天做日期：问题编号不能带日期（否则答完第二天又重新排队），内容没变不再整理。"""
        from agent.tests.test_pipelines import LILLY_10K, row
        R = self.R
        src = {"series": "lilly:pipeline-pdf", "type": "url", "url": "https://example.com/p.pdf", "format": "html"}

        def doc(day):
            return {"url": src["url"], "date": day, "title": "p.pdf", "format": "html", "kind": "company", "fetch": lambda: LILLY_10K.encode()}
        gpt = llmq.Responder(os.path.join(self.tmp, "state"), "pipelines", TODAY, gpt=G.GPT({}, api_key="k", opener=boom), use_gpt=False)
        ctx = {"gpt": gpt, "force": False, "now": "2026-12-12T00:00:00Z", "workers": 1}
        st = {}
        d = os.path.join(self.tmp, "state", "pipelines", "lilly", "llm")
        os.makedirs(d)
        with open(os.path.join(d, "pipeline-pdf_2026-12-11-rows-00-deadbeef.ask.json"), "w") as f:   # 旧版按日期编号的问题
            json.dump({"key": "pipeline-pdf_2026-12-11-rows-00-deadbeef", "task": "pipeline-rows"}, f)
        self.assertTrue(R.process_doc("lilly", src, doc("2026-12-12"), ctx, st).startswith("排队"))
        asks = self.asks()
        self.assertTrue(asks and all(k.startswith("pipeline-pdf_h") for _, k in asks), asks)   # 旧问题删掉，新编号用内容指纹
        self.assertTrue(R.process_doc("lilly", src, doc("2026-12-13"), ctx, st).startswith("排队"))
        self.assertEqual(self.asks(), asks)                                                   # 第二天：同样的编号
        rows = [row("Orforglipron", "Obesity(1)", "Submitted", "Orforglipron | | Obesity(1) | Submitted", region="U.S.", trial="")]
        for i, (_, k) in enumerate(asks):
            self.answer("pipelines/lilly", k, {"rows": rows if i == 0 else []})
        self.assertIn("通过核对 1 行", R.process_doc("lilly", src, doc("2026-12-14"), ctx, st))    # 前一天答的答案用上了
        self.assertEqual(list(st), ["2026-12-14"])
        self.assertIsNone(R.process_doc("lilly", src, doc("2026-12-15"), ctx, st))            # 内容没变：不再整理、不排队
        self.assertEqual(list(st), ["2026-12-14"])
        self.assertEqual(llmq.list_asks(self.tmp), [])


if __name__ == "__main__":
    unittest.main()
