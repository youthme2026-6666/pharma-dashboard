"""外国发行人（20-F/6-K）适配器：节奏判断、推算期间、IFRS 的两条恒等关系、币种、补申报。不访问网络。"""
import os
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agent.adapters import sec_facts as F  # noqa: E402
from agent.adapters import sec_foreign as G  # noqa: E402
from agent.core import schema as S  # noqa: E402

M = 1e6


def fact(start, end, val, form, accn, filed):
    f = {"end": end, "val": val, "form": form, "accn": accn, "filed": filed, "fy": int(end[:4]), "fp": "FY"}
    if start:
        f["start"] = start
    return f


def companyfacts(tags, cur="EUR", tax="ifrs-full"):
    """tags: {科目: [(start, end, 值, 申报类型, 申报编号, 申报日期)]}；每股收益科目自动用 “币种/shares”。"""
    g = {}
    for tag, rows in tags.items():
        unit = cur + "/shares" if "EarningsLossPerShare" in tag else ("USD" if tag == "OddCurrency" else cur)
        g[tag] = {"label": tag, "units": {unit: [fact(*r) for r in rows]}}
    return {"cik": 1, "entityName": "Test SE", "facts": {tax: g}}


A20 = ("20-F", "a-fy24", "2025-03-01")
A20_25 = ("20-F", "a-fy25", "2026-03-01")
K24 = ("6-K", "k-h124", "2024-07-30")
K25 = ("6-K", "k-h125", "2025-07-30")


def half_year_company():
    """半年节奏；营收分列产品销售净额和其他收入（毛利按两者之和）；没有少数股东。"""
    def inc(h124, fy24, h125, fy25):
        return [("2024-01-01", "2024-06-30", h124 * M) + K24, ("2024-01-01", "2024-12-31", fy24 * M) + A20,
                ("2024-01-01", "2024-06-30", h124 * M) + K25, ("2024-01-01", "2024-12-31", fy24 * M) + A20_25,
                ("2025-01-01", "2025-06-30", h125 * M) + K25, ("2025-01-01", "2025-12-31", fy25 * M) + A20_25]
    tags = {
        "RevenueFromSaleOfGoods": inc(1000, 2100, 1100, 2300),
        "OtherRevenue": inc(50, 100, 60, 120),
        "CostOfSales": inc(300, 640, 320, 700),
        "GrossProfit": inc(750, 1560, 840, 1720),
        "ProfitLossBeforeTax": inc(400, 820, 450, 900),
        "IncomeTaxExpenseContinuingOperations": inc(80, 160, 90, 180),
        "ProfitLoss": inc(320, 660, 360, 720),
        "CashFlowsFromUsedInOperatingActivities": inc(200, 500, 250, 560),
        "DilutedEarningsLossPerShare": [("2025-01-01", "2025-06-30", 1.5) + K25, ("2025-01-01", "2025-12-31", 3.1) + A20_25],
        "OddCurrency": [("2025-01-01", "2025-06-30", 9 * M) + K25],
    }
    bal = {"Assets": (5000, 5200, 5400), "Liabilities": (2000, 2100, 2200), "Equity": (3000, 3100, 3200)}
    for tag, (a, b, c) in bal.items():
        tags[tag] = [(None, "2024-12-31", a * M) + A20, (None, "2025-06-30", b * M) + K25, (None, "2025-12-31", c * M) + A20_25,
                     (None, "2024-12-31", a * M) + A20_25]
    return companyfacts(tags)


class HalfYear(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cf = half_year_company()
        cls.facts = G.Facts(cf, G.taxonomy_of(cf), "EUR")
        cls.built = G.build_statements(cls.facts, 2024)
        cls.rows, _ = F.split_tol(cls.built.rows)
        cls.inc = {(r["fiscal_year"], r["fiscal_period"]): r for r in cls.rows["income"]}

    def test_cadence_and_periods(self):
        self.assertEqual(self.built.cadence, "h")
        self.assertEqual(sorted(self.inc), [("2024", "FY"), ("2024", "H1"), ("2024", "H2"), ("2025", "FY"), ("2025", "H1"), ("2025", "H2")])
        self.assertEqual(self.inc[("2025", "H2")]["basis"], "derived")
        self.assertEqual(self.inc[("2025", "H2")]["period_start"], "2025-07-01")

    def test_other_revenue_makes_gross_profit_add_up(self):
        r = self.inc[("2025", "H1")]
        self.assertEqual(r["revenue"], 1160.0)        # 1100 销售净额 + 60 其他收入
        self.assertEqual(r["gross_profit"], 840.0)
        self.assertEqual(self.inc[("2025", "H2")]["revenue"], 2420.0 - 1160.0)
        self.assertTrue(any("总收入" in n for n in self.built.notes))

    def test_parent_equals_net_without_nci(self):
        self.assertEqual(self.inc[("2025", "FY")]["net_income_parent"], 720.0)

    def test_eps_only_on_reported_periods(self):
        self.assertEqual(self.inc[("2025", "H1")]["eps_diluted"], 1.5)
        self.assertIsNone(self.inc[("2025", "H2")]["eps_diluted"])

    def test_unified_checks_pass(self):
        self.assertEqual(self.built.errors, [])
        for name in ("income", "balance", "cashflow"):
            self.assertEqual(S.problems(name, self.rows[name]), [], name)

    def test_balance_labels_and_cashflow(self):
        bal = {r["period_end"]: r["fiscal_period"] for r in self.rows["balance"]}
        self.assertEqual(bal, {"2024-12-31": "FY", "2025-06-30": "H1", "2025-12-31": "FY"})
        cf = {(r["fiscal_year"], r["fiscal_period"]): r["cfo"] for r in self.rows["cashflow"]}
        self.assertEqual(cf[("2025", "H2")], 310.0)

    def test_only_reporting_currency(self):
        self.assertNotIn("OddCurrency", self.facts.by_tag)
        self.assertIn("USD", self.facts.other_units)

    def test_annual_only_is_held_back(self):
        cf = companyfacts({"Revenue": [("2024-01-01", "2024-12-31", 10 * M) + A20, ("2025-01-01", "2025-12-31", 12 * M) + A20_25],
                           "ProfitLoss": [("2024-01-01", "2024-12-31", 1 * M) + A20, ("2025-01-01", "2025-12-31", 2 * M) + A20_25]})
        b = G.build_statements(G.Facts(cf, "ifrs-full", "EUR"), 2024)
        self.assertEqual(b.cadence, "y")
        self.assertTrue(G.needs_interim(b))

    def test_segments_retry_preserves_previous_data_and_waits_for_apply(self):
        from agent.adapters import sec
        from agent.adapters.base import Context, Result
        from agent.core.run import apply
        from agent.core.store import UnifiedStore
        co = dict(id="test", currency="EUR", source="sec", name_en="Test SE", name_zh="测试")
        prior = dict(fiscal_year="2025", fiscal_period="FY", period_end="2025-12-31", months=12,
                     axis="product", member="Example", name_en="Example", value=2420, currency="EUR",
                     unit="millions", basis="reported", source="SEC 20-F a-fy25")
        with tempfile.TemporaryDirectory() as tmp:
            ctx = Context(tmp, {})
            store = UnifiedStore(ctx.data_dir("test"))
            store.upsert("segments", [prior])
            store.save()
            client = Mock()
            client.json.return_value = half_year_company()

            def build():
                res = Result("test")
                reader = sec.Run(co, ctx, client, res)
                reader.subs, reader.info = {}, {"cik": "1", "name": "Test SE"}
                res.rows = G.build(reader, 2024, res, code_hash="changed")
                res.replace = True
                return res

            with patch.object(G, "foreign_segments", side_effect=RuntimeError("暂时不可用")):
                res = build()
            self.assertEqual(ctx.load_state("test"), {})
            self.assertTrue(res.ok)
            self.assertEqual(res.rows["segments"], store.rows["segments"])
            apply(co, res, ctx)
            self.assertTrue(ctx.load_state("test")["retry_segments"])
            with patch.object(G, "foreign_segments", return_value=([prior], [])) as get_segments:
                good = build()
                self.assertTrue(good.rows)
                apply(co, good, ctx)
                self.assertNotIn("retry_segments", ctx.load_state("test"))
                self.assertIsNone(build().rows)
                get_segments.assert_called_once()
                # 申报不变时也要消费新到的 20-F 分组答案。
                ctx.save_state("test", {"data": {}}, "llm/labels-0.answer.json")
                self.assertTrue(build().rows)
                self.assertEqual(get_segments.call_count, 2)


class Quarterly(unittest.TestCase):
    def test_quarters_derived_from_year_to_date(self):
        q = ("6-K", "k-q1", "2025-05-10")
        h = ("6-K", "k-h1", "2025-08-10")
        n = ("6-K", "k-9m", "2025-11-10")
        a = ("20-F", "a-fy25", "2026-03-01")
        q24 = ("6-K", "k-q124", "2024-05-10")
        rev = [("2025-01-01", "2025-03-31", 100 * M) + q, ("2025-01-01", "2025-06-30", 220 * M) + h,
               ("2025-04-01", "2025-06-30", 120 * M) + h, ("2025-01-01", "2025-09-30", 350 * M) + n,
               ("2025-01-01", "2025-12-31", 500 * M) + a, ("2024-01-01", "2024-03-31", 90 * M) + q24]
        cf = companyfacts({"Revenue": rev, "ProfitLoss": [r[:2] + (r[2] / 10,) + r[3:] for r in rev]}, cur="USD")
        b = G.build_statements(G.Facts(cf, "ifrs-full", "USD"), 2025)
        self.assertEqual(b.cadence, "q")
        rows, _ = F.split_tol(b.rows)
        inc = {r["fiscal_period"]: (r["revenue"], r["basis"]) for r in rows["income"] if r["fiscal_year"] == "2025"}
        self.assertEqual(inc, {"Q1": (100.0, "reported"), "Q2": (120.0, "reported"), "Q3": (130.0, "derived"),
                               "Q4": (150.0, "derived"), "FY": (500.0, "reported")})
        self.assertEqual(b.warns, [])


class MissingFilings(unittest.TestCase):
    def test_xbrl_filings_not_in_companyfacts(self):
        cf = half_year_company()
        facts = G.Facts(cf, "ifrs-full", "EUR")
        subs = {"filings": {"recent": {
            "form": ["6-K", "6-K", "20-F", "8-K"], "accessionNumber": ["k-h126", "k-news", "a-fy25", "x"],
            "filingDate": ["2026-07-30", "2026-05-01", "2026-03-01", "2026-01-01"], "reportDate": ["2026-06-30", "", "2025-12-31", ""],
            "isXBRL": [1, 0, 1, 1], "isInlineXBRL": [1, 0, 1, 1]}}}
        miss = G.missing_filings(subs, facts, "2023-12-31")
        self.assertEqual([m["accn"] for m in miss], ["k-h126"])
        n = G.add_instance(facts, miss[0], [("Revenue", "2026-01-01", "2026-06-30", 5e8, "EUR"),
                                            ("Revenue", "2026-01-01", "2026-06-30", 6e8, "USD")])
        self.assertEqual(n, 1)
        self.assertEqual(facts.filings["k-h126"]["form"], "6-K")


if __name__ == "__main__":
    unittest.main()


class Releases(unittest.TestCase):
    """业绩公告（6-K 附的 HTML）→ 报表文字：三种表头写法。样本是按葛兰素史克、BioNTech、诺和诺德的公告格式缩写的。"""

    GSK = """<p>Income statement</p><table>
      <tr><td></td><td>Q3 2026 £m</td><td>Q3 2025 £m</td><td>9 months 2026 £m</td><td>9 months 2025 £m</td></tr>
      <tr><td>TURNOVER</td><td>8,887</td><td>8,547</td><td>24,925</td><td>24,049</td></tr>
      <tr><td>Cost of sales</td><td>(2,390)</td><td>(2,258)</td><td>(6,531)</td><td>(6,360)</td></tr>
      <tr><td>Gross profit</td><td>6,497</td><td>6,289</td><td>18,394</td><td>17,689</td></tr>
      <tr><td>PROFIT BEFORE TAXATION</td><td>1,935</td><td>2,456</td><td>4,433</td><td>6,449</td></tr>
      <tr><td>Taxation</td><td>(232)</td><td>(312)</td><td>(338)</td><td>(889)</td></tr>
      <tr><td>PROFIT AFTER TAXATION FOR THE PERIOD</td><td>1,703</td><td>2,144</td><td>4,095</td><td>5,560</td></tr>
      <tr><td>Diluted earnings per share</td><td>38.2p</td><td>49.5p</td><td>91.8p</td><td>119.8p</td></tr>
    </table>
    <p>Balance sheet</p><table>
      <tr><td></td><td>30 September 2026 £m</td><td>31 December 2025 £m</td></tr>
      <tr><td>Total assets</td><td>66,000</td><td>61,118</td></tr>
      <tr><td>Total liabilities</td><td>(49,000)</td><td>(45,162)</td></tr>
      <tr><td>Total equity</td><td>17,000</td><td>15,956</td></tr>
    </table>"""
    BNTX = """<table>
      <tr><td></td><td></td><td colspan="2">Three months ended September 30,</td><td colspan="2">Nine months ended September 30,</td></tr>
      <tr><td></td><td></td><td>2026</td><td>2025</td><td>2026</td><td>2025</td></tr>
      <tr><td>(in millions €, except per share data)</td><td>Note</td><td>(unaudited)</td><td>(unaudited)</td><td>(unaudited)</td><td>(unaudited)</td></tr>
      <tr><td>Revenues</td><td>3</td><td>1,289.2</td><td>1,518.9</td><td>1,512.9</td><td>1,962.5</td></tr>
      <tr><td>Cost of sales</td><td>4.1</td><td>(</td><td>103.3</td><td>)</td><td>(148.3)</td><td>(271.7)</td><td>(308.5)</td></tr>
      <tr><td>Research and development expenses</td><td>4.1</td><td>(748.1)</td><td>(564.8)</td><td>(1,856.1)</td><td>(1,599.5)</td></tr>
      <tr><td>Profit / (Loss) before tax</td><td></td><td>222.0</td><td>24.7</td><td>(1,204.8)</td><td>(823.4)</td></tr>
      <tr><td>Net profit / (loss)</td><td></td><td>184.5</td><td>(28.7)</td><td>(1,168.2)</td><td>(831.1)</td></tr>
    </table>"""
    NVO = """<table>
      <tr><td>DKK million</td><td>2025</td><td>2024</td></tr>
      <tr><td>Income statement</td></tr>
      <tr><td>Net sales</td><td>309,064</td><td>290,403</td></tr>
      <tr><td>Cost of goods sold</td><td>(58,788)</td><td>(44,522)</td></tr>
      <tr><td>Gross profit</td><td>250,276</td><td>245,881</td></tr>
      <tr><td>Profit before income taxes</td><td>130,540</td><td>127,191</td></tr>
      <tr><td>Income taxes</td><td>(28,106)</td><td>(26,203)</td></tr>
      <tr><td>NET PROFIT</td><td>102,434</td><td>100,988</td></tr>
    </table>
    <table><tr><td>PROFIT AND LOSS</td><td>2025</td><td>2024</td><td>% change</td></tr>
      <tr><td>Net sales</td><td>309,064</td><td>290,403</td><td>6</td><td>%</td></tr></table>"""

    def lines(self, html, cur):
        from agent.adapters import sec_release as R
        pages, period = R.analyse_document(html, cur)
        return [p.split("\n") for p in pages], period

    def test_gsk_style_year_to_date_and_pence(self):
        pages, period = self.lines(self.GSK, "GBP")
        self.assertEqual(period, {"fiscal_year": 2026, "months": 9})
        inc, bal = pages
        self.assertEqual(inc[:4], ["Consolidated Statement of Profit or Loss", "2026 2025", "GBP million", "TURNOVER 24,925 24,049"])
        self.assertIn("Diluted earnings per share (GBP, converted from pence) 0.918 1.198", inc)       # 便士 ÷ 100，行名注明
        self.assertEqual(bal[1:4], ["2026 2025", "GBP million", "Total assets 66,000 61,118"])

    def test_bntx_style_two_row_header_and_notes(self):
        pages, period = self.lines(self.BNTX, "EUR")
        self.assertEqual(period, {"fiscal_year": 2026, "months": 9})
        self.assertEqual(pages[0][2:5], ["EUR million", "Revenues 1,512.9 1,962.5", "Cost of sales (271.7) (308.5)"])

    def test_nvo_style_year_only_header(self):
        pages, period = self.lines(self.NVO, "DKK")
        self.assertEqual(period, {"fiscal_year": 2025, "months": 12})
        self.assertEqual(pages[0][3], "Net sales 309,064 290,403")
        from agent.adapters import cn_pdf as P
        st = P.parse_document(["\n".join(p) for p in pages])["income"]
        self.assertEqual(P.detect_unit(st), (1.0, "DKK"))
        self.assertEqual(len(st["lines"]), 6)

    def test_no_currency_no_pages(self):
        pages, period = self.lines(self.NVO, "GBP")         # 表头里没有公司的报告币种：不读
        self.assertEqual(pages, [])

    def test_fy_cross_check_against_20f(self):
        from agent.adapters import cn_pdf as P
        from agent.adapters.base import Result
        rel = {"income": [{"fiscal_year": "2025", "fiscal_period": "FY", "revenue": 309064.0, "net_income": 102434.0}],
               "balance": [], "cashflow": []}

        class R:
            checks, warnings, notes, skipped, rows = [], [], [], None, rel
        old = P.run_update
        P.run_update = lambda *a, **k: R
        try:
            for x_rev, ok in ((309064.0, True), (309100.0, False)):
                res = Result("nvo")
                xbrl = {"income": [{"fiscal_year": "2025", "fiscal_period": "FY", "revenue": x_rev, "net_income": 102434.0}], "balance": []}
                rows = G.from_releases({"id": "nvo"}, None, res, xbrl)
                self.assertEqual(res.ok, ok)
                self.assertEqual(rows["segments"], [])
        finally:
            P.run_update = old
