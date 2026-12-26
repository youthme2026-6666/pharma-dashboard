"""港股、A 股收入构成（agent/adapters/cn_segments.py）：找页、单位、数字、GPT 抄表的核对、跨期 member 键、推算下半年。不访问网络。"""
import unittest

from agent.adapters import cn_segments as SG
from agent.adapters import sec_xbrl as X

# 恒瑞医药 2025 年报“主营业务分产品情况”（单位：元；主营业务 280.13 亿，营业收入 316.29 亿，差额是其他业务收入）
HENGRUI = """(1). 主营业务分行业、分产品、分地区、分销售模式情况
单位：元 币种：人民币
主营业务分产品情况
分产品 营业收入 营业成本 毛利率（%）
肿瘤 16,671,093,834.94 1,086,375,839.14 93.48
代谢和心血管 2,436,392,215.39 641,066,621.70 73.69
免疫和呼吸系统 861,722,595.87 132,569,750.98 84.62
神经科学 4,291,837,529.76 741,131,143.25 82.73
造影剂 2,993,172,992.99 1,234,649,640.64 58.75
其他 759,229,178.73 348,098,104.99 54.15
主营业务分地区情况
国内 26,665,508,213.69 3,675,413,057.17 86.22
国外 1,347,940,133.99 508,478,043.53 62.28"""
HENGRUI_REV = 31629.416193830002

# 信达生物 2025 年度业绩公告（RMB'000）
INNOVENT = """Revenue from contracts with customers:
 Sales of pharmaceutical products 11,895,929 8,227,869
 License fee income 957,301 1,100,236
 R&D service fee income 188,293 93,783
Total revenue from contracts with customers 13,041,523 9,421,888
Revenue by geographical location
2025 2024
RMB'000 RMB'000
The PRC 12,069,480 8,983,416
United States of America ("USA") 380,605 411,594
Europe 571,809 –
Other 19,629 26,878
13,041,523 9,421,888"""
INNOVENT_REV = 13041.523


def item(name, value, en="", zh=""):
    return {"name": name, "value": value, "name_en": en or name, "name_zh": zh or name}


def hengrui_answer():
    return {"breakdowns": [
        {"axis": "product", "unit": "单位：元", "scope": "main_business", "total": "", "page": 58,
         "items": [item("肿瘤", "16,671,093,834.94", "Oncology"), item("代谢和心血管", "2,436,392,215.39", "Metabolic and cardiovascular"),
                   item("免疫和呼吸系统", "861,722,595.87", "Immunology and respiratory"), item("神经科学", "4,291,837,529.76", "Neuroscience"),
                   item("造影剂", "2,993,172,992.99", "Contrast agents"), item("其他", "759,229,178.73", "Others")]},
        {"axis": "geography", "unit": "单位：元", "scope": "main_business", "total": "", "page": 58,
         "items": [item("国内", "26,665,508,213.69", "Domestic"), item("国外", "1,347,940,133.99", "Overseas")]}]}


class TestPieces(unittest.TestCase):
    def test_units_and_numbers(self):
        self.assertEqual(SG.unit_scale("单位：元 币种：人民币"), 1e-6)
        self.assertEqual(SG.unit_scale("RMB'000"), 1e-3)
        self.assertEqual(SG.unit_scale("RMB’000"), 1e-3)
        self.assertEqual(SG.unit_scale("人民币千元"), 1e-3)
        self.assertEqual(SG.unit_scale("单位：万元"), 1e-2)
        self.assertEqual(SG.unit_scale("RMB million"), 1.0)
        self.assertIsNone(SG.unit_scale("%"))
        self.assertEqual(SG.parse_num("16,671,093,834.94"), (16671093834.94, 2))
        self.assertEqual(SG.parse_num("(1,234)"), (-1234.0, 0))
        self.assertEqual(SG.parse_num("–"), (0.0, 0))
        self.assertIsNone(SG.parse_num("12.3%"))

    def test_candidate_pages(self):
        pages = ["封面"] * 3 + ["其他内容 1,234 5,678 9,012 3,456"] + [HENGRUI, "续表 1,234,567.00 2,345,678.00 3,456.00 4,567.00"]
        got = [p for p, _ in SG.candidate_pages(pages)]
        self.assertIn(5, got)          # 收入构成那一页
        self.assertIn(6, got)          # 和它的下一页（表常跨页）
        self.assertNotIn(1, got)

    def test_candidate_pages_tie_prefers_nearby(self):
        # 石药 2025 年报：收入类型表那页和前面董事会报告的一页同分，取挨着附注最高分那页的
        seg = "Revenue and Segment Information segment revenue " * 4 + "1,000 2,000 3,000 4,000"
        hit = "Revenue and Segment Information Sale of goods 1,000 Licence fee income 2,000 3,000 4,000"
        pages = ["封面"] + [hit] + ["正文"] * 10 + [hit, seg, seg, seg] + ["附注"] * 3
        got = [p for p, _ in SG.candidate_pages(pages)]
        self.assertIn(13, got)
        self.assertNotIn(2, got)

    def test_member_keys_stable(self):
        members = {}
        a = SG.member_of(members, "product", "肿瘤", "Oncology")
        b = SG.member_of(members, "product", " 肿 瘤 ", "Cancer")          # 同一原文（空白不算）：沿用
        c = SG.member_of(members, "product", "其他", "Other (not itemized)")
        d = SG.member_of(members, "product", "其它", "Other (not itemized)")   # 不同原文、同一译名：不撞键
        self.assertEqual((a, b), ("Oncology", "Oncology"))
        self.assertNotEqual(c, d)
        self.assertNotIn(X.OTHER_MEMBER, (c, d))
        self.assertEqual(SG.member_of(members, "geography", "The PRC", "China"), "ThePRC")   # 英文原文直接做键


class TestVerify(unittest.TestCase):
    def test_swapped_amounts_still_reconcile_but_fail_row_check(self):
        ans = hengrui_answer()
        a, b = ans["breakdowns"][0]["items"][:2]
        a["value"], b["value"] = b["value"], a["value"]
        got, probs = SG.verify(ans, {58: HENGRUI}, HENGRUI_REV, 0.5e-6)
        self.assertNotIn("product", got)
        self.assertIn("待核", probs[0])
        self.assertEqual(got["geography"]["evidence"][0], {"page": 58, "name": "国内", "value": "26,665,508,213.69"})

    def test_amount_must_be_a_whole_cell_used_once(self):
        page = {10: "药品 A 60 30\n药品 B 40 400\n药品 C 15 5\n药品 D — 3"}
        for items in ([item("药品 A", "30")], [item("药品 B", "4")], [item("药品 C", "—")],
                      [item("药品 A", "60")] * 2):
            self.assertTrue(SG._row_evidence(items, page)[1])
        self.assertIsNone(SG._row_evidence([item("药品 D", "—")], page)[1])

    def test_unit_can_be_on_previous_page_only_if_adjacent(self):
        page = HENGRUI.replace("单位：元", "")
        got, probs = SG.verify(hengrui_answer(), {1: "单位：元", 58: page}, HENGRUI_REV, 0.5e-6)
        self.assertEqual(got, {})
        self.assertIn("待核", probs[0])
        got, probs = SG.verify(hengrui_answer(), {57: "单位：元", 58: page}, HENGRUI_REV, 0.5e-6)
        self.assertEqual(got["product"]["page"], 58)

    def test_a_share_main_business(self):
        got, probs = SG.verify(hengrui_answer(), {58: HENGRUI}, HENGRUI_REV, 0.5e-6)
        self.assertEqual(probs, [])
        p = got["product"]
        self.assertEqual(p["other_kind"], SG.OTHER_BUSINESS)              # 主营业务之外是其他业务收入（11%）
        self.assertAlmostEqual(sum(x[3] for x in p["items"]) + p["other"], HENGRUI_REV, places=4)
        self.assertAlmostEqual(p["items"][0][3], 16671.09383494, places=6)

    def test_hk_total(self):
        ans = {"breakdowns": [
            {"axis": "product", "unit": "RMB'000", "scope": "total", "total": "13,041,523", "page": 32,
             "items": [item("Sales of pharmaceutical products", "11,895,929"), item("License fee income", "957,301"),
                       item("R&D service fee income", "188,293")]},
            {"axis": "geography", "unit": "RMB'000", "scope": "total", "total": "13,041,523", "page": 51,
             "items": [item("The PRC", "12,069,480"), item('United States of America ("USA")', "380,605"), item("Europe", "571,809"),
                       item("Other", "19,629")]}]}
        got, probs = SG.verify(ans, {32: INNOVENT}, INNOVENT_REV, 0.0005)
        self.assertEqual(probs, [])
        self.assertIsNone(got["product"]["other"])
        self.assertEqual(len(got["geography"]["items"]), 4)

    def test_rejections(self):
        def one(**kw):
            b = dict(hengrui_answer()["breakdowns"][0])
            b.update(kw)
            return SG.verify({"breakdowns": [b]}, {58: HENGRUI}, HENGRUI_REV, 0.5e-6)
        base = hengrui_answer()["breakdowns"][0]["items"]
        self.assertIn("原文里没有", one(items=base[:-1] + [item("其他", "759,229,178.74")])[1][0])          # 数字抄错
        self.assertIn("原文里没有", one(items=base[:-1] + [item("罕见病", "759,229,178.73")])[1][0])         # 名称编的
        self.assertIn("认不出", one(unit="单位：%")[1][0])                                                  # 单位
        self.assertIn("对不上", one(scope="total")[1][0])                                                   # 不是主营业务表就要等于营收
        self.assertIn("对不上", one(items=base[:2])[1][0])                                                   # 只抄了两项：覆盖不够
        dup = base + [dict(base[0])]
        self.assertIn("对不上", one(items=dup)[1][0])                                                     # 抄重了：合起来后之和超过营收
        self.assertIn("合计", one(total="28,013,448,347.00")[1][0])                                         # 合计不在原文
        # 把小计也抄进来：之和大于营收，不收
        bad = {"breakdowns": [{"axis": "geography", "unit": "RMB'000", "scope": "total", "total": "", "page": 51,
                               "items": [item("The PRC", "12,069,480"), item("Other", "19,629"), item("Europe", "571,809"),
                                         item('United States of America ("USA")', "380,605"), item("Total", "13,041,523")]}]}
        self.assertIn("对不上", SG.verify(bad, {51: INNOVENT}, INNOVENT_REV, 0.0005)[1][0])
        bad["breakdowns"][0]["items"][-1] = item("Asia", "571,809")
        self.assertIn("原文里没有", SG.verify(bad, {51: INNOVENT}, INNOVENT_REV, 0.0005)[1][0])


class TestNames(unittest.TestCase):
    def test_wrapped_and_composite_names(self):
        page = """单位：元
分产品或服务
体外诊断类产品 6,423,778,809.00 2,601,390,224.00 59.50%
生命信息与支持
类产品
5,479,233,254.00 2,161,173,304.00 60.56%
Segment revenue RMB'000
Bulk products
Vitamin C 1,200 Antibiotics 800
Finished drugs 8,000"""
        ans = {"breakdowns": [{"axis": "product", "unit": "单位：元", "scope": "total", "total": "", "page": 1,
                               "items": [item("体外诊断类产品", "6,423,778,809.00", "IVD"), item("生命信息与支持\n类产品", "5,479,233,254.00", "生命信息")]},
                              {"axis": "segment", "unit": "RMB'000", "scope": "total", "total": "", "page": 1,
                               "items": [item("Finished drugs", "8,000"), item("Bulk products – Vitamin C", "1,200"),
                                         item("Bulk products – Antibiotics", "800")]}]}
        got, probs = SG.verify(ans, {1: page}, 11903.012063, 0.5e-6)
        self.assertEqual(probs[0][:4], "分部 表")            # 分部表之和 10 对不上营收，只有产品表通过
        names = [x[0] for x in got["product"]["items"]]
        self.assertEqual(names, ["体外诊断类产品", "生命信息与支持类产品"])
        self.assertEqual(got["product"]["items"][1][1], "")          # 英文名照抄了中文：不要
        got, probs = SG.verify(ans, {1: page}, 10.0, 0.0005)
        self.assertEqual([x[0] for x in got["segment"]["items"]], ["Finished drugs", "Bulk products – Vitamin C", "Bulk products – Antibiotics"])
        self.assertTrue(SG.member_of({}, "product", "生命信息与支持类产品", "").startswith("M"))     # 没有英文名：指纹键

    def test_best_table_per_axis(self):
        ans = hengrui_answer()
        ans["breakdowns"].insert(0, dict(ans["breakdowns"][0], items=ans["breakdowns"][0]["items"][:3]))   # 先给一张不全的
        got, probs = SG.verify(ans, {58: HENGRUI}, HENGRUI_REV, 0.5e-6)
        self.assertEqual(len(got["product"]["items"]), 6)
        self.assertTrue(probs)                                          # 不全的那张记了原因

    def test_spaced_keywords(self):
        spaced = "主 营 业 务 分 产 品 情 况 1,234 5,678 9,012 3,456"
        self.assertEqual([p for p, _ in SG.candidate_pages(["封面", spaced])][:1], [2])


class TestRows(unittest.TestCase):
    def rec(self, fy, months, end, axes, status="ok"):
        return {"doc": "%s-%s" % (fy, months), "status": "ok", "kind": "report", "fiscal_year": fy, "months": months, "period_end": end,
                "published": end, "url": "https://example.com/%s-%s.pdf" % (fy, months), "title": "t",
                "unit": {"currency": "CNY", "scale": 1e-6}, "values": {"income": {"cur": {"revenue": 100.0}}},
                "segments": {"v": SG.SEG_VERSION, "status": status, "axes": axes}}

    def test_h2_and_other(self):
        members = {}
        a = SG.member_of(members, "product", "肿瘤", "Oncology")
        b = SG.member_of(members, "product", "其他", "Others")
        fy = {"product": {"items": [[a, "肿瘤", "Oncology", "肿瘤", 70.0, 0], [b, "其他", "Others", "其他", 20.0, 0]],
                          "other": 10.0, "other_kind": SG.OTHER_BUSINESS}}
        h1 = {"product": {"items": [[a, "肿瘤", "Oncology", "肿瘤", 30.0, 0], [b, "其他", "Others", "其他", 12.0, 0]],
                          "other": 8.0, "other_kind": SG.OTHER_BUSINESS}}
        recs = {"fy": self.rec("2025", "12", "2025-12-31", fy), "h1": self.rec("2025", "6", "2025-06-30", h1)}
        rows = SG.rows(recs, {"currency": "CNY"}, members)
        got = {(r["fiscal_period"], r["member"]): (r["value"], r["basis"]) for r in rows}
        self.assertEqual(got[("FY", "Oncology")], (70.0, "reported"))
        self.assertEqual(got[("H2", "Oncology")], (40.0, "derived"))
        self.assertEqual(got[("H2", SG.OTHER_BUSINESS)], (2.0, "derived"))
        self.assertEqual({r["name_zh"] for r in rows if r["member"] == SG.OTHER_BUSINESS}, {"其他业务收入"})
        self.assertEqual({r["months"] for r in rows if r["fiscal_period"] == "H2"}, {6})
        # 上半年成员不同：不推算下半年
        recs["h1"]["segments"]["axes"]["product"]["items"].pop()
        self.assertFalse([r for r in SG.rows(recs, {"currency": "CNY"}, members) if r["fiscal_period"] == "H2"])

    def test_quote_styles_share_one_member(self):
        # 信达 2024 年报写 United States of America ("USA")，中报和以前的年报写弯引号 (“USA”)：同一个成员
        members = {}
        a = SG.member_of(members, "geography", 'United States of America (“USA”)', "United States of America USA")
        b = SG.member_of(members, "geography", 'United States of America ("USA")', "United States of America")
        self.assertEqual(a, b)
        self.assertEqual(len(members["geography"]), 1)

    def test_old_duplicate_keys_are_merged_in_rows(self):
        # 修好之前已经存下了两个键（直引号那个被编成 ...USA2）：记录里的旧键照样合成一个，下半年照样推得出
        members = {"geography": {
            'unitedstatesofamerica("usa")': {"id": "UnitedStatesOfAmericaUSA2", "en": "United States of America", "zh": ""},
            "unitedstatesofamerica(“usa”)": {"id": "UnitedStatesOfAmericaUSA", "en": "United States of America USA", "zh": ""},
            "theprc": {"id": "ThePRC", "en": "The PRC", "zh": ""}}}
        self.assertEqual(SG.member_of(members, "geography", 'United States of America ("USA")', "x"), "UnitedStatesOfAmericaUSA")
        fy = {"geography": {"items": [["ThePRC", "The PRC", "The PRC", "", 80.0, 0],
                                      ["UnitedStatesOfAmericaUSA2", 'United States of America ("USA")', "", "", 20.0, 0]]}}
        h1 = {"geography": {"items": [["ThePRC", "The PRC", "The PRC", "", 35.0, 0],
                                      ["UnitedStatesOfAmericaUSA", "United States of America (“USA”)", "", "", 5.0, 0]]}}
        recs = {"fy": self.rec("2024", "12", "2024-12-31", fy), "h1": self.rec("2024", "6", "2024-06-30", h1)}
        got = {(r["fiscal_period"], r["member"]): (r["value"], r["name_en"]) for r in SG.rows(recs, {"currency": "CNY"}, members)}
        self.assertEqual(got[("FY", "UnitedStatesOfAmericaUSA")], (20.0, "United States of America USA"))
        self.assertEqual(got[("H2", "UnitedStatesOfAmericaUSA")][0], 15.0)
        self.assertNotIn(("FY", "UnitedStatesOfAmericaUSA2"), got)


def dump(obj, path):
    import json
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


class FakeCtx:
    def __init__(self, root, gpt=None):
        import datetime
        self.root, self.gpt, self.today = root, gpt, datetime.date(2026, 12, 11)

    def state_dir(self, cid):
        import os
        return os.path.join(self.root, "state", cid)

    def gpt_ok(self, kind="events"):
        return self.gpt is not None and self.gpt.available


class TestQueue(unittest.TestCase):
    """GPT 不能用：排队 → Claude 会话按格式回答 → 下次运行照样核对后写入；GPT 能用时直接问 GPT。"""

    def setUp(self):
        import tempfile
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def records(self):
        return {"2025-FY": {"doc": "2025-FY", "status": "ok", "kind": "report", "fiscal_year": "2025", "months": 12,
                            "period_end": "2025-12-31", "published": "2026-03-30", "url": "https://example.com/a.pdf", "title": "2025 年报",
                            "unit": {"currency": "CNY", "scale": 1e-6}, "values": {"income": {"cur": {"revenue": HENGRUI_REV}}}}}

    def run_update(self, ctx, recs, res):
        saved = []
        SG.update({"id": "hengrui", "name_zh": "恒瑞医药"}, ctx, None, recs, {}, res, saved.append,
                  lambda http, url: ["封面", HENGRUI.replace("行", "\u2f8f")])      # 康熙部首“⾏”：NFKC 后才找得到页
        return saved

    def test_queue_then_answer(self):
        import json
        import os
        from agent.adapters.base import Result
        from agent.core import llmq
        ctx, recs, res = FakeCtx(self.root), self.records(), Result("hengrui")
        self.assertEqual(self.run_update(ctx, recs, res), [])                       # 没有 GPT：不写记录，只排队
        self.assertTrue(any("排队" in w for w in res.warnings), res.warnings)
        asks = llmq.list_asks(self.root)
        self.assertEqual([(a[0], a[1], a[4]) for a in asks], [("hengrui", "segments-2025-FY", False)])
        with open(os.path.join(self.root, "state", "hengrui", "llm", "segments-2025-FY.ask.json")) as f:
            q = json.load(f)
        self.assertIn("主营业务分产品情况", q["input"])
        # Claude 回答：格式不对不保存
        bad = os.path.join(self.root, "bad.json")
        dump({"breakdowns": [{"axis": "product"}]}, bad)
        self.assertEqual(llmq.main(["--root", self.root, "answer", "hengrui", "segments-2025-FY", bad]), 1)
        good = os.path.join(self.root, "good.json")
        dump(hengrui_answer(), good)
        self.assertEqual(llmq.main(["--root", self.root, "answer", "hengrui", "segments-2025-FY", good, "--by", "Claude Sonnet 5.5"]), 0)
        saved = self.run_update(ctx, recs, Result("hengrui"))
        sg = saved[0]["segments"]
        self.assertEqual((sg["status"], sg["by"], sorted(sg["axes"])), ("ok", "Claude Sonnet 5.5", ["geography", "product"]))
        self.assertEqual(llmq.list_asks(self.root), [])                              # 用完删掉
        self.assertEqual(self.run_update(ctx, recs, Result("hengrui")), [])          # 拆好了：不再问

    def test_redo_missing_product_once_and_keep_old_axes(self):
        import os
        from agent.adapters.base import Result
        from agent.core import llmq
        ctx, recs = FakeCtx(self.root), self.records()
        geo = {"items": [["China", "中国", "China", "中国", HENGRUI_REV, 0.5]], "other": None, "page": 2}    # 以前核对过的地区
        recs["2025-FY"]["segments"] = {"v": 2, "status": "ok", "axes": {"geography": geo}}
        recs["2024-H1"] = dict(recs["2025-FY"], doc="2024-H1", fiscal_year="2024", months=6, period_end="2024-06-30",
                               segments={"v": 2, "status": "ok", "axes": {"product": [], "geography": geo}})
        self.assertEqual(self.run_update(ctx, recs, Result("hengrui")), [])         # 排队，原记录不动
        self.assertEqual([a[1] for a in llmq.list_asks(self.root)], ["segments-2025-FY"])
        ans = hengrui_answer()
        ans["breakdowns"] = [b for b in ans["breakdowns"] if b["axis"] == "product"]
        p = os.path.join(self.root, "p.json")
        dump(ans, p)
        llmq.main(["--root", self.root, "answer", "hengrui", "segments-2025-FY", p])
        sg = self.run_update(ctx, recs, Result("hengrui"))[0]["segments"]
        self.assertEqual((sg["status"], sg["v"], sorted(sg["axes"])), ("ok", SG.SEG_VERSION, ["geography", "product"]))
        self.assertEqual(sg["axes"]["geography"], geo)
        recs["2025-FY"]["segments"] = sg
        self.assertEqual(self.run_update(ctx, recs, Result("hengrui")), [])          # 只再拆一次

    def test_wrong_answer_is_rejected(self):
        import json
        import os
        from agent.adapters.base import Result
        from agent.core import llmq
        ctx, recs = FakeCtx(self.root), self.records()
        self.run_update(ctx, recs, Result("hengrui"))
        ans = hengrui_answer()
        ans["breakdowns"][0]["items"][0]["value"] = "17,671,093,834.94"            # 抄错一个数
        ans["breakdowns"].pop()
        p = os.path.join(self.root, "a.json")
        dump(ans, p)
        llmq.main(["--root", self.root, "answer", "hengrui", "segments-2025-FY", p])
        sg = self.run_update(ctx, recs, Result("hengrui"))[0]["segments"]
        self.assertEqual(sg["status"], "none")
        self.assertIn("原文里没有", sg["problems"][0])

    def test_gpt_when_available(self):
        from agent.adapters.base import Result
        from agent.core import llmq

        class G:
            available, calls = True, 0

            def respond(self, *a, **kw):
                G.calls += 1
                return {"data": hengrui_answer()}
        ctx, recs = FakeCtx(self.root, G()), self.records()
        sg = self.run_update(ctx, recs, Result("hengrui"))[0]["segments"]
        self.assertEqual((sg["status"], sg["by"], G.calls), ("ok", "GPT", 1))
        self.assertEqual(llmq.list_asks(self.root), [])

    def test_backtest_does_not_queue(self):
        from agent.core import llmq
        ctx = FakeCtx(self.root)
        ctx.llm_queue = False
        with self.assertRaises(llmq.Pending):
            llmq.ask(ctx, "x", "k", "t", "i", "{}", {"type": "object"})
        self.assertEqual(llmq.list_asks(self.root), [])

    def test_schema_check(self):
        from agent.core import llmq
        self.assertEqual(llmq.check_schema(hengrui_answer(), SG.SCHEMA), [])
        errs = llmq.check_schema({"breakdowns": [{"axis": "x", "unit": 1}]}, SG.SCHEMA)
        self.assertTrue(any("axis" in e for e in errs) and any("unit" in e for e in errs) and any("缺少" in e for e in errs))


class TestQuota(unittest.TestCase):
    def test_exhausted_credits_stop_calls(self):
        """OpenAI 额度用完（429 credit_balance_exhausted）：不重试，之后这次运行不再调用。"""
        import io
        import urllib.error
        from agent.pipeline import gpt as G
        calls = []

        def opener(req, timeout=None):
            calls.append(req.full_url)
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {},
                                         io.BytesIO(b'{"error": {"code": "credit_balance_exhausted"}}'))
        g = G.GPT(api_key="k", model="m", opener=opener, enabled=True)
        with self.assertRaises(G.GPTError) as e:
            g.respond("x", "y")
        self.assertIn("额度用完", str(e.exception))
        self.assertEqual((len(calls), g.available), (1, False))
        with self.assertRaises(G.GPTError):
            g.respond("x", "y")
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
