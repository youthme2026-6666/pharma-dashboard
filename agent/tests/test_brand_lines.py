"""财报只写“产品净收入”时按公司原文逐期归到品牌（agent/supplement/brand_lines.py）。"""
import csv
import os
import unittest
from unittest import mock

from agent.core.product_sources import merge_segments
from agent.supplement import brand_lines

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def row(period, member, value, name="Net product revenue"):
    return dict(fiscal_year=period[:4], fiscal_period=period[4:], axis="product", member=member, name_en=name,
                name_zh="", group="Other", value=str(value))


ENTRY = {"x": {"member": "Product", "to_member": "Brandy", "brand": "Brandy", "group": "Rare Disease", "periods": {
    "2026Q1": {"amounts": [10.0], "date": "2026-05-01", "url": "https://example.com/q1", "quote": "comprised of $10.0 million of U.S. Brandy net product revenue"},
    "2026Q2": {"amounts": [20.2, 0.1], "date": "2026-08-01", "url": "https://example.com/q2", "quote": "$20.2 million of U.S. Brandy net product revenue, $0.1 million of Rest of World Brandy net product revenue"},
    "2026Q3": {"amounts": [5.0], "date": "2026-11-01", "url": "https://example.com/q3", "quote": "net product revenue was $5.0 million"},
    "2025FY": {"amounts": [40.0], "date": "2026-02-01", "url": "https://example.com/fy", "quote": "The full year 2025 net product revenue was $40.0 million"},
    "2025Q1": {"amounts": [10.0], "date": "2025-05-01", "url": "https://example.com/a", "quote": "$10.0 million of Brandy net product revenue"},
    "2025Q2": {"amounts": [10.0], "date": "2025-08-01", "url": "https://example.com/b", "quote": "$10.0 million of Brandy net product revenue"},
    "2025Q3": {"amounts": [10.0], "date": "2025-11-01", "url": "https://example.com/c", "quote": "$10.0 million of Brandy net product revenue"},
}}}


class Synthetic(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(brand_lines, "entries", lambda: ENTRY)
        p.start()
        self.addCleanup(p.stop)

    def test_quarter_with_brand_and_amount(self):
        rows = brand_lines.apply("x", [row("2026Q1", "Product", 10.02)])
        self.assertEqual((rows[0]["member"], rows[0]["name_en"], rows[0]["group"]), ("Brandy", "Brandy", "Rare Disease"))
        self.assertIn("https://example.com/q1", rows[0]["brand_source"])

    def test_two_amounts_add_up(self):
        self.assertEqual(brand_lines.apply("x", [row("2026Q2", "Product", 20.346)])[0]["member"], "Brandy")

    def test_amount_mismatch_keeps_filing_name(self):
        r = brand_lines.apply("x", [row("2026Q1", "Product", 12.0)])[0]
        self.assertEqual((r["member"], r["name_en"]), ("Product", "Net product revenue"))

    def test_quarter_quote_without_brand_is_not_enough(self):
        self.assertEqual(brand_lines.apply("x", [row("2026Q3", "Product", 5.0)])[0]["member"], "Product")

    def test_unlisted_period_untouched(self):
        self.assertEqual(brand_lines.apply("x", [row("2026Q4", "Product", 7.0)])[0]["member"], "Product")

    def test_full_year_needs_all_four_quarters(self):
        q = [row("2025Q1", "Product", 10), row("2025Q2", "Brandy", 10, "Brandy"), row("2025Q3", "Product", 10)]
        fy = row("2025FY", "Product", 40)
        self.assertEqual(brand_lines.apply("x", [dict(r) for r in q] + [dict(fy)])[-1]["member"], "Product")   # 缺第四季度
        rows = brand_lines.apply("x", q + [row("2025Q4", "Brandy", 10, "Brandy"), fy])
        self.assertEqual(rows[-1]["member"], "Brandy")

    def test_idempotent(self):
        rows = brand_lines.apply("x", [row("2026Q1", "Product", 10)])
        self.assertEqual(brand_lines.apply("x", [dict(r) for r in rows]), rows)


class BridgeBio(unittest.TestCase):
    def test_every_listed_period_is_attruby(self):
        with open(os.path.join(ROOT, "data/bbio/segments.csv"), encoding="utf-8", newline="") as f:
            native = list(csv.DictReader(f))
        self.assertEqual(brand_lines.problems("bbio", native), {})
        rows = merge_segments(os.path.join(ROOT, "data/bbio"), [dict(r) for r in native])
        product = {(r["fiscal_year"] + r["fiscal_period"]): r for r in rows if r["axis"] == "product" and r["kind"] == "product"}
        for p in ("2024Q4", "2025Q1", "2025Q2", "2025Q3", "2025Q4", "2025FY", "2026Q1", "2026Q2", "2026Q3"):
            self.assertEqual(product[p]["name_en"], "Attruby", p)
        # 2021–2022 的产品净收入是已出售的 NULIBRY，不归 Attruby
        early = [r for r in rows if r["axis"] == "product" and r["fiscal_year"] == "2021" and r["member"] == "Product"]
        self.assertTrue(early)
        self.assertTrue(all(r["name_en"] == "Net product revenue" and r["kind"] == "revenue_type" for r in early))

    def test_arrowhead_native_rows_use_reviewed_name(self):
        with open(os.path.join(ROOT, "data/arwr/segments.csv"), encoding="utf-8", newline="") as f:
            rows = merge_segments(os.path.join(ROOT, "data/arwr"), list(csv.DictReader(f)))
        self.assertEqual({r["name_en"] for r in rows if r["member"] == "Product"}, {"REDEMPLO"})

    def test_history_check_sees_published_names(self):
        # 保存前的历史归属核对（agent/core/run.py）按合并后的样子比：Arrowhead 申报原名“Product revenue, net”，
        # 主数据记的是 REDEMPLO；按申报原名比会把这家公司的更新拦下（2026-12-16 的自动更新）
        from master.intake import Intake
        checker = Intake(os.path.join(ROOT, "master/dist"))
        for cid in ("arwr", "bbio", "ions"):
            d = os.path.join(ROOT, "data", cid)
            with open(os.path.join(d, "segments.csv"), encoding="utf-8", newline="") as f:
                native = list(csv.DictReader(f))
            self.assertEqual(checker.check(cid, merge_segments(d, native))[0], [], cid)
        with open(os.path.join(ROOT, "agent/core/run.py"), encoding="utf-8") as f:
            self.assertIn('ctx.intake.check(co["id"], merge_segments(', f.read())


if __name__ == "__main__":
    unittest.main()
