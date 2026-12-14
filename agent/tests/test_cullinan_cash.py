"""Cullinan 分部附注的明示零、现金流累计与应付款不得混用。"""
from pathlib import Path
import unittest

from agent.core.run import ROOT
from agent.core.store import UnifiedStore
from agent.supplement.cullinan_cash import LABEL, REPORTS, complete


class CullinanCashTest(unittest.TestCase):
    def setUp(self):
        rows = UnifiedStore(Path(ROOT) / "data" / "cgem").rows["cashflow"]
        self.rows = {r["fiscal_year"] + r["fiscal_period"]: r for r in rows}
        for period in REPORTS:
            row = self.rows[period]
            row.update(capex=None, fcf=None, source=row["source"].partition(LABEL)[0])

    def test_confirmed_zero_only(self):
        complete(self.rows.values())
        for period in ("2025Q1", "2026Q1", "2026Q2", "2026Q3"):
            row = self.rows[period]
            self.assertEqual(row["capex"], 0)
            self.assertEqual(row["fcf"], float(row["cfo"]))
            self.assertIn("明确本季度无长期资产支出", row["source"])
            self.assertIn(REPORTS[period][0].replace("-", ""), row["source"])
        for period, note in (("2025Q2", "非现金购置"), ("2025Q3", "前九个月累计实付")):
            row = self.rows[period]
            self.assertIsNone(row["capex"])
            self.assertIsNone(row["fcf"])
            self.assertIn(note + " 38 千美元", row["source"])
        self.assertEqual(self.rows["2025Q4"]["capex"], "0.011")

    def test_source_and_control_values(self):
        q1 = self.rows["2025Q1"]
        for override in (dict(currency="EUR"), dict(cfo=-43), dict(capex=0.038), dict(fcf=0)):
            with self.subTest(override=override), self.assertRaises(ValueError):
                complete([dict(q1, **override)])
        revised = dict(q1, source="SEC 10-Q 0000950170-25-999999")
        complete([revised])
        self.assertIsNone(revised["capex"])
