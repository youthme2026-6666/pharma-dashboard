"""覆盖情况与按期空值线索。只使用临时目录，不访问网络。"""
import csv
import json
import os
import shutil
import tempfile
import unittest

from agent.core import coverage as C


def write_csv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


class TestCoverage(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        r = self.root
        write_json(os.path.join(r, "companies", "registry.json"), {"companies": [
            {"id": "big", "name_zh": "大药企", "source": "sec"}, {"id": "tiny", "name_zh": "小生物", "source": "sec"},
            {"id": "cn", "name_zh": "中国药企", "source": "hkex"}]})
        q = lambda rev: [{"fiscal_year": "2025", "fiscal_period": "Q%d" % i, "period_end": "2025-0%d-28" % (i * 3), "months": "3",
                          "revenue": str(rev)} for i in (1, 2, 3)] + [{"fiscal_year": "2025", "fiscal_period": "Q4", "period_end": "2025-12-31",
                                                                        "months": "3", "revenue": str(rev)}]
        for cid, rev in (("big", 1000), ("tiny", 1), ("cn", 900)):
            write_json(os.path.join(r, "data", cid, "meta.json"), {"latest_period": "2025 Q4", "currency": "USD"})
            write_csv(os.path.join(r, "data", cid, "income.csv"), q(rev))
        write_csv(os.path.join(r, "data", "big", "segments.csv"), [
            {"fiscal_year": "2025", "fiscal_period": "FY", "period_end": "2025-12-31", "months": "12", "axis": "product", "member": "A", "value": "900"}])
        write_json(os.path.join(r, "state", "cn", "llm", "segments-2025-FY.ask.json"), {"key": "segments-2025-FY"})
        write_json(os.path.join(r, "catalyst", "config", "inspect_rules.json"), {"profiles": {"药企": {"cats": ["bp"], "need": ["pipe"]}}})
        write_json(os.path.join(r, "catalyst", "dist", "site", "catalysts.json"), {
            "tickers": [{"id": "BIG", "dash": "big", "cat": "bp", "pipe": {"p3": 2}, "xa": [{}]},
                        {"id": "OTHER", "name": "只在催化剂", "cat": "bp", "pipe": {}}],
            "events": [{"past": False, "cat": "read", "ex": [{"t": "BIG", "k": "own"}]},
                       {"past": False, "cat": "corp", "ex": [{"t": "OTHER", "k": "own"}]}]})

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_rows(self):
        rows = {r["name"]: r for r in C.company_rows(self.root)}
        self.assertEqual(rows["大药企"]["product"], ("ok", "2025FY"))
        self.assertEqual(rows["大药企"]["geography"][0], "review")
        self.assertEqual((rows["大药企"]["pipe"], rows["大药企"]["events"]), (3, 1))
        self.assertEqual(rows["小生物"]["product"], ("review", "未提取"))
        self.assertEqual(rows["中国药企"]["product"], ("gap", "排队等抄表 1 份"))
        self.assertEqual(rows["只在催化剂"]["product"][1], "看板里没有这家公司")
        self.assertEqual(rows["只在催化剂"]["events"], 0)                           # 业绩发布日不算读出 / 审批
        md = C.markdown(list(rows.values()))
        self.assertIn("排队等 GPT / Claude 抄表的报告：1 份", md)
        self.assertIn("| 大药企 BIG | sec | 2025 Q4 | ✓ 2025FY |", md)
        self.assertNotIn("来源里没有", md)
        self.assertLess(md.index("| 中国药企"), md.index("| 大药企"))

    def test_search_and_queue(self):
        from agent.adapters import cn_segments
        write_json(os.path.join(self.root, "state", "cn", "reports", "fy.json"), {
            "segments": {"v": cn_segments.SEG_VERSION, "status": "failed", "problems": ["没找到收入拆分表"]}})
        write_csv(os.path.join(self.root, "data", "cn", "segments.csv"), [
            dict(fiscal_year="2024", fiscal_period="Q4", period_end="2024-12-31", axis="product", value="0")])
        rows = C.company_rows(self.root)
        cn = next(r for r in rows if r["id"] == "cn")
        self.assertEqual(cn["product"], ("stale", "2024Q4 → 2025Q4（排队中）"))
        self.assertIn("排队等抄表", cn["segment"][1])
        self.assertIn("抄表的报告：1 份", C.markdown(rows))
        os.unlink(os.path.join(self.root, "state", "cn", "llm", "segments-2025-FY.ask.json"))
        cn = next(r for r in C.company_rows(self.root) if r["id"] == "cn")
        self.assertEqual(cn["segment"], ("review", "检索未命中（1 份）"))

    def test_periods(self):
        fy = dict(fiscal_year="2025", fiscal_period="FY", period_end="2025-12-31", months="12")
        q = dict(fiscal_year="2026", fiscal_period="Q1", period_end="2026-03-31", months="3")
        last = dict(q, fiscal_year="2025", period_end="2025-03-31")
        self.assertEqual(C._axis_status([fy], [q, fy], None), ("ok", "2025FY"))
        self.assertEqual(C._axis_status([last, fy], [q, fy], None), ("stale", "2025Q1 → 2026Q1"))

    def test_field_report(self):
        def income(year, fp, **extra):
            row = dict(fiscal_year=year, fiscal_period=fp, period_end="%s-%s" % (year, "06-30" if fp == "H1" else "12-31"),
                       basis="reported", source="原表 %s%s" % (year, fp), pretax_income="3", net_income="3.0",
                       operating_income="0", income_tax="", eps_diluted="1")
            row.update(extra)
            return row
        rows = [income(2024, "FY", net_income="2"), income(2025, "FY", operating_income=""),
                income(2025, "H1", operating_income="", pretax_income=""), income(2024, "Q4"),
                income(2025, "Q4", basis="derived", eps_diluted="", net_income="1", income_tax="0")]
        write_csv(os.path.join(self.root, "data", "big", "income.csv"), rows)
        csv_path, md_path = (os.path.join(self.root, name) for name in ("gaps.csv", "coverage.md"))
        C.main(["--root", self.root, "--out", md_path, "--gaps-csv", csv_path])
        with open(csv_path, newline="", encoding="utf-8-sig") as f:
            gaps = list(csv.DictReader(f))
        self.assertEqual([(g["priority"], g["period"], g["field"], g["recency"]) for g in gaps],
                         [("P1", "2024FY", "income_tax", "历史"), ("P2", "2025FY", "operating_income", "最新")])
        self.assertEqual(gaps[1]["source"], "原表 2025FY")
        self.assertEqual(gaps[1]["prior_source"], "原表 2024FY")

    def test_balance_and_cashflow(self):
        for name, key in (("balance", "total_current_assets"), ("cashflow", "capex")):
            write_csv(os.path.join(self.root, "data", "big", name + ".csv"), [
                {"fiscal_year": year, "fiscal_period": "H1", "period_end": "%d-06-30" % year, key: v}
                for year, v in ((2024, "2"), (2025, ""))])
        gaps = C.financial_gaps(self.root)
        self.assertEqual({(g["field"], g["cadence"]) for g in gaps}, {("capex", "半年"), ("total_current_assets", "半年")})


if __name__ == "__main__":
    unittest.main()
