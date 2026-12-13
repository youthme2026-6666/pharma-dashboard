"""GSK 品牌销售与财报季度收入、地区分拆勾稽。"""
import csv
import unittest
from collections import Counter
from pathlib import Path

from agent.supplement.gsk_data import load


class GskDataTests(unittest.TestCase):
    def test_quarterly_reports(self):
        rows, revenues, regions = load()
        with (Path(__file__).resolve().parents[2] / "data/gsk/income.csv").open(encoding="utf8") as f:
            company = {r["fiscal_year"] + r["fiscal_period"]: float(r["revenue"]) for r in csv.DictReader(f)}
        expected = {f"{y}Q{q}" for y in range(2022, 2027) for q in range(1, 5) if (y, q) <= (2026, 3)}
        self.assertTrue(expected.issubset(revenues))
        sales, amount = Counter(), {}
        for row in rows:
            p = row["fiscal_year"] + row["fiscal_period"]
            key = p, row["member"]
            self.assertEqual((row["currency"], row["months"], row["basis"]), ("GBP", "3", "reported"))
            self.assertIn("#page=", row["source"])
            self.assertNotIn(key, amount)
            amount[key] = int(row["value"])
            self.assertEqual(sum(regions[key]), amount[key])
            sales[p] += amount[key]
        for p in expected:
            self.assertEqual(revenues[p], company[p])
            self.assertEqual(revenues[p] - sales[p], {"2022Q1": 53, "2022Q2": 49}.get(p, 0))
        self.assertEqual(regions["2026Q3", "Dovato"], (443, 311))
        self.assertEqual(amount["2025Q4", "Dovato"], 758)  # 不是年报同页的 2678
        self.assertEqual(amount["2026Q2", "Shingrix"], 888)  # 不是半年累计 1914
        self.assertEqual(amount["2024Q2", "Blenrep"], -2)
        self.assertNotIn(("2023Q2", "Arexvy"), amount)
        self.assertEqual(amount["2023Q3", "Arexvy"], 709)
