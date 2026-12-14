"""赛诺菲实付固定资产分项与现金流回放，全部离线。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agent.adapters.base import Context, Result
from agent.core.run import ROOT, apply
from agent.core.store import UnifiedStore
from agent.supplement.sanofi_cash import LABEL, SPLITS, complete


class SanofiCashTest(unittest.TestCase):
    def setUp(self):
        rows = UnifiedStore(Path(ROOT) / "data" / "sny").rows["cashflow"]
        self.rows = {r["fiscal_year"] + r["fiscal_period"]: r for r in rows}
        for row in rows:
            row.update(source=row["source"].partition(LABEL)[0], capex=None, fcf=None)

    def test_paid_ppe_and_perimeter(self):
        complete(self.rows.values())
        for year, h1, fy in (("2021", 668, 1479), ("2022", 693, 1606), ("2023", 782, 1719)):
            for fp, amount in (("H1", h1), ("FY", fy), ("H2", fy - h1)):
                r = self.rows[year + fp]
                self.assertEqual(r["capex"], amount)
                self.assertEqual(r["fcf"], int(r["cfo"]) - amount)
                self.assertEqual(r["source"].count("https://www.sec.gov/"), 2 if fp == "H2" else 1)
        self.assertEqual(self.rows["2026H1"]["fcf"], 3761)
        for y, amounts in (("2024", (882, 851, 1733)), ("2025", (845, 917, 1762))):
            for fp, amount in zip(("H1", "H2", "FY"), amounts):
                r = self.rows[y + fp]
                self.assertIsNone(r["capex"])
                self.assertIsNone(r["fcf"])
                self.assertIn("持续经营支出 %d 百万欧元" % amount, r["source"])
                self.assertIn("Opella", r["source"])

    def test_controls_and_existing_values(self):
        for override in (dict(currency="USD"), dict(period_end="2026-03-31"), dict(cfo=4642),
                         dict(months=3), dict(capex=1296), dict(fcf=3347)):
            with self.subTest(override=override), self.assertRaises(ValueError):
                complete([dict(self.rows["2026H1"], **override)])
        with TemporaryDirectory() as temp:
            path = Path(temp) / "capex.csv"
            for value in ("882,414,1296", "1422,1238,184"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    path.write_text(SPLITS.read_text(encoding="utf-8").replace(value, "1,2,5"), encoding="utf-8")
                    complete(self.rows.values(), path)

    def test_apply_and_replay(self):
        with TemporaryDirectory() as root:
            ctx = Context(root, {}, mode="check")
            co = dict(id="sny", source="sec", currency="EUR", name_zh="赛诺菲", name_en="Sanofi")
            data = Path(ctx.data_dir("sny")) / "cashflow.csv"
            res = Result("sny")
            res.rows["cashflow"] = list(self.rows.values())
            apply(co, res, ctx)
            self.assertTrue(res.ok, res.errors)
            saved = data.read_bytes()
            res.rows["cashflow"] = UnifiedStore(ctx.data_dir("sny")).rows["cashflow"]
            apply(co, res, ctx)
            self.assertTrue(res.ok, res.errors)
            self.assertEqual(saved, data.read_bytes())
            res.rows["cashflow"][0]["cfo"] = 0
            apply(co, res, ctx)
            self.assertFalse(res.ok)
            self.assertEqual(saved, data.read_bytes())
