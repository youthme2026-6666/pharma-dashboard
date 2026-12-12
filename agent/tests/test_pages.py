"""第 2 阶段：横向比较表。不访问网络。"""
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agent.core import pages as PG  # noqa: E402
from agent.core import registry as RG  # noqa: E402
from agent.core import site as SITE  # noqa: E402


def _embedded(doc, i):
    m = re.search(r'<script id="%s" type="application/json">(.*?)</script>' % i, doc, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = RG.load(ROOT)
        cls.gl = SITE.load_glossary(ROOT)
        cls.shown = [c for c in cls.reg["companies"] if c.get("status") in ("active", "onboarding")
                     and PG.has_data(os.path.join(ROOT, "data", c["id"]))]

    def test_compare_has_every_company_with_data(self):
        doc = PG.render_compare(ROOT, self.reg, os.path.join(ROOT, "data"), self.gl, "2026-12-01", SITE.currency_yi,
                                {c["id"]: "../c/%s/" % c["id"] for c in self.shown})
        data = _embedded(doc, "cp-data")
        self.assertEqual({c["id"] for c in data["companies"]}, {c["id"] for c in self.shown})
        for c in data["companies"]:
            self.assertEqual(c["href"], "../c/%s/" % c["id"])
            self.assertTrue(c["unit_yi"].startswith("亿"))
        with open(os.path.join(ROOT, "agent", "web", "cp.js"), encoding="utf-8") as f:
            js = f.read()
        for k in set(re.findall(r"lab\('([a-z_0-9]+)'\)", js) + re.findall(r"\{ k: '([a-z_]+)'", js)):
            self.assertIn(k, self.gl["terms"], k)

    def test_site_has_compare_page(self):
        """首页有横向比较入口；比较表里有页面的公司链接到公司页。金字塔子进程很慢，这里换成空目录。"""
        with tempfile.TemporaryDirectory() as tmp:
            old = SITE.PYRAMID_DIR
            SITE.PYRAMID_DIR = "no_such_dir"
            try:
                info = SITE.build(ROOT, os.path.join(tmp, "site"), self.reg, "2026-12-06")
            finally:
                SITE.PYRAMID_DIR = old
            self.assertIn("compare/index.html", info["pages"])
            with open(os.path.join(tmp, "site", "index.html"), encoding="utf-8") as f:
                self.assertIn('href="compare/"', f.read())
            with open(os.path.join(tmp, "site", "compare", "index.html"), encoding="utf-8") as f:
                data = _embedded(f.read(), "cp-data")
            live = {c["id"] for c in data["companies"] if c["href"]}
            self.assertIn("lly", live)
            for p in info["pages"]:
                if p.startswith("c/"):
                    self.assertIn(p.split("/")[1], live)

if __name__ == "__main__":
    unittest.main()


class HomeSummary(unittest.TestCase):
    """首页卡片：最近一期没有列营收时仍用最近一期，不退回到早年列过营收的旧期间。"""

    def _summary(self, rows):
        from agent.core import schema as S
        d = tempfile.mkdtemp()
        cid = "x"
        os.makedirs(os.path.join(d, cid))
        cols = S.PERIOD + S.INCOME
        with open(os.path.join(d, cid, "income.csv"), "w", encoding="utf-8", newline="") as f:
            import csv
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k, "") for k in cols})
        return SITE.summary(d, {"id": cid})

    @staticmethod
    def row(fy, fp, end, revenue, op):
        return {"fiscal_year": fy, "fiscal_period": fp, "period_start": end[:8] + "01", "period_end": end, "months": "3",
                "currency": "USD", "unit": "millions", "basis": "reported", "source": "test", "revenue": revenue,
                "operating_income": op, "net_income": op, "net_income_parent": op}

    def test_latest_period_without_revenue(self):
        s = self._summary([self.row("2022", "Q4", "2022-12-31", "0", "-30"), self.row("2026", "Q3", "2026-09-30", "", "-50")])
        self.assertEqual(s["period"], "2026 Q3")
        self.assertIsNone(s["revenue"])
        self.assertIsNone(s["yoy"])
        self.assertIsNone(s["op_margin"])
        html_ = SITE._card({"id": "x", "name_zh": "测试", "name_en": "Test", "status": "active", "listings": []}, s)
        self.assertIn("2026 Q3", html_)
        self.assertIn("<dd>—</dd>", html_)

    def test_latest_period_with_revenue(self):
        s = self._summary([self.row("2025", "Q3", "2025-09-30", "10", "-5"), self.row("2026", "Q3", "2026-09-30", "12", "-6")])
        self.assertEqual(s["period"], "2026 Q3")
        self.assertAlmostEqual(s["yoy"], 0.2)
        self.assertAlmostEqual(s["op_margin"], -0.5)

    def test_huge_operating_margin_not_meaningful(self):
        # Beam 2026 年三季度：营收 0.307、营业亏损 141.322，比率 −46,033% → 不适用
        s = self._summary([self.row("2026", "Q3", "2026-09-30", "0.307", "-141.322")])
        self.assertIsNone(s["op_margin"])
        self.assertTrue(s["op_margin_nm"])
        html_ = SITE._card({"id": "x", "name_zh": "测试", "name_en": "Test", "status": "active", "listings": []}, s)
        self.assertIn("不适用", html_)
        self.assertNotIn("46033", html_)
        # −664%（Recursion）还在界限内，照常显示
        s = self._summary([self.row("2026", "Q3", "2026-09-30", "18.552", "-123.2")])
        self.assertFalse(s["op_margin_nm"])
        self.assertAlmostEqual(s["op_margin"], -123.2 / 18.552)
