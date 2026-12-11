"""覆盖情况（agent/core/coverage.py）：有 / 来源里没有 / 缺 三类分清楚。不访问网络。"""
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
        self.assertEqual(rows["大药企"]["geography"][0], "na")                     # 申报里有拆分、只是没有地区：来源里没有
        self.assertEqual((rows["大药企"]["pipe"], rows["大药企"]["events"]), (3, 1))
        self.assertEqual(rows["小生物"]["product"], ("na", "营收很少"))
        self.assertEqual(rows["中国药企"]["product"], ("gap", "排队等抄表 1 份"))
        self.assertEqual(rows["只在催化剂"]["product"][1], "看板里没有这家公司")
        self.assertEqual(rows["只在催化剂"]["events"], 0)                           # 业绩发布日不算读出 / 审批
        md = C.markdown(list(rows.values()))
        self.assertIn("排队等 GPT / Claude 抄表的报告：1 份", md)
        self.assertIn("| 大药企 BIG | sec | 2025 Q4 | ✓ 2025FY |", md)


if __name__ == "__main__":
    unittest.main()
