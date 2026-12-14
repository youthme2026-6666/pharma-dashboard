"""原生期间的收入构成、趋势和同比。"""
import csv
import tempfile
import unittest
from pathlib import Path

from agent.core import pagedata, schema


ROOT = Path(__file__).resolve().parents[2]


def income(year, fp="Q2", total=100):
    return dict(fiscal_year=str(year), fiscal_period=fp, months=schema.FISCAL_PERIODS[fp],
                period_end=f"{year}-06-30", currency="CNY", unit="millions", revenue=total)


def parts(row, axis):
    return [dict(row, axis=axis, member=member, value=value)
            for member, value in (("a", 60), ("b", 40))]


class RevenueViews(unittest.TestCase):
    def test_half_and_quarter_at_same_date_are_distinct(self):
        q, h = income(2025), income(2025, "H1")
        axes, pairs = pagedata.revenue_views([q, h, income(2024, "H1")],
                                             parts(q, "segment") + parts(h, "geography"), "CNY")
        self.assertEqual(axes, {"segment": {"2025Q2": 100}, "geography": {"2025H1": 100}})
        self.assertEqual(pairs, ["2025H1"])

    def test_reject_mismatches_and_duplicates(self):
        q = income(2025)
        a, b = parts(q, "segment")
        for bad in (dict(currency="USD"), dict(unit="yuan"), dict(period_end="2025-06-29"),
                    dict(months=6), dict(member="a"), dict(value=1), dict(value=None)):
            with self.subTest(bad):
                self.assertEqual(pagedata.revenue_views([q], [a, dict(b, **bad)], "CNY"), ({}, []))
        self.assertEqual(pagedata.revenue_views([q, q], [a, b], "CNY"), ({}, []))

    def test_missing_revenue_is_not_zero(self):
        q = income(2025)
        for base in (dict(income(2024), currency="USD"), income(2024, total=None),
                     income(2024, "H1"), income(2023)):
            self.assertEqual(pagedata.revenue_views([base, q], [], "CNY")[1], [])
        self.assertEqual(pagedata.revenue_views([income(2024, total=0), q], [], "CNY")[1], ["2025Q2"])
        self.assertEqual(pagedata.revenue_views([income(2024, total=0), income(2025, total=0)], [], "CNY")[1], [])

    def test_segment_only_has_mix_and_trend_without_product_chart(self):
        rows = [income(2024), income(2025)]
        with tempfile.TemporaryDirectory() as folder:
            for table, items in (("income", rows), ("segments", parts(rows[0], "segment") + parts(rows[1], "segment"))):
                with open(Path(folder, table + ".csv"), "w", newline="", encoding="utf8") as f:
                    writer = csv.DictWriter(f, fieldnames=schema.FILES[table], extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(items)
            co = dict(id="demo", name_zh="示例", name_en="Demo", currency="CNY", source="sec")
            page = pagedata.company_page(folder, co, {})
            html = pagedata.apply_subs((ROOT / "page/index.html").read_text(encoding="utf8"), page["subs"])
        self.assertIn('data-param="tv" data-value="segment"', html)
        self.assertIn('data-param="cv" data-value="segment"', html)
        # 2026-12-14 起不再单列“营收同比变化”（收入趋势里的“同比变化”已有同样的数）
        self.assertNotIn('data-draw="growthRevenue"', html)
        self.assertNotIn('id="growth"', html)
        self.assertIn('data-draw="mixlist"', html)
        self.assertNotIn('data-draw="prv"', html)
        self.assertNotIn('data-param="cv" data-value="product"', html)
        self.assertNotIn('data-param="cv" data-value="region"', html)
