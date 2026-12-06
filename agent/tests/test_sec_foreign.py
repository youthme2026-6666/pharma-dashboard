"""外国发行人（20-F/6-K）适配器：节奏判断、推算期间、IFRS 的两条恒等关系、币种、补申报。不访问网络。"""
import os
import sys
import unittest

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
