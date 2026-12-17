"""逐页检查（master/page_audit）：每项阻断的检查对坏例子报出来、对正常页面不报；有 Chrome 时再真的打开一页。"""
import contextlib
import datetime as dt
import io
import json
import tempfile
import unittest
from pathlib import Path

from master.page_audit import checks, render
from master.page_audit.__main__ import main as audit_main

TODAY = dt.date(2026, 12, 16)


def good():
    """一页正常的公司页取出来的样子（按 probe.js 的格式，文字取自礼来页面）。"""
    return {
        "conds": ["总有", "有营收", "有收入构成", "有产品收入", "有外购在研", "季度报告", "美股季报", "药企"],
        "products": [{"name": "Mounjaro", "kinds": ["product"]}],
        "err": None, "jsErrors": [],
        "blocks": [
            {"id": "kpis", "text": "营收 Revenue\n244.0\n亿美元\n同比 +38.6%\n净利润 Net income\n64.5\n亿美元\n同比 +15.6%"},
            {"id": "flow", "text": "营收去向 Where revenue goes\n说明\n营业成本 Cost of sales\n39.3 亿\n16.1%\n研发 R&D\n42.5 亿\n17.4%\n"
                                   "销售及管理 SG&A\n31.3 亿\n12.8%\n外购在研项目 Acquired IPR&D\n41.8 亿\n17.1%\n"
                                   "减值与重组 Impairment\n3.03 亿\n1.2%\n所得税 Income taxes\n19.6 亿\n8.0%\n"
                                   "其他净支出 Other expense, net\n2.02 亿\n0.8%\n净利润 Net income\n64.5 亿\n26.4%\n脚注"},
            {"id": "statement", "text": "利润表趋势\n净利润 Net income\n64.5\n亿美元"},
            {"id": "funds", "text": "现金与资金\n现金跑道 Cash runway\n10 年以上\n从报表日算起，到 2036-09"},
            {"id": "market", "text": "股价与估值\n市值 8,000 亿美元 · 企业价值 8,300 亿美元 · 10-Q / 10-K 的股本"},
            {"id": "events", "text": "关键事件\n2026-10-15\n证券申报 · 424B5、8-K 共 3 份\n融资 公司层面 发行证券（股票或债券）"},
        ],
        "sections": [{"id": s, "shown": True, "title": "板块", "titleShown": True, "cards": ["x"]} for s in checks.SECTION_ORDER],
        "periodbar": {"pos": "sticky", "text": "查看期间"},
        "selects": ["ly-year:年份", "mix:全部科目"],
        "kpis": [], "dash": ["kpi-net:kpidelta.net_income_yoy"],
    }


def hits(page, name):
    return [h for c, h in checks.run({"x": page}, TODAY)[name]["hits"]]


def with_block(page, block_id, text):
    page["blocks"] = [b for b in page["blocks"] if b["id"] != block_id] + [{"id": block_id, "text": text}]
    return page


class GoodPage(unittest.TestCase):
    def test_no_blocking_hits(self):
        res = checks.run({"x": good()}, TODAY)
        self.assertEqual({n: r["hits"] for n, r in res.items() if r["block"] and r["hits"]}, {})

    def test_check_names_unique(self):
        names = [c["name"] for c in checks.CHECKS]
        self.assertEqual(len(names), len(set(names)))
        self.assertGreaterEqual(len(names), 30)


class BlockingChecks(unittest.TestCase):
    def test_probe_failed(self):
        self.assertTrue(hits({"probe_failed": "没画完"}, "页面没画完（取不到检查结果）"))

    def test_script_error(self):
        p = good()
        p["jsErrors"] = ["TypeError: x is undefined"]
        self.assertTrue(hits(p, "页面脚本报错"))

    def test_flow_not_summing(self):
        p = good()
        p = with_block(p, "flow", B_flow_without_tax())
        self.assertTrue(hits(p, "营收去向各项加起来不等于营收"))

    def test_flow_inflow_counts(self):
        # “＋”开头的是流入（其他净收益、税项收益），从去向里减掉之后应等于营收
        p = with_block(good(), "flow", "营收去向\n营业成本 Cost\n50.0 亿\n50.0%\n净利润 Net income\n60.0 亿\n60.0%\n＋ 其他净收益 Other income\n10.0 亿\n10.0%")
        p = with_block(p, "kpis", "营收 Revenue\n100.0\n亿美元")
        self.assertEqual(hits(p, "营收去向各项加起来不等于营收"), [])
        self.assertEqual(hits(p, "营收去向里净利润大于营收，也没有流入项"), [])

    def test_same_number_two_precisions(self):
        p = with_block(good(), "statement", "利润表趋势\n净利润 Net income\n64.50\n亿美元")
        self.assertEqual(hits(p, "同一个数两处位数不同（核心指标与利润表）"), ["64.5 / 64.50"])

    def test_raw_decimal(self):
        p = with_block(good(), "cashflow", "现金流量\n经营活动 2236.4123")
        self.assertTrue(hits(p, "原始小数（4 位以上）"))
        # 关键事件里的编号、日期不算
        self.assertEqual(hits(with_block(good(), "events", "NCT0123.45678"), "原始小数（4 位以上）"), [])

    def test_runway_cap(self):
        p = with_block(good(), "funds", "现金跑道 Cash runway\n405 年\n从报表日算起，到 2431-06")
        self.assertEqual(hits(p, "现金跑道终点超出封顶（应写“10 年以上”）"), ["2431-06"])

    def test_kpi_dash(self):
        p = good()
        p["dash"] = ["kpi-eps:kpinum.eps", "kpi-op:kpinum.acquired_iprd_yi", "kpi-net:kpidelta.net_income_yoy", "cashflow:cfnum.fcf_margin"]
        self.assertEqual(hits(p, "核心指标主数是“—”"), ["kpi-eps:kpinum.eps", "kpi-op:kpinum.acquired_iprd_yi"])

    def test_xbrl_name(self):
        p = with_block(good(), "balance", "现金 取自 CashAndCashEquivalentsAtCarryingValue")
        self.assertTrue(hits(p, "读者看到 XBRL 科目名"))

    def test_us_note_on_non_us_company(self):
        p = good()
        p["conds"] = ["总有", "港股", "半年报告", "药企"]
        self.assertEqual(hits(p, "不交 10-Q / 10-K 的公司写了美股季报说明"), ["market"])

    def test_half_year_wording(self):
        p = good()
        p["conds"] = ["总有", "港股", "半年报告", "药企"]
        p = with_block(p, "funds", "月消耗按近四季平均，从今天起")
        self.assertEqual(hits(p, "半年报公司用了季度说法"), ["现金与资金：按近四季平均"])

    def test_iprd_without_iprd(self):
        p = good()
        p["conds"] = ["总有", "季度报告", "美股季报", "器械"]
        p = with_block(p, "kpis", "营业利润率 Operating margin\n20.0%\n· 外购在研 — 亿美元")
        self.assertIn("核心指标：外购在研", hits(p, "没有外购在研的公司写了外购在研"))

    def test_drug_word_on_device_company(self):
        p = good()
        p["conds"] = ["总有", "器械"]
        p = with_block(p, "heat", "产品热力图\n35 个披露项目 · 0 项已核对药名")
        self.assertEqual(hits(p, "非药企写了“药名”"), ["heat"])

    def test_non_product_in_product_section(self):
        p = good()
        p["products"] += [{"name": "差额", "kinds": ["residual"]}, {"name": "肿瘤", "kinds": ["line"]},
                          {"name": "Humalog", "kinds": ["product", "residual"]}]
        self.assertEqual(hits(p, "产品板块里出现非产品"), ["差额（residual）", "肿瘤（line）"])

    def test_section_order_and_empty(self):
        p = good()
        p["sections"] = list(reversed(p["sections"]))
        p["sections"][0]["cards"] = []
        self.assertTrue(hits(p, "板块顺序不对"))
        self.assertEqual(hits(p, "空板块还显示着"), ["sec-events"])

    def test_empty_chart_box(self):
        p = good()
        self.assertEqual(hits(p, "图框是空的（看得见、但什么都没画）"), [])
        p["emptyCharts"] = ["market:pxchart"]
        self.assertEqual(hits(p, "图框是空的（看得见、但什么都没画）"), ["market:pxchart"])

    def test_mixed_minus_signs(self):
        name = "同一模块负号两种写法（- 和 −）"
        self.assertEqual(hits(good(), name), [])
        ok = with_block(good(), "cashflow", "现金流量\n资本开支\n-6.67\n扣除股东回报后\n-32.5\n可用资金 − 有息负债 2.0\n同比 -7.3%")
        self.assertEqual(hits(ok, name), [])
        bad = with_block(good(), "cashflow", "现金流量\n资本开支\n−6.67\n扣除股东回报后\n-32.5")
        self.assertEqual(len(hits(bad, name)), 1)

    def test_missing_price_chart_reported(self):
        p = good()
        p["priceChart"] = True
        self.assertEqual(hits(p, "股价与估值没有股价走势（行情日线没取到）"), [])
        p["priceChart"] = False
        self.assertEqual(hits(p, "股价与估值没有股价走势（行情日线没取到）"), ["market"])

    def test_module_period_select(self):
        p = good()
        p["selects"].append("tree:版图期间")
        self.assertTrue(hits(p, "模块自己的期间下拉还在（全页只有一个期间）"))

    def test_filing_codes_in_event_titles(self):
        p = with_block(good(), "events", "关键事件\n2026-10-15\n证券申报\n8-K Item 8.01 其他事项")
        self.assertTrue(hits(p, "关键事件标题是证券申报编号"))

    def test_currency_mix(self):
        p = with_block(good(), "market", "市值 8,000 亿美元 · 企业价值 50,000 亿日元")
        self.assertEqual(hits(p, "股价与估值币种混用"), ["日元、美元"])


def B_flow_without_tax():
    return ("营收去向\n营业成本 Cost of sales\n39.3 亿\n16.1%\n研发 R&D\n42.5 亿\n17.4%\n净利润 Net income\n64.5 亿\n26.4%")


class ParseDump(unittest.TestCase):
    def test_reads_audit_script(self):
        dom = '<html><body><script type="application/json" id="__audit">{"a":"x &lt; y &amp; z"}</script></body></html>'
        self.assertEqual(render.parse_dump(dom), {"a": "x < y & z"})

    def test_missing(self):
        self.assertIsNone(render.parse_dump("<html></html>"))
        self.assertIsNone(render.parse_dump(None))


@unittest.skipUnless(render.find_chrome(), "没有 Chrome")
class RealChrome(unittest.TestCase):
    """真的用无界面 Chrome 打开一个小网站：注入、取文字、写 audit/ 都走一遍。"""

    def test_render_and_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            (site / "c" / "demo").mkdir(parents=True)
            (site / "master").mkdir()
            (site / "master" / "companies.json").write_text('[{"id": "demo"}]', encoding="utf-8")
            (site / "c" / "demo" / "index.html").write_text(
                '<!doctype html><html><head><meta charset="utf-8"><meta name="ly-conditions" content="总有 药企"></head><body>'
                '<main><section class="ly-section" id="sec-revenue"><h2 class="ly-section-title">公司营收 Revenue</h2>'
                '<article class="ly-card" id="trend">收入趋势 <span data-draw="num">12.3456789</span></article></section></main>'
                '<script>window.__DASH_DATA__={product_revenue:[]};</script></body></html>', encoding="utf-8")
            pages = render.render(site, ["demo"], workers=1, budget_ms=5000, timeout=90)
            d = pages["demo"]
            self.assertNotIn("probe_failed", d)
            self.assertEqual(d["conds"], ["总有", "药企"])
            self.assertIn("收入趋势", next(b["text"] for b in d["blocks"] if b["id"] == "trend"))
            # 原始小数是阻断项：退出码 1，audit/ 里有汇总
            report = site / "report.md"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(audit_main([str(site), "--workers", "1", "--append-report", str(report)]), 1)
            self.assertIn("原始小数", report.read_text(encoding="utf-8"))
            summary = json.loads((site / "audit" / "summary.json").read_text(encoding="utf-8"))
            self.assertIn("原始小数（4 位以上）", summary["blocking"])
            self.assertFalse((site / "c" / "demo" / "__audit.html").exists())


if __name__ == "__main__":
    unittest.main()
