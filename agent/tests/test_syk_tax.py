"""史赛克按 10-Q 的单季栏回放，年报摘要和季度数据独立核对。"""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agent.supplement.syk_tax import FIELDS, LABEL, QUARTERS, complete


EXPECTED = {
    "2023Q1": (339, 1781, 735, 87, 383.2),
    "2023Q2": (346, 1709, 965, 161, 383.9),
    "2023Q3": (353, 1710, 931, 177, 384.0),
    "2024Q1": (368, 1837, 972, 135, 385.1),
    "2024Q2": (363, 1831, 1051, 173, 385.4),
    "2024Q3": (377, 1894, 1085, 209, 385.6),
}


class StrykerTaxTest(unittest.TestCase):
    def setUp(self):
        with (Path(__file__).resolve().parents[2] / "data/syk/income.csv").open(encoding="utf-8", newline="") as f:
            self.rows = {r["fiscal_year"] + r["fiscal_period"]: r for r in csv.DictReader(f)}
        for period in EXPECTED:
            row = self.rows[period]
            row["source"] = row["source"].partition(LABEL)[0]
            row.update(dict.fromkeys(FIELDS))

    def test_replay_quarterly_columns(self):
        other = {k: dict(v) for k, v in self.rows.items() if k not in EXPECTED}
        complete(self.rows.values())
        for period, values in EXPECTED.items():
            row = self.rows[period]
            self.assertEqual(tuple(row[k] for k in FIELDS), values)
            self.assertTrue(row["source"].startswith("SEC 10-K 0000310764-"))
            self.assertIn(LABEL, row["source"])
            date = str(int(period[:4]) + 1) + row["period_end"][5:].replace("-", "")
            self.assertTrue(row["source"].endswith("/syk-" + date + ".htm"))
        for year in ("2023", "2024"):
            for key in ("rnd", "sga", "operating_income", "income_tax"):
                self.assertEqual(sum(int(self.rows[year + fp][key]) for fp in ("Q1", "Q2", "Q3", "Q4")),
                                 int(self.rows[year + "FY"][key]))
        before = {k: dict(v) for k, v in self.rows.items()}
        complete(self.rows.values())
        self.assertEqual(before, self.rows)
        self.assertEqual(other, {k: self.rows[k] for k in other})

    def test_reject_mixed_periods_and_conflicts(self):
        first, second = self.rows["2023Q1"], self.rows["2024Q2"]
        for change in (dict(currency="EUR"), dict(unit="thousands"), dict(months=6),
                       dict(period_start="2024-01-01"), dict(period_end="2024-03-31"),
                       dict(source="SEC 10-K 0000310764-25-000023"), dict(basis="derived"),
                       dict(income_tax=0), dict(pretax_income=999), dict(eps_diluted=""),
                       dict(revenue=5423), dict(shares_diluted=385.2)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                complete([first, dict(second, **change)])
            self.assertIsNone(first["income_tax"])
        second["income_tax"] = "173"
        complete([second])
        self.assertEqual(second["income_tax"], "173")
        self.assertEqual(second["operating_income"], 1051)
        with self.assertRaises(ValueError):
            complete([dict(second, source=second["source"].replace("20250630", "20250331"))])

    def test_reject_mismatched_source_or_values(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "quarterly.csv"
            data = QUARTERS.read_text(encoding="utf-8")
            for old, new in ((",87,592,", ",88,592,"), (",383.2,", ",383.3,"),
                             ("syk-20240331.htm", "syk-20240630.htm"), ("2023Q2", "2024Q2")):
                path.write_text(data.replace(old, new), encoding="utf-8")
                with self.subTest(old=old), self.assertRaises(ValueError):
                    complete(self.rows.values(), path)
