"""复核 GSK 各单季和累计终止经营的独立比较列，不联网、不改主表。"""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agent.core.store import UnifiedStore
from agent.supplement.gsk_tax import LABEL, SPLITS, complete


class GskIncomeTest(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2]
        self.rows = UnifiedStore(root / "data" / "gsk").rows["income"]
        self.year = {r["fiscal_period"]: r for r in self.rows if r["fiscal_year"] == "2022"}
        for row in self.year.values():
            row.update(source=row["source"].partition(LABEL)[0], income_tax="", after_tax_items=None)

    def test_direct_comparatives_and_second_half(self):
        before = deepcopy([r for r in self.rows if r["fiscal_year"] != "2022"])
        complete(self.rows)
        expected = {"Q1": (323, 396), "Q2": (150, 229), "H1": (473, 625), "Q3": (233, 10080),
                    "Q4": (1, -5), "H2": (234, 10075), "FY": (707, 10700)}
        for fp, amounts in expected.items():
            r = self.year[fp]
            self.assertEqual((r["income_tax"], r["after_tax_items"]), amounts)
            self.assertEqual(int(r["pretax_income"]) - amounts[0] + amounts[1], int(r["net_income"]))
            self.assertIn("https://www.sec.gov/Archives/edgar/data/1131399/", r["source"])
            self.assertEqual(r["source"].count(LABEL), 1)
        self.assertIn("含分拆重估 7651", self.year["Q3"]["source"])
        self.assertIn("FY − H1", self.year["H2"]["source"])
        self.assertEqual(before, [r for r in self.rows if r["fiscal_year"] != "2022"])
        saved = deepcopy(self.rows)
        complete(self.rows)
        self.assertEqual(saved, self.rows)

    def test_reject_conflicts_before_writing(self):
        for change in (dict(currency="USD"), dict(unit="yuan"), dict(source="other"),
                       dict(period_end="2022-12-30"), dict(period_start="2022-01-01"),
                       dict(basis="reported"), dict(months=6), dict(pretax_income=1627),
                       dict(revenue=7000), dict(net_income=1625), dict(income_tax=6), dict(after_tax_items=5)):
            with self.subTest(change=change):
                rows = [self.year["Q1"], dict(self.year["Q4"], **change)]
                before = deepcopy(rows)
                with self.assertRaises(ValueError):
                    complete(rows)
                self.assertEqual(rows, before)

    def test_corrupt_tax_discontinued_or_accumulated_column(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "input.csv"
            for text, replacement in (("706,3296", "705,3296"), ("7651,10080", "0,10080"),
                                      ("9M,21948", "9M,21949"), ("Q3,7829", "Q2,7829")):
                with self.subTest(text=text):
                    path.write_text(SPLITS.read_text(encoding="utf8").replace(text, replacement), encoding="utf8")
                    with self.assertRaises(ValueError):
                        complete(self.rows, path)
