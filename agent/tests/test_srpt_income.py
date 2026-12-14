"""按 2025 年 10-Q 的上年同期列核对 2024 年季度利润表和年报。"""
import csv
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agent.supplement.srpt_income import FIELDS, LABEL, QUARTERS, complete


class SareptaIncomeTest(unittest.TestCase):
    def setUp(self):
        with (Path(__file__).resolve().parents[2] / "data/srpt/income.csv").open(encoding="utf-8", newline="") as f:
            self.rows = {r["fiscal_period"]: r for r in csv.DictReader(f) if r["fiscal_year"] == "2024"}
        for fp, cost, gross in (("Q1", "104.539", "308.925"), ("Q2", "46.928", "316.003"),
                                ("Q3", "129.092", "338.08")):
            r = self.rows[fp]
            r.update(source=r["source"].partition(LABEL)[0], cost_of_sales=cost, gross_profit=gross)
            r.update(dict.fromkeys(FIELDS))

    def test_match_quarters_and_annual(self):
        unchanged = {fp: dict(self.rows[fp]) for fp in ("Q4", "FY")}
        complete(self.rows.values())
        expected = {
            "Q1": (50.559, 362.905, 200.396, 127.003, 34.905, 41.448, 5.329, 99.114),
            "Q2": (44.545, 318.386, 179.690, 138.796, -0.701, 13.577, 7.117, 99.144),
            "Q3": (91.691, 375.481, 224.483, 128.200, 22.196, 34.006, 0.395, 100.448),
        }
        for fp, numbers in expected.items():
            row = self.rows[fp]
            self.assertEqual(tuple(row[k] for k in ("cost_of_sales", "gross_profit") + FIELDS), numbers)
            self.assertIn(LABEL, row["source"])
            self.assertTrue(row["source"].endswith("/srpt-2025" + row["period_end"][5:].replace("-", "") + ".htm"))
        for k in ("revenue", "cost_of_sales", "gross_profit", "net_income") + FIELDS[:-1]:
            total = sum(Decimal(str(self.rows[fp][k])) for fp in ("Q1", "Q2", "Q3", "Q4"))
            self.assertEqual(total, Decimal(self.rows["FY"][k]), k)
        self.assertEqual(unchanged, {fp: self.rows[fp] for fp in unchanged})
        before = {fp: dict(r) for fp, r in self.rows.items()}
        complete(self.rows.values())
        self.assertEqual(self.rows, before)

    def test_reject_unverified_replacements(self):
        first, second = self.rows["Q1"], self.rows["Q2"]
        for change in (dict(cost_of_sales=44.545), dict(gross_profit=318.386),
                       dict(currency="EUR"), dict(unit="thousands"), dict(months=6),
                       dict(period_start="2024-01-01"), dict(source="SEC 10-Q"),
                       dict(income_tax=0), dict(operating_income=0), dict(eps_diluted=0.08)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                complete([first, dict(second, **change)])
            self.assertEqual(first["cost_of_sales"], "104.539")
            self.assertIsNone(first["income_tax"])
        with TemporaryDirectory() as folder:
            path = Path(folder) / "quarterly.csv"
            raw = QUARTERS.read_text(encoding="utf-8")
            for value in ("53980", "50559", "308925", "5329", "srpt-20250331.htm"):
                path.write_text(raw.replace(value, "1"), encoding="utf-8")
                with self.subTest(value=value), self.assertRaises(ValueError):
                    complete(self.rows.values(), path)
