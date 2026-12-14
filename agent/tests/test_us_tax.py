"""Tempus、Praxis 原表税项离线回放。"""
from pathlib import Path
import unittest

from agent.core.run import ROOT
from agent.core.schema import problems
from agent.core.store import UnifiedStore
from agent.supplement import us_tax


def records(cid):
    rows = UnifiedStore(Path(ROOT) / "data" / cid).rows["income"]
    for r in rows:
        if r["fiscal_year"] + r["fiscal_period"] in us_tax._periods(cid):
            r.update(income_tax="", after_tax_items="", source=r["source"].partition(us_tax._LABEL)[0])
    return rows


class USIncomeTaxTest(unittest.TestCase):
    def test_tempus_uses_disclosed_tax_and_equity_method(self):
        rows = records("tem")
        us_tax.complete(rows, "tem")
        self.assertFalse(problems("income", rows))
        for fp, tax, equity in (("Q2", 0.003, -0.170), ("Q3", 0.065, 0.0), ("Q4", 0.214, 0.0)):
            row = next(r for r in rows if r["fiscal_year"] == "2023" and r["fiscal_period"] == fp)
            self.assertEqual((row["income_tax"], row["after_tax_items"]), (tax, equity))
            self.assertEqual(row["source"].count("https://www.sec.gov/"), 2 if fp == "Q4" else 1)
        saved = [dict(r) for r in rows]
        us_tax.complete(rows, "tem")
        self.assertEqual(saved, rows)

    def test_praxis_tax_note(self):
        rows = records("prax")
        us_tax.complete(rows, "prax")
        self.assertFalse(problems("income", rows))
        fy = next(r for r in rows if r["fiscal_year"] == "2024" and r["fiscal_period"] == "FY")
        self.assertEqual(fy["income_tax"], 0.076)
        self.assertFalse(fy["after_tax_items"])
        self.assertIn("附注 13", fy["source"])
        self.assertIn("prax-20251231.htm", fy["source"])

    def test_no_overwrite_or_cross_period_mixing(self):
        row = next(r for r in records("tem") if r["fiscal_year"] == "2023" and r["fiscal_period"] == "Q2")
        for change in (dict(currency="EUR"), dict(pretax_income=None), dict(income_tax=0.173),
                       dict(period_end="2023-09-30"), dict(after_tax_items=0), dict(net_income=-55.83)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                us_tax.complete([dict(row, **change)], "tem")
        us_tax.complete([row], "prax")
        self.assertEqual(row["income_tax"], "")
