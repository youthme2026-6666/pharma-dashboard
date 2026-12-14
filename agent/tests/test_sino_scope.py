"""终止经营重列期间检查，原年度口径仅用于推算同范围的下半年。"""
import csv
from pathlib import Path
import unittest

from agent.core.pagedata import company_page
from agent.supplement import sino_scope as sino


class ComparisonBasisTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(__file__).resolve().parents[2] / "data" / "sinobiopharm"
        with (self.folder / "income.csv").open(encoding="utf8") as f:
            self.year = [r for r in csv.DictReader(f) if r["fiscal_year"] == "2022"]
        self.r = next(r for r in self.year if r["fiscal_period"] == "H2")

    def test_half_year_replay_and_net(self):
        self.r.update(source=sino.ORIGINAL, revenue="10832.426", cost_of_sales="1528.017", gross_profit="9304.409",
                      rnd="2115.894", sga="4774.876", pretax_income="1460.257", income_tax="")
        sino.complete(self.year)
        self.assertEqual(self.r["income_tax"], 204.595)
        self.assertEqual(self.r["revenue"], 13586.674)
        self.assertAlmostEqual(self.r["pretax_income"] - self.r["income_tax"], self.r["net_income"])
        self.assertEqual(self.r["source"], sino.SOURCE)
        prior = self.r.copy()
        sino.complete(self.year)
        self.assertEqual(prior, self.r)

    def test_reject_mixed_controls(self):
        self.r.update(currency="USD")
        with self.assertRaises(ValueError):
            sino.complete(self.year)

    def test_break_cross_scope_half_year_comparisons(self):
        import json
        with (self.folder / "meta.json").open(encoding="utf8") as f:
            co = json.load(f)
        page = company_page(str(self.folder), co, {})
        pairs = page["profile"]["revenue_pairs"]
        self.assertNotIn("2023H1", pairs)
        self.assertNotIn("2023H2", pairs)
        self.assertIn("2023FY", pairs)
        self.assertEqual([r["quarter"] for r in page["rows"]["income_statement"] if r.get("original_scope")],
                         ["2022H1", "2022H2"])
