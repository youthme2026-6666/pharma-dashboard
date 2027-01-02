"""分产品收入在公司页按原报告期间展示，测试不访问网络或修改数据。"""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from agent.core import pagedata, schema

ROOT = Path(__file__).resolve().parents[2]


def record(fp, name, value, **more):
    return dict(fiscal_year="2025", fiscal_period=fp, months=schema.FISCAL_PERIODS[fp],
                period_end="2025-06-30" if fp == "H1" else "2025-12-31",
                axis="product", member=name, name_en=name, value=value, unit="millions",
                currency="USD", basis="reported", source="test", **more)


class ProductTemplate(unittest.TestCase):
    def page(self, products):
        with tempfile.TemporaryDirectory() as root:
            def save(key, rows):
                with open(Path(root, key + ".csv"), "w", encoding="utf-8", newline="") as f:
                    out = csv.DictWriter(f, fieldnames=schema.FILES[key], extrasaction="ignore")
                    out.writeheader()
                    out.writerows(rows)

            save("income", [record(fp, "", None, revenue=rev)
                            for fp, rev in (("Q4", 30), ("H1", 65), ("FY", 110))])
            save("segments", products)
            co = dict(id="demo", name_en="Demo", name_zh="示例", source="sec")
            page = pagedata.company_page(root, co, {})
            html = (ROOT / "page/index.html").read_text(encoding="utf-8")
            return page, pagedata.apply_subs(html, page["subs"])

    def test_fy_is_visible_even_when_income_is_quarterly(self):
        page, body = self.page([record("FY", "New®", 109), record("FY", "Small", 1)])
        self.assertEqual(page["profile"]["product_mode"], "y")
        self.assertEqual(page["profile"]["product_names"], {"New®": "New", "Small": "Small"})
        self.assertEqual(page["profile"]["product_periods"], ["2025"])
        self.assertEqual({r["quarter"] for r in page["rows"]["product_revenue"]}, {"2025"})
        self.assertNotIn('data-param="hg" data-value="q"', body)
        self.assertIn('data-draw="heat"', body)
        # 只有两项产品：版图就是热力图里那两行，不生成（docs/page-design.md F）
        self.assertNotIn('id="tree"', body)
        # 全页一个期间：产品没有自己的期间下拉。只有合计、没有美国 / 国际拆分的产品也画走势（page/contract.json 的 product.curve）。
        # 两个产品在同一个分组：分组就是营收合计，公司营收板块没有可拆的，不生成收入构成（当期各产品在产品版图）
        self.assertNotIn('data-draw="productperiod"', body)
        self.assertIn('data-draw="pchart"', body)
        self.assertNotIn('id="mix"', body)
        self.assertIsNone(page["subs"].get("cv-area"))
        self.assertIn("营收合计", page["subs"]["tv-area"])

    def test_period_specific_denominator(self):
        page, _ = self.page([record("H1", "A", 65), record("FY", "A", 110)])
        self.assertEqual(page["profile"]["product_mode"], "h")
        self.assertEqual({r["quarter"]: r["revenue"] for r in page["rows"]["product_revenue"]},
                         {"2025H1": 65, "2025": 110})
        for changed in (dict(currency="EUR"), dict(period_end="2025-06-29"), dict(value=10)):
            page, _ = self.page([dict(record("H1", "A", 65), **changed)])
            self.assertIsNone(page["rows"]["product_revenue"][0]["revenue"])

    def test_balance_snapshots_only_align_on_matching_end_date(self):
        half = dict(fiscal_year="2026", fiscal_period="H1", period_end="2026-06-30", total_assets=80)
        quarter = dict(quarter="2026Q2", period_end="2026-06-30")
        self.assertEqual(pagedata.balance_rows([half], stmt=[quarter])[0]["quarter"], "2026Q2")
        self.assertEqual(pagedata.balance_rows([half], stmt=[dict(quarter, period_end="2026-06-28")]), [])

    def test_empty_modules_not_generated_and_duplicates(self):
        # 2026-12-14 起：没有产品明细时产品三块、收入构成、增长拆分整块不生成（以前放空卡片或塞利润表片段，与利润表重复）
        page, body = self.page([])
        self.assertIsNone(page["profile"]["product_mode"])
        for anchor in ("mix", "heat", "product", "tree", "growth"):
            self.assertNotIn('id="%s"' % anchor, body)
        self.assertNotIn('data-draw="heat"', body)
        self.assertNotIn("无法绘制热力图", body)          # 不再有空卡片（“数据说明”里照样写明尚未收录分产品收入）
        self.assertNotIn("无法按收入大小绘制产品版图", body)
        with self.assertRaisesRegex(ValueError, "产品重复"):
            pagedata.product_rows([record("FY", "A", 2)] * 2, {})

    @unittest.skipUnless(shutil.which("node"), "requires Node.js")
    def test_periods_and_comparison_bases(self):
        js = """
const assert = require('node:assert/strict');
const fn = {};
global.dash = {calc(k, definition) { fn[k] = definition.fn; }};
require('./page/calcs.js');
const r = (quarter, total, product='A', revenue=total) => ({ quarter, product, total, area:'Other', revenue });
const lookup = (rows, p, product='A') => rows.find(x => x.period===p && x.product===product);
const metrics = fn.product_metrics([
  r('2024H1', 7), r('2024H2', 13), r('2024', 20),
  r('2025H1', 14), r('2025H2', 25), r('2025', 40), r('2026H1', 21)
], [{year:'2026', months:6}]);
const products = fn.product_p(metrics);
assert.equal(lookup(products,'2025').total,40); // 年报优先，既不叠加半年也不以半年和覆盖全年
assert.equal(lookup(products,'2025').yoy,1);
assert.equal(lookup(products,'2026').yoy,0.5);
assert.equal(lookup(products,'2025H1').qoq,0.0769);
assert.equal(fn.area_p(metrics).find(r=>r.period==='2025').total,40);
assert.equal(fn.series_p(metrics).find(r=>r.period==='2025').total,40);
assert.equal(fn.mix_p(products,[]).find(r=>r.period==='2025').focus_share,1);
const unmatched = fn.product_p(fn.product_metrics([r('2023',3,'Tiny',null),r('2025',0.01,'Tiny')],[]));
assert.equal(unmatched.length,2);
assert.equal(unmatched[0].share,null);
assert.equal(unmatched[1].total,0.01);
assert.equal(unmatched[1].yoy,null);
const mixed = fn.product_p(fn.product_metrics([r('2025H1',7),r('2025H2',9),r('2025Q1',3),r('2025Q2',4)],[]));
assert.equal(lookup(mixed,'2025').total,16);
assert.equal(lookup(mixed,'2025H1').months,6);
assert.equal(lookup(mixed,'2025Q2').months,3);
const balance = [{quarter:'2026Q2', period_end:'2026-06-30',total_assets:77}];
const mismatch = [{year:'2026', period_end:'2026-09-30', months:9}];
assert(!fn.bs_lines(balance,mismatch).some(r=>r.kind==='y'));
assert(!fn.bs_kpi(balance,mismatch).some(r=>r.kind==='y'));
const gaps = fn.product_p(fn.product_metrics([r('2024Q1',6),r('2024Q3',10),r('2025Q1',7),r('2025Q2',8)],[
  {year:'2024',months:6},{year:'2025',months:6}
]));
assert(!lookup(gaps,'2024'));
assert.equal(lookup(gaps,'2025').total,15);
assert.equal(lookup(gaps,'2025').yoy,null);
assert.equal(lookup(gaps,'2024Q3').qoq,null);
assert.equal(fn.product_p(fn.product_metrics([{...r('2024Q1',6),placeholder:true}],[])).length,0);
// 收入项的类型（segments.csv 的 kind）放在 item_kind；kind 是频率，热力图、产品走势、期间切换都按它筛
const typed = fn.product_p(fn.product_metrics([{...r('2025Q1',5),kind:'product',scheme:'s1'},
  {...r('2025Q1',95,'Other'),kind:'residual',scheme:'s1'}],[]));
assert.equal(typed.length,1);
assert.equal(typed[0].kind,'q');
assert.equal(typed[0].item_kind,'product');
"""
        subprocess.run(["node", "-e", js], cwd=ROOT, check=True)

    def test_current_company_members_are_selectable(self):
        glossary = json.loads((ROOT / "agent/glossary.json").read_text(encoding="utf-8"))
        for path in sorted((ROOT / "data").glob("*/segments.csv")):
            with self.subTest(company=path.parent.name), path.open(encoding="utf-8", newline="") as f:
                actual = [r for r in csv.DictReader(f) if r["axis"] == "product" and r["value"]]
                names = {}
                rows, _ = pagedata.product_rows(actual, glossary["areas"], names)
                self.assertEqual({r["member"] for r in actual}, set(names))
                self.assertEqual(len(rows), len(actual))
                self.assertEqual({r["product"] for r in rows}, set(names.values()))
