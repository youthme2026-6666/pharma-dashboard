"""通用公司页面：统一格式数据换算成礼来页面的数据集（agent/core/pagedata.py），以及页面文字替换。不访问网络。"""
import csv
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agent.core import pagedata as PD  # noqa: E402
from agent.core import schema as S  # noqa: E402
from agent.core.site import build as build_site, load_glossary  # noqa: E402

def load_registry():
    with open(os.path.join(ROOT, "companies", "registry.json"), encoding="utf-8") as f:
        return json.load(f)


CO = {"id": "demo", "name_en": "Demo Pharma", "name_zh": "示例制药", "listings": [{"exchange": "NYSE", "code": "DEMO"}],
      "source": "sec", "currency": "USD", "fiscal_year_end_month": 12, "status": "active", "categories": ["big_pharma_us"], "batch": 1}


def write_csv(path, cols, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in cols})


def make_company(d):
    """2025 全年 + 2025Q1~Q4 + 2026Q1~Q2；两个产品（一个改过名、带商标符号），两个地区（2026Q2 的地区对不上营收）。"""
    os.makedirs(d, exist_ok=True)
    base = {"currency": "USD", "unit": "millions", "basis": "reported", "source": "test"}
    inc, seg, bal = [], [], []
    quarters = [("2025", "Q1", "2025-03-31", 100), ("2025", "Q2", "2025-06-30", 110), ("2025", "Q3", "2025-09-30", 120),
                ("2025", "Q4", "2025-12-31", 130), ("2026", "Q1", "2026-03-31", 140), ("2026", "Q2", "2026-06-30", 150)]
    for fy, fp, end, rev in quarters:
        # 营业成本 30%，研发 20，SG&A 15，摊销 5（不在任何一栏，由营业利润倒算出来），营业外 −2，税 10%
        op = rev * 0.7 - 20 - 15 - 5
        pt = op - 2
        inc.append(dict(base, fiscal_year=fy, fiscal_period=fp, period_end=end, months=3, revenue=rev, cost_of_sales=rev * 0.3,
                        gross_profit=rev * 0.7, rnd=20, sga=15, operating_income=op, pretax_income=pt, income_tax=pt * 0.1,
                        net_income=pt * 0.9, eps_diluted=1.0, shares_diluted=100))
        name_a = "Alpha®" if fy == "2025" else "Alpha"
        seg.append(dict(base, fiscal_year=fy, fiscal_period=fp, period_end=end, months=3, axis="product", member="Alpha", name_en=name_a,
                        name_zh="阿尔法", group="Oncology" if fp != "Q1" else "", value=rev * 0.6))
        seg.append(dict(base, fiscal_year=fy, fiscal_period=fp, period_end=end, months=3, axis="product", member="OtherNotItemized",
                        name_en="Other (not itemized)", name_zh="其他", group="", value=rev * 0.4))
        us = rev * 0.5 if end != "2026-06-30" else rev * 0.9
        seg.append(dict(base, fiscal_year=fy, fiscal_period=fp, period_end=end, months=3, axis="geography", member="US", name_en="UNITED STATES",
                        name_zh="美国", group="", value=us))
        seg.append(dict(base, fiscal_year=fy, fiscal_period=fp, period_end=end, months=3, axis="geography", member="NonUs", name_en="Rest of world - total revenue",
                        name_zh="美国以外", group="", value=rev * 0.5))
        bal.append(dict(base, fiscal_year=fy, fiscal_period=fp, period_end=end, cash_and_sti=50, receivables=20, inventories=10,
                        total_current_assets=100, total_assets=300, total_current_liabilities=60, total_debt=90, total_liabilities=200, total_equity=100))
    fy_rev = 100 + 110 + 120 + 130
    fy_op = fy_rev * 0.7 - 4 * 40
    inc.append(dict(base, fiscal_year="2025", fiscal_period="FY", period_end="2025-12-31", months=12, revenue=fy_rev, cost_of_sales=fy_rev * 0.3,
                    gross_profit=fy_rev * 0.7, rnd=80, sga=60, operating_income=fy_op, pretax_income=fy_op - 8, income_tax=(fy_op - 8) * 0.1,
                    net_income=(fy_op - 8) * 0.9, eps_diluted=4.0, shares_diluted=100))
    write_csv(os.path.join(d, "income.csv"), S.FILES["income"], inc)
    write_csv(os.path.join(d, "segments.csv"), S.FILES["segments"], seg)
    write_csv(os.path.join(d, "balance.csv"), S.FILES["balance"], bal)
    write_csv(os.path.join(d, "cashflow.csv"), S.FILES["cashflow"], [])


class TestPageData(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.d = os.path.join(self.tmp, "data", "demo")
        make_company(self.d)
        self.g = load_glossary(ROOT)
        self.p = PD.company_page(self.d, CO, self.g)
        self.rows = self.p["rows"]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_income(self):
        qs = self.rows["income_statement"]
        self.assertEqual([r["quarter"] for r in qs], ["2025Q1", "2025Q2", "2025Q3", "2025Q4", "2026Q1", "2026Q2"])
        for r in qs:
            # 倒算的其他营业费用让利润表配平：毛利 − 研发 − SG&A − 其他营业费用 = 营业利润
            self.assertAlmostEqual(r["gross_margin"] - r["rnd"] - r["msa"] - r["other_opex"], r["operating_income"], places=6)
            self.assertAlmostEqual(r["other_opex"], 5, places=6)
            self.assertAlmostEqual(r["other_net"], -2, places=6)
            self.assertEqual(r["diluted_shares_k"], 100000)
        ann = {(r["year"], r["months"]): r for r in self.rows["income_annual"]}
        self.assertEqual(set(ann), {("2025", 12), ("2026", 6), ("2025", 6)})
        self.assertEqual(ann[("2025", 12)]["eps_diluted"], 4.0)        # 全年用公司公布的数
        self.assertEqual(ann[("2026", 6)]["revenue"], 290)               # 年初至今 = 已公布季度之和
        self.assertIsNone(ann[("2026", 6)]["eps_diluted"])              # 相加得出的没有每股收益
        self.assertEqual(ann[("2025", 6)]["revenue"], 210)               # 上年相同季度之和，用于同比

    def test_products_and_areas(self):
        pr = self.rows["product_revenue"]
        names = {r["product"] for r in pr}
        self.assertEqual(names, {"Alpha", "Other (not itemized)"})       # 商标符号去掉，改名前后合并成一个产品
        self.assertTrue(all(r["area"] == "Oncology" for r in pr if r["product"] == "Alpha"))  # 分组取最近一期
        rev = {r["quarter"]: r["revenue"] for r in self.rows["income_statement"]}
        for q in rev:
            self.assertAlmostEqual(sum(r["total"] for r in pr if r["quarter"] == q), rev[q], places=6)
        self.assertEqual(self.p["profile"]["areas"], ["Oncology", "Other"])
        self.assertEqual(self.p["profile"]["area_zh"]["Oncology"], "肿瘤")

    def test_regions(self):
        pv = self.rows["price_volume"]
        self.assertNotIn("2026Q2", {r["quarter"] for r in pv})           # 各地区之和对不上营收的季度不用
        self.assertEqual({r["region"] for r in pv}, {"United States", "Rest of world", "Total Revenue"})
        for q in {r["quarter"] for r in pv}:
            here = [r for r in pv if r["quarter"] == q]
            total = [r["revenue"] for r in here if r["region"] == "Total Revenue"][0]
            self.assertAlmostEqual(sum(r["revenue"] for r in here if r["region"] != "Total Revenue"), total, places=6)
        years = {(r["year"], r["months"]) for r in self.rows["price_volume_annual"]}
        self.assertEqual(years, {("2025", 12)})                          # 2026 上半年有一个季度对不上，不出年初至今
        self.assertEqual(self.p["profile"]["region_zh"]["United States"], "美国")

    def test_balance(self):
        b = self.rows["balance_sheet"][-1]
        self.assertEqual(b["quarter"], "2026Q2")
        self.assertEqual(b["cash_and_sti"] + b["accounts_receivable"] + b["inventories"] + b["other_current_assets"], b["total_current_assets"])
        self.assertEqual(b["total_current_assets"] + b["other_noncurrent_assets"], b["total_assets"])
        self.assertEqual(b["other_current_liabilities"] + b["other_noncurrent_liabilities"], b["total_liabilities"])
        self.assertIsNone(b["ppe"])                                      # 没披露的留空，不填 0
        self.assertEqual(b["total_debt"], 90)

    def test_subs(self):
        with open(os.path.join(ROOT, "page", "index.html"), encoding="utf-8") as f:
            page = f.read()
        body = PD.apply_subs(page, self.p["subs"])
        text = re.sub(r"<style>.*?</style>", "", body, flags=re.S)        # 样式里的注释不算页面文字
        self.assertNotIn("礼来", text)
        self.assertNotIn("替尔泊肽", text)
        self.assertIn("示例制药财务看板", body)
        self.assertNotIn('data-co="growth"', body)                      # 没有价格/销量拆分，整块删掉
        self.assertNotIn('data-co="eps-ng"', body)
        self.assertNotIn('class="ly-take"', body)                       # 页头不再有“当期主要收入项占比”
        for param in ("tg", "hg", "bg"):                                 # 收入趋势、产品热力图、资产负债结构趋势都能切季度 / 年度
            self.assertIn('data-param="%s" data-value="y">年度</button>' % param, body)
        self.assertEqual(body.count("<article"), body.count("</article>"))
        self.assertEqual(body.count("<section"), body.count("</section>"))
        with self.assertRaises(KeyError):
            PD.apply_subs(page, {"no-such-key": "x"})

    def test_half_year_cny_without_products(self):
        """港股：只有半年报、人民币、没有产品拆分——期间写成 2026H1，金额单位换成“亿元”，产品相关的卡片整块不出现。"""
        d = os.path.join(self.tmp, "data", "hk")
        os.makedirs(d)
        base = {"currency": "CNY", "unit": "millions", "basis": "reported", "source": "test"}
        inc = []
        for fy, fp, end, months, rev in (("2025", "H1", "2025-06-30", 6, 100), ("2025", "H2", "2025-12-31", 6, 120), ("2025", "FY", "2025-12-31", 12, 220),
                                         ("2026", "H1", "2026-06-30", 6, 150)):
            inc.append(dict(base, fiscal_year=fy, fiscal_period=fp, period_end=end, months=months, revenue=rev, cost_of_sales=rev * 0.2,
                            gross_profit=rev * 0.8, pretax_income=rev * 0.3, income_tax=rev * 0.05, net_income=rev * 0.25))
        write_csv(os.path.join(d, "income.csv"), S.FILES["income"], inc)
        write_csv(os.path.join(d, "balance.csv"), S.FILES["balance"], [dict(base, fiscal_year="2026", fiscal_period="H1", period_end="2026-06-30",
                  cash_and_sti=50, total_current_assets=100, total_assets=300, total_current_liabilities=60, total_liabilities=200, total_equity=100)])
        with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"currency": "CNY"}, f)
        co = dict(CO, id="hk", source="hkex", currency="CNY", listings=[{"exchange": "HKEX", "code": "01801"}])
        p = PD.company_page(d, co, self.g)
        self.assertEqual([r["quarter"] for r in p["rows"]["income_statement"]], ["2025H1", "2025H2", "2026H1"])
        self.assertEqual({(r["year"], r["months"]) for r in p["rows"]["income_annual"]}, {("2025", 12), ("2026", 6), ("2025", 6)})
        self.assertEqual(p["rows"]["balance_sheet"][0]["quarter"], "2026H1")
        self.assertTrue(p["profile"]["half"])
        self.assertEqual(p["profile"]["currency_zh"], "元")
        self.assertEqual(p["replace"], [("美元", "元")])
        self.assertEqual({r["product"] for r in p["rows"]["product_revenue"]}, {"营收合计"})   # 趋势图画总营收
        # 没有数据的模块整卡删掉（不再放“暂未收录”的空卡片）；卡片里的替换项随卡片一起去掉
        for key in ("mix-card", "heat-card", "tree-card", "product-card", "tv-seg"):
            self.assertIsNone(p["subs"][key], key)
        for key in ("mix", "heat", "products", "focus"):
            self.assertNotIn(key, p["subs"])
        self.assertIn("港交所披露易", p["subs"]["notes"])
        self.assertIn("半年", p["subs"]["eyebrow"])
        with open(os.path.join(ROOT, "page", "index.html"), encoding="utf-8") as f:
            body = PD.apply_subs(f.read(), p["subs"])        # 热力图整张删掉时，里面的“半年”替换不能报错
        self.assertNotIn('data-param="hg"', body)
        self.assertIn('data-param="bg" data-value="q" data-co="bg-q">半年</button>', body)
        self.assertIn("一个半年末", body)

    def test_site_links_every_page(self):
        reg = load_registry()
        reg["companies"] = [dict(CO)] + [dict(c, status="planned") for c in reg["companies"]]
        info = build_site(ROOT, os.path.join(self.tmp, "_site"), reg, "2026-12-06", data_root=os.path.join(self.tmp, "data"))
        self.assertEqual([p for p in info["pages"] if p == "index.html" or p.startswith("c/")], ["index.html", "c/demo/index.html"])
        self.assertEqual(info["problems"], [])
        with open(os.path.join(self.tmp, "_site", "index.html"), encoding="utf-8") as f:
            self.assertIn('href="c/demo/"', f.read())
        with open(os.path.join(self.tmp, "_site", "c", "demo", "index.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertIn("window.__COMPANY__", page)
        self.assertIn("<title>示例制药财务看板 · Demo Pharma</title>", page)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "_site", "c", "demo", "data", "income.csv")))

    def test_failed_page_is_not_linked(self):
        reg = load_registry()
        reg["companies"] = [dict(CO)] + [dict(c, status="planned") for c in reg["companies"]]
        # 收入构成文件坏了（缺 member 列）：页面生成出错，记进 problems，首页卡片不加链接
        with open(os.path.join(self.d, "segments.csv"), "w", encoding="utf-8") as f:
            f.write("fiscal_year,fiscal_period,axis,value\n2026,Q1,product,5\n")
        info = build_site(ROOT, os.path.join(self.tmp, "_site"), reg, "2026-12-06", data_root=os.path.join(self.tmp, "data"))
        self.assertEqual([p for p in info["pages"] if p == "index.html" or p.startswith("c/")], ["index.html"])
        self.assertIn("demo 的页面没有生成", info["problems"][0])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "_site", "c", "demo")))
        with open(os.path.join(self.tmp, "_site", "index.html"), encoding="utf-8") as f:
            self.assertNotIn('href="c/demo/"', f.read())
        # 还没有数据：不生成页面
        os.remove(os.path.join(self.d, "income.csv"))
        info = build_site(ROOT, os.path.join(self.tmp, "_site"), reg, "2026-12-06", data_root=os.path.join(self.tmp, "data"))
        self.assertEqual([p for p in info["pages"] if p == "index.html" or p.startswith("c/")], ["index.html"])
        self.assertIn("还没有数据", info["problems"][0])


if __name__ == "__main__":
    unittest.main()



class SourceAndCards(unittest.TestCase):
    """2026-12-14：会计口径的判断与没有数据的模块。"""
    def test_domestic_filer_with_archive_link_is_gaap(self):
        co = dict(id="x", source="sec")
        rows = [{"source": "SEC 10-Q 0001193125-25-266882；补录核对 https://www.sec.gov/Archives/edgar/data/1/2.htm"}]
        self.assertEqual(PD._source_key(co, "/nonexistent/data/x", rows), "sec")
        release = [{"source": "https://www.sec.gov/Archives/edgar/data/1776985/0001/bnt_2023q1ex99x1.htm（上年同期比较数）"}]
        self.assertEqual(PD._source_key(co, "/nonexistent/data/x", release), "sec_release")

    def test_no_revenue_company(self):
        subs = {"tv-seg": None, "trend-note": "x", "mix": None, "products": None, "heat": None}
        out = PD.card_subs(has_revenue=False, has_products=False, has_mix=False, has_prv=False, subs=subs)
        for k in ("trend-card", "flow-card", "mix-card", "heat-card", "tree-card", "product-card", "growth-card", "kpi-rev", "kpi-gross", "kpi-op"):
            self.assertIsNone(out[k], k)
        self.assertIn('data-k="rnd_yi"', out["kpi-rnd"])
        self.assertEqual(subs, {})      # 被删卡片里的替换项先去掉，apply_subs 才不会找不到元素
        with open(os.path.join(ROOT, "page", "index.html"), encoding="utf-8") as f:
            body = PD.apply_subs(f.read(), out)
        for gone in ('id="trend"', 'id="flow"', 'id="heat"', 'id="tree"', 'id="product"', 'id="growth"', 'id="kpi-revenue"', 'id="kpi-op"'):
            self.assertNotIn(gone, body)
        self.assertIn('研发投入', body)


class MemberWords(unittest.TestCase):
    """同名收入项靠成员键区分时，页面上不出现 XBRL 风格的键。"""
    def test_member_words(self):
        from agent.core.pagedata import member_words
        self.assertEqual(member_words("SubscriptionServicesVeevaVault", "Veeva Vault"), "Subscription services")
        self.assertEqual(member_words("ProfessionalServicesVeevaVault", "Veeva Vault"), "Professional services")
        self.assertEqual(member_words("USMember", "Consumables"), "US")
        self.assertEqual(member_words("耗材", "耗材"), "耗材")


class SameSuffixUnderTwoNames(unittest.TestCase):
    """两个名字下拆出同样的词（Veeva Vault 和 Veeva CRM 都有 Subscription services）不算撞名，照样用拆出来的词。"""
    def test_names(self):
        from agent.core import pagedata as PD
        rows = []
        for member, name, v in (("SubscriptionServicesVeevaVault", "Veeva Vault", 10), ("ProfessionalServicesVeevaVault", "Veeva Vault", 2),
                                ("SubscriptionServicesVeevaCrm", "Veeva CRM", 8), ("ProfessionalServicesVeevaCrm", "Veeva CRM", 1)):
            rows.append({"fiscal_year": "2026", "fiscal_period": "Q1", "period_end": "2026-04-30", "months": "3", "axis": "product",
                         "member": member, "name_en": name, "name_zh": "", "group": "", "kind": "line", "scheme": "product.line.1",
                         "value": str(v), "currency": "USD", "unit": "millions", "basis": "reported", "source": "SEC 10-Q x"})
        names = {}
        PD.product_rows(rows, {}, names=names)
        self.assertEqual(sorted(names.values()), ["Veeva CRM · Professional services", "Veeva CRM · Subscription services",
                                                  "Veeva Vault · Professional services", "Veeva Vault · Subscription services"])
