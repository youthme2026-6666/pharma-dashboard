"""Dyne 2024 利润表、比较列及累计离线重放。"""
from pathlib import Path
import unittest

from agent.core.run import ROOT
from agent.core.schema import problems
from agent.core.store import UnifiedStore
from agent.supplement import dyn_income


class DyneIncomeTest(unittest.TestCase):
    def setUp(self):
        self.rows = UnifiedStore(Path(ROOT) / "data" / "dyn").rows["income"]
        self.by_fp = {r["fiscal_period"]: r for r in self.rows if r["fiscal_year"] == "2024"}
        for fp, r in self.by_fp.items():
            r.update(shares_diluted="", source=r["source"].partition(dyn_income._LABEL)[0])
            if fp in ("Q1", "Q2"):
                r.update(rnd="", sga="", operating_income="", eps_diluted="")
        self.by_fp["Q3"]["operating_income"] = "-105.569"

    def test_reconcile_quarter_and_year(self):
        dyn_income.complete(self.rows)
        self.assertFalse(problems("income", self.rows))
        fields = ("rnd", "sga", "operating_income", "eps_diluted", "shares_diluted")
        for fp, expected in (("Q1", (44.539, 24.618, -69.157, -0.81, 81.043741)),
                             ("Q2", (62.263, 9.699, -71.962, -0.70, 92.507815))):
            self.assertEqual(tuple(self.by_fp[fp][k] for k in fields), expected)
        self.assertEqual(self.by_fp["Q3"]["operating_income"], -105.659)
        self.assertEqual(self.by_fp["Q3"]["source"].count("https://www.sec.gov/"), 2)
        self.assertEqual(self.by_fp["FY"]["shares_diluted"], 94.143565)
        snapshot = [dict(row) for row in self.rows]
        dyn_income.complete(self.rows)
        self.assertEqual(self.rows, snapshot)

    def test_reject_incompatible_values_before_mutation(self):
        for fp, override in (("Q1", dict(net_income=-65)), ("Q3", dict(operating_income=-105.568)),
                             ("Q3", dict(source="SEC 10-Q 0000000000-00-000000")),
                             ("Q4", dict(sga=15.302)), ("FY", dict(rnd=281.405))):
            with self.subTest(fp=fp, override=override):
                original = dict(self.by_fp[fp])
                self.by_fp[fp].update(override)
                with self.assertRaises(ValueError):
                    dyn_income.complete(self.rows)
                self.assertEqual(self.by_fp["Q1"]["rnd"], "")
                self.by_fp[fp].update(original)
