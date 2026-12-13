"""报表期间、跨表口径、显示和空值保护。数字均为测试用例，无需网络。"""
import csv
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from agent.core import pagedata as PD
from agent.core import schema
from agent.core.run import shrinkage

ROOT = Path(__file__).resolve().parents[2]


def period(fp, end, value, **extra):
    return dict(fiscal_year="2025", fiscal_period=fp, period_end=end, months=schema.FISCAL_PERIODS[fp],
                currency="USD", revenue=value, **extra)


class FinancialIntegrity(unittest.TestCase):
    def test_overlapping_product_names_keep_their_divisions(self):
        q = dict(period("Q1", "2025-03-31", 12), axis="product", name_en="Consumables")
        records = [dict(q, member="A", group="Diagnostics", value=5),
                   dict(q, member="B", group="Sequencing", value=7)]
        rows, _ = PD.product_rows(records, {})
        self.assertEqual({r["area"]: r["total"] for r in rows}, {"Diagnostics": 5, "Sequencing": 7})
        self.assertEqual(len({r["product"] for r in rows}), 2)
        rows, _ = PD.product_rows([dict(r, group="") for r in records], {})
        self.assertEqual({r["product"] for r in rows}, {"Consumables · A", "Consumables · B"})

    def test_direct_eps_and_no_ytd_across_gaps(self):
        q1 = period("Q1", "2025-03-31", 10, eps_diluted=0.1)
        q2 = period("Q2", "2025-06-30", 12, eps_diluted=0.1)
        half = period("H1", "2025-06-30", 22, eps_diluted=0.19)
        self.assertEqual(PD.income_rows([q1])[1][0]["eps_diluted"], 0.1)
        self.assertIsNone(PD.income_rows([q1, q2])[1][0]["eps_diluted"])
        self.assertEqual(PD.income_rows([q1, q2, half])[1][0]["eps_diluted"], 0.19)
        q3 = period("Q3", "2025-09-30", 13)
        self.assertFalse(PD.income_rows([q1, q3])[1])
        full = PD.income_rows([q1, q2, q3, period("Q4", "2025-12-31", 14)])[1]
        self.assertEqual([r["months"] for r in full], [12])

    def test_temporary_equity_is_separate(self):
        base = period("Q1", "2025-03-31", 1, total_assets=100, total_current_liabilities=20,
                      temporary_equity=7, total_equity=54)
        for case in (base, dict(base, total_liabilities=39)):
            row = PD.balance_rows([case])[0]
            self.assertEqual(row["total_liabilities"], 39)
            self.assertEqual(row["temporary_equity"], 7)
            self.assertEqual(row["other_noncurrent_liabilities"], 19)

    def test_original_cadence_and_dimensions(self):
        with tempfile.TemporaryDirectory() as root:
            def write(name, rows):
                with open(Path(root) / (name + ".csv"), "w", encoding="utf-8", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=schema.FILES[name], extrasaction="ignore")
                    w.writeheader()
                    w.writerows(rows)
            h1 = period("H1", "2025-06-30", 10)
            fy = period("FY", "2025-12-31", 23)
            write("income", [h1, fy])
            write("segments", [dict(r, axis=a, member="A", name_en="Sales", value=r["revenue"],
                                    source="filing", basis="reported") for r, a in
                               [(h1, "geography"), (h1, "product"), (fy, "product"), (fy, "segment")]])
            co = dict(id="sample", name_en="Sample", name_zh="示例", source="hkex")
            page = PD.company_page(root, co, {})
            self.assertEqual([r["quarter"] for r in page["rows"]["price_volume"]], ["2025H1"] * 2)
            recs = page["profile"]["filings"]["segments"]
            self.assertEqual({(r["fp"], r["axis"]) for r in recs},
                             {("H1", "geography"), ("H1", "product"), ("FY", "product"), ("FY", "segment")})
            self.assertTrue(all(r["src"] == "filing" for r in recs))
            self.assertNotIn("分产品收入还没有读取", page["subs"]["notes"])
            self.assertFalse(any(r["quarter"].startswith("2025Q") for r in page["rows"]["product_revenue"]))

    def test_prevent_lost_period_or_disclosure(self):
        row = dict(fiscal_year=2025, fiscal_period="FY", income_tax=0, after_tax_items=2)
        seg = dict(fiscal_year=2025, fiscal_period="FY", axis="product", member="old", value="0")
        old = dict(income=[row], segments=[seg])
        self.assertEqual(shrinkage(old, dict(income=[row], segments=[dict(seg, member="new")])), ([], []))
        hard, _ = shrinkage(old, dict(income=[dict(row, income_tax="")], segments=[]))
        self.assertEqual(len(hard), 2)

    @unittest.skipUnless(shutil.which("node"), "需要 Node.js 运行页面计算")
    def test_javascript_periods(self):
        js = """
const assert = require('node:assert/strict');
const calc = {};
global.dash = {calc(name, def) { calc[name] = def.fn; }};
require('./page/calcs.js');
const q = [{quarter:'2024H2',revenue:50},{quarter:'2025H1',revenue:60,income_tax:2,after_tax_items:3}];
const half = calc.is_lines(q, []).filter(r => r.period === '2025H1');
assert.equal(half.find(r=>r.line==='revenue').qoq,0.2);
assert.equal(half.find(r=>r.line==='after_tax_items').value,3);
assert.equal(calc.is_lines([{quarter:'2025Q1',net_income:-1}],[])[0].pct_rev,null);
assert(!calc.cost_flow(q,[]).some(r=>r.period==='2024H2' && r.item==='income_tax'));
const periods=[{quarter:'2025Q3',period_end:'2025-09-30',months:3,cfo:30,buybacks:1},
               {quarter:'2025FY',period_end:'2025-12-31',months:12,cfo:101,cumulative:1}];
const annual=[{year:'2025',months:12,period_end:'2025-12-31',revenue:200}];
const cf=calc.cf(periods,[],annual);
assert.equal(cf.length,2);
assert.equal(cf[1].cfo,101);
assert.equal(cf[1].buybacks,null);
assert.equal(calc.cf(periods.slice(0,1),[],annual)[1].cfo,null);
"""
        subprocess.run(["node", "-e", js], cwd=ROOT, check=True)
