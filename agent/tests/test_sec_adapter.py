"""美股适配器（agent/adapters/sec.py、sec_facts.py、sec_xbrl.py）。不访问网络：
固定样本在 agent/tests/fixtures/sec/，是 SEC 真实返回的数据（companyfacts、申报清单、代码清单、10-K/10-Q 的 XBRL 实例和链接库）
裁剪出来的：companyfacts 只留映射用到的科目和 2020 年中以后的数，实例只留本期的收入、营业成本事实和用到的上下文、成员标签。"""
import csv
import datetime as dt
import glob
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agent.adapters import sec as A  # noqa: E402
from agent.adapters import sec_backfill  # noqa: E402
from agent.adapters import sec_facts as F  # noqa: E402
from agent.adapters import sec_xbrl as X  # noqa: E402
from agent.adapters.base import Context, Result  # noqa: E402
from agent.core import registry as RG  # noqa: E402
from agent.core import run as CR  # noqa: E402
from agent.core import schema as S  # noqa: E402
from agent.core.segment_names import public_zh, copy_download  # noqa: E402
from agent.pipeline.sec import SecError  # noqa: E402

FIX = os.path.join(ROOT, "agent", "tests", "fixtures", "sec")


class CurrentAssetReconciliation(unittest.TestCase):
    def test_use_current_securities_and_reject_mismatches(self):
        row = dict(period_end="2022-06-30", cash="265.623", cash_and_sti="1200",
                   total_current_assets="1179.89", source="SEC 10-Q 0000950170-22-015755",
                   currency="USD", unit="millions")
        data = dict(cash=265623, marketable_securities=900492, prepaid_and_other=13775,
                    total_current_assets=1179890, period_end=row["period_end"],
                    url="https://www.sec.gov/Archives/edgar/data/1745999/000095017022015755/beam-20220630.htm")
        archive = dict(rows=[data], table="Consolidated Balance Sheets / Current assets", unit="USD thousands")
        fixed, = A.current_asset_changes([row], "1745999", archive)
        self.assertEqual((fixed["short_term_investments"], fixed["cash_and_sti"]), (900.492, 1166.115))
        self.assertEqual(A.current_asset_changes([fixed], "1745999", archive), [])
        for changed in (dict(source="SEC 10-Q 0000950170-22-015756"), dict(cash_and_sti="1198"),
                        dict(short_term_investments="901"), dict(currency="EUR"), dict(cash=266)):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                A.current_asset_changes([dict(row, **changed)], "1745999", archive)
        for wrong in (dict(archive, unit="USD millions"), dict(archive, rows=[dict(data, prepaid_and_other=13770)]),
                      dict(archive, rows=[data, data])):
            with self.assertRaises(ValueError):
                A.current_asset_changes([row], "1745999", wrong)


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def row(rows, fy, fp):
    return [r for r in rows if r["fiscal_year"] == fy and r["fiscal_period"] == fp][0]


def load_filing(folder):
    d = os.path.join(FIX, folder)
    with open(glob.glob(d + "/*_htm.xml")[0], "rb") as f:
        inst = X.Instance(f.read())
    labels, children = {}, {}
    for pat, fn in (("_lab.xml", X.parse_labels), ("_def.xml", X.parse_definitions)):
        p = glob.glob(d + "/*" + pat)
        if p:
            with open(p[0], "rb") as f:
                if pat == "_lab.xml":
                    labels = fn(f.read())
                else:
                    children = fn(f.read())
    return inst, labels, children


class FakeSEC:
    """把 SEC 的网址对应到固定样本。没有样本的申报目录当作空目录（没有 XBRL 实例）。"""
    CF = {59478: "lly_companyfacts.json", 318154: "amgn_companyfacts.json", 353278: "nvo_companyfacts.json"}
    SUB = {318154: "amgn_submissions.json", 353278: "nvo_submissions.json"}

    def __init__(self):
        self.requests = []
        self.folders = {}
        for ij in glob.glob(os.path.join(FIX, "*", "index.json")):
            name = fixture(os.path.relpath(ij, FIX))["directory"]["name"]
            self.folders[name.rstrip("/").split("/")[-1]] = os.path.dirname(ij)

    def get(self, url, ttl=None):
        self.requests.append(url)
        m = re.search(r"/Archives/edgar/data/\d+/(\d+)/(.+)$", url)
        if m:
            d = self.folders.get(m.group(1))
            if d is None:
                return b'{"directory": {"item": []}}'
            with open(os.path.join(d, m.group(2)), "rb") as f:
                return f.read()
        return json.dumps(self.json(url)).encode()

    def json(self, url, ttl=None):
        if not url.endswith("index.json") or "/Archives/" not in url:
            self.requests.append(url)
        if url.endswith("company_tickers.json"):
            return fixture("company_tickers.json")
        m = re.search(r"CIK(\d{10})\.json$", url)
        if m and "/submissions/" in url and int(m.group(1)) in self.SUB:
            return fixture(self.SUB[int(m.group(1))])
        if m and "/companyfacts/" in url and int(m.group(1)) in self.CF:
            return fixture(self.CF[int(m.group(1))])
        if "/Archives/" in url:
            return json.loads(self.get(url).decode())
        raise SecError("样本里没有：%s" % url)


class FakeGPT:
    available = True

    def __init__(self, data):
        self.data, self.usage, self.calls = data, {"calls": 0, "input_tokens": 0, "output_tokens": 0, "web_searches": 0}, []

    def respond(self, instructions, user_input, **kw):
        self.calls.append(json.loads(user_input))
        self.usage["calls"] += 1
        return {"data": self.data(self.calls[-1]) if callable(self.data) else self.data}


class TestStatements(unittest.TestCase):
    """companyfacts -> 三张表。"""

    def test_lilly_matches_verified_data(self):
        """礼来：SEC 标准科目算出的数与 data/lly 里已核对的数一致（这就是适配器 backtest 的标准答案）。"""
        built = F.build_statements(F.Facts(fixture("lly_companyfacts.json")), 2021)
        rows, tols = F.split_tol(built.rows)
        for name in ("income", "balance", "cashflow"):
            self.assertEqual(S.problems(name, rows[name]), [], name)
        ref = {n: read_csv(os.path.join(ROOT, "data", "lly", n + ".csv")) for n in ("income", "balance")}
        cmp = F.compare_reference(rows, tols, ref)
        self.assertEqual(cmp["mismatches"], [])
        self.assertGreater(cmp["core_compared"], 200)
        q1 = row(rows["income"], "2021", "Q1")
        self.assertEqual((q1["revenue"], q1["gross_profit"]), (6805.6, 4927.0))     # 毛利 = 营收 − 营业成本（礼来没单列）
        self.assertAlmostEqual(q1["operating_income"], 1155.3, places=6)          # 营业利润 = 税前利润 − 营业外收支合计
        q4 = row(rows["income"], "2024", "Q4")
        fy, = [r for r in rows["income"] if r["fiscal_year"] == "2024" and r["fiscal_period"] == "FY"]
        nine = sum(row(rows["income"], "2024", q)["revenue"] for q in ("Q1", "Q2", "Q3"))
        self.assertEqual(q4["basis"], "derived")
        self.assertAlmostEqual(q4["revenue"], fy["revenue"] - nine, places=6)
        self.assertIn(" − ", q4["source"])
        self.assertIsNone(q4["eps_diluted"])           # 第四季度每股收益不能相减得到，10-K 没单列就留空
        cash = row(rows["cashflow"], "2024", "Q2")
        self.assertEqual(cash["basis"], "derived")     # 现金流单季 = 年初至今相减
        self.assertAlmostEqual(cash["fcf"], cash["cfo"] - cash["capex"], places=6)

    def test_temporary_equity(self):
        """夹层权益：负债和权益合计 − 负债 − 权益 的差额恰好是申报里列出的可赎回少数股东权益时，记为 temporary_equity，资产负债表配平；
        差额对不上任何列出的项目时仍然报错（不放宽核对）。真实案例：GE 医疗、查尔斯河、Ultragenyx、Recursion、Tempus AI。"""
        cf = json.loads(json.dumps(fixture("lly_companyfacts.json")))
        g = cf["facts"]["us-gaap"]
        end = "2026-09-30"
        le = {f["accn"]: f for f in g["LiabilitiesAndStockholdersEquity"]["units"]["USD"] if f["end"] == end}
        eq = {f["accn"]: f for f in g["StockholdersEquity"]["units"]["USD"] if f["end"] == end}
        g["Liabilities"] = {"label": "Liabilities", "units": {"USD": [dict(le[a], val=le[a]["val"] - eq[a]["val"] - 100000000) for a in le]}}
        g["RedeemableNoncontrollingInterestEquityCarryingAmount"] = {"label": "Redeemable NCI", "units": {"USD": [dict(le[a], val=100000000) for a in le]}}
        built = F.build_statements(F.Facts(cf), 2021)
        rows, _ = F.split_tol(built.rows)
        b = [r for r in rows["balance"] if r["period_end"] == end][0]
        self.assertEqual(b["temporary_equity"], 100.0)
        self.assertAlmostEqual(b["total_assets"], b["total_liabilities"] + b["temporary_equity"] + b["total_equity"], places=6)
        self.assertEqual(S.problems("balance", rows["balance"]), [])
        self.assertEqual([e for e in built.errors if end in e], [])
        self.assertTrue(all(r.get("temporary_equity") is None for r in rows["balance"] if r["period_end"] != end))
        # 差额解释不了：报错
        g["RedeemableNoncontrollingInterestEquityCarryingAmount"]["units"]["USD"] = [dict(le[a], val=70000000) for a in le]
        built = F.build_statements(F.Facts(cf), 2021)
        self.assertTrue(any(end in e and "资产 " in e for e in built.errors))

    def test_cost_of_sales_consistent_with_reported_gross(self):
        """原文列了毛利、第一个候选的营业成本对不上时，换用同一份申报里能让 营收 − 营业成本 = 毛利 的科目（Illumina：CostOfRevenue 含摊销）。"""
        cf = json.loads(json.dumps(fixture("lly_companyfacts.json")))
        g = cf["facts"]["us-gaap"]
        q = lambda tag: [f for f in g[tag]["units"]["USD"] if f.get("start") == "2026-07-01" and f["end"] == "2026-09-30"]  # noqa: E731
        rev, cogs = q("Revenues")[0], q("CostOfGoodsAndServicesSold")[0]
        g["CostOfRevenue"] = {"label": "Cost of revenue", "units": {"USD": [dict(cogs, val=cogs["val"] + 50000000)]}}
        g["GrossProfit"] = {"label": "Gross profit", "units": {"USD": [dict(rev, val=rev["val"] - cogs["val"] - 50000000)]}}
        rows, _ = F.split_tol(F.build_statements(F.Facts(cf), 2021).rows)
        r = row(rows["income"], "2026", "Q3")
        self.assertAlmostEqual(r["cost_of_sales"], (cogs["val"] + 50000000) / 1e6, places=6)
        self.assertAlmostEqual(r["revenue"] - r["cost_of_sales"], r["gross_profit"], places=6)
        self.assertEqual(S.problems("income", [r]), [])

    def test_fiscal_calendars(self):
        """财年：美敦力截至 4 月、Veeva 截至 1 月、强生 52/53 周（2022 财年截至 2023-01-01）。"""
        for cid, fy, end in (("mdt", "2026", "2026-04-24"), ("veev", "2026", "2026-01-31"), ("jnj", "2022", "2023-01-01")):
            built = F.build_statements(F.Facts(fixture("%s_companyfacts.json" % cid)), 2021)
            rows, _ = F.split_tol(built.rows)
            r = row(rows["income"], fy, "FY")
            self.assertEqual(r["period_end"], end, cid)
            self.assertEqual(S.problems("income", rows["income"]), [], cid)
        mdt = F.split_tol(F.build_statements(F.Facts(fixture("mdt_companyfacts.json")), 2021).rows)[0]["income"]
        self.assertEqual(row(mdt, "2027", "Q1")["period_end"], "2026-07-31")     # 2027 财年第一季度（截至 2026 年 7 月）
        self.assertEqual(row(mdt, "2022", "Q1")["period_start"], "2021-05-01")
        self.assertEqual(A.nominal_month("2023-01-01"), 12)
        self.assertEqual(A.nominal_month("2026-04-24"), 4)

    def test_restatements_and_after_tax_items(self):
        """强生剥离消费者健康业务后，2022 用首次申报口径，2023 用重述口径，原文所得税及终止经营损益均保留。
        2023Q3 比较列见 https://www.sec.gov/Archives/edgar/data/200406/000020040624000096/jnj-20240929.htm
        """
        built = F.build_statements(F.Facts(fixture("jnj_companyfacts.json")), 2021)
        rows, _ = F.split_tol(built.rows)
        self.assertEqual(S.problems("income", rows["income"]), [])
        self.assertEqual(built.errors, [])
        self.assertEqual(row(rows["income"], "2022", "Q1")["revenue"], 23426.0)      # 首次申报（含消费者健康）
        self.assertEqual(row(rows["income"], "2022", "FY")["revenue"], 94943.0)
        self.assertEqual(row(rows["income"], "2023", "Q1")["revenue"], 20894.0)      # 重述后（不含）
        q3 = row(rows["income"], "2023", "Q3")
        self.assertEqual(q3["net_income"], 26028.0)
        self.assertEqual((q3["pretax_income"], q3["income_tax"], q3["after_tax_items"]), (5217, 908, 21719))
        self.assertIn("终止经营损益", q3["source"])
        for fp, tax, items in (("Q1", -796, 423), ("Q2", 930, -232), ("Q4", 694, -83), ("FY", 1736, 21827)):
            r = row(rows["income"], "2023", fp)
            self.assertEqual((r["income_tax"], r["after_tax_items"]), (tax, items))
        for bad in (None, -21719, 21600, "NaN", "bad"):
            self.assertTrue(S.problems("income", [dict(q3, after_tax_items=bad)]))
        self.assertTrue(S.problems("income", [dict(q3, income_tax=None)]))
        text = " ".join(built.notes)
        self.assertIn("2022 财年在年中有重述", text)
        self.assertIn("单列核实的税后项目：2023 Q1", text)
        self.assertEqual(row(rows["income"], "2022", "FY")["period_end"], "2023-01-01")

    def test_after_tax_requires_disclosed_items(self):
        row = F._row_base(2025, "Q1", "2025-01-01", "2025-03-31", 3, "USD", "reported", "SEC")
        vals = {"pretax_income": F.Value(200), "income_tax": F.Value(30), "net_income": F.Value(185),
                "_discontinued": F.Value(25), "_equity_method": F.Value(-10)}
        errors = []
        result = F._fill_income(dict(row), vals, [], errors)
        self.assertEqual(errors, [])
        self.assertEqual(result["after_tax_items"], 15)
        self.assertIn("权益法投资", result["source"])
        # 只有净利润差额，缺少对应项目时，必须拦截。
        result = F._fill_income(dict(row), dict(vals, _equity_method=None), [], errors)
        self.assertTrue(errors)
        self.assertIsNone(result.get("after_tax_items"))

    def test_offline_tax_recovery_requires_same_source_and_numbers(self):
        cf = fixture("jnj_companyfacts.json")
        co = {"id": "jnj", "source": "sec", "name_zh": "强生", "name_en": "Johnson & Johnson"}
        with tempfile.TemporaryDirectory() as tmp:
            ctx = Context(tmp, {})
            ctx.save_state(co["id"], {"cik": "0000200406", "form_type": "10-K"})
            store = CR.UnifiedStore(ctx.data_dir(co["id"]))
            built = F.build_statements(F.Facts(cf))
            rows, _ = F.split_tol(built.rows)
            for r in rows["income"]:
                if r.pop("after_tax_items", None) is not None:
                    r["income_tax"] = None
                    r["source"] = r["source"].split("；税后单列项目：")[0]
            store.replace("income", rows["income"])
            store.save()
            self.assertNotIn("after_tax_items", store.dump("income"))
            self.assertEqual(CR.UnifiedStore(store.dir).upsert("income", rows["income"]), 0)
            with self.assertRaises(ValueError):
                sec_backfill.proposals(co, ctx, dict(cf, cik=1))
            q3 = row(store.rows["income"], "2023", "Q3")
            for key, bad in (("source", "SEC 10-Q 0000000000-24-000001"), ("rnd", "100")):
                orig = q3[key]
                q3[key] = bad
                store.save()
                with self.assertRaises(ValueError):
                    sec_backfill.proposals(co, ctx, cf)
                q3[key] = orig
            store.save()
            result = Result("jnj")
            result.rows["income"] = sec_backfill.proposals(co, ctx, cf)
            self.assertEqual(len(result.rows["income"]), 5)
            CR.apply(co, result, ctx)
            self.assertTrue(result.ok)
            self.assertEqual(sec_backfill.proposals(co, ctx, cf), [])
            self.assertIn("after_tax_items", CR.UnifiedStore(store.dir).dump("income"))

    def test_rounding_units(self):
        self.assertAlmostEqual(F.rounding_unit(6805600000), 0.1)
        self.assertAlmostEqual(F.rounding_unit(2225000000), 1.0)
        self.assertAlmostEqual(F.rounding_unit(943711000), 0.001)
        self.assertAlmostEqual(F.rounding_unit(1.49, "per_share"), 0.01)
        self.assertEqual(F.fiscal_label("2023-01-01"), 2022)
        self.assertEqual(F.fiscal_label("2026-01-31"), 2026)

    def test_reference_comparison_flags_differences(self):
        """回测确实能发现不一致：把已核对数据改掉一个数，比较结果里要有它。"""
        built = F.build_statements(F.Facts(fixture("lly_companyfacts.json")), 2021)
        rows, tols = F.split_tol(built.rows)
        ref = {n: read_csv(os.path.join(ROOT, "data", "lly", n + ".csv")) for n in ("income", "balance")}
        r = row(ref["income"], "2023", "Q2")
        r["revenue"] = str(float(r["revenue"]) + 5)
        cmp = F.compare_reference(rows, tols, ref)
        self.assertEqual(len(cmp["mismatches"]), 1)
        self.assertIn("2023 Q2 revenue", cmp["mismatches"][0])


class TestOperatingFromCalc(unittest.TestCase):
    """原文没单列营业利润（强生、默沙东、辉瑞、百时美施贵宝）时，按申报的计算链接库推算。
    样本 opcalc/ 是手写的小申报（不是 SEC 真实数据）：税前利润 = 营收 − 成本费用合计 + 利息收入 − 利息费用，
    成本费用合计里含公司自定义的“其他（收益）扣除净额”（营业外）和“其他营业费用”（营业内）；另有所得税附注里的“境内 + 境外”。"""

    def load(self):
        d = os.path.join(FIX, "opcalc")
        with open(os.path.join(d, "xco-20260930_htm.xml"), "rb") as f:
            inst = X.Instance(f.read())
        with open(os.path.join(d, "xco-20260930_lab.xml"), "rb") as f:
            labels = X.parse_labels(f.read())
        with open(os.path.join(d, "xco-20260930_cal.xml"), "rb") as f:
            calc = X.parse_calculations(f.read())
        return inst, labels, calc

    def test_derives_and_checks_each_period(self):
        inst, labels, calc = self.load()
        got, nonop = X.operating_from_calc(inst, calc, labels)
        # 10000 − 3000 − 2500 − 2000 − 200（其他营业费用留在营业利润里）
        self.assertAlmostEqual(got[("2026-07-01", "2026-09-30")] / 1e6, 2300.0)
        self.assertAlmostEqual(got[("2026-01-01", "2026-09-30")] / 1e6, 6900.0)    # 成本费用合计没有数：用组成项之和
        self.assertNotIn(("2025-07-01", "2025-09-30"), got)       # 组成项之和 1700 ≠ 税前利润 1800：不推算
        self.assertEqual(nonop, ["us-gaap:InterestExpenseNonoperating", "us-gaap:InvestmentIncomeInterest",
                                 "xco:OtherIncomeDeductionsNet"])

    def test_tax_note_alone_is_not_used(self):
        inst, labels, calc = self.load()
        only_tax = {r: t for r, t in calc.items() if "IncomeTaxes" in r}
        self.assertEqual(X.operating_from_calc(inst, only_tax, labels), ({}, []))

    def test_nonoperating_labels(self):
        lab = lambda t: {"x:A": {"http://www.xbrl.org/2003/role/label": t}}
        self.assertTrue(X.is_nonoperating("x:A", lab("Other (income)/expense, net")))
        self.assertTrue(X.is_nonoperating("x:A", lab("Other income (deductions) — net")))
        self.assertTrue(X.is_nonoperating("x:A", lab("Interest income and other")))
        self.assertTrue(X.is_nonoperating("x:A", lab("Total nonoperating income")))
        self.assertFalse(X.is_nonoperating("x:A", lab("Other operating expense, net")))
        self.assertFalse(X.is_nonoperating("x:A", lab("Restructuring and other charges")))
        self.assertFalse(X.is_nonoperating("us-gaap:OtherCostAndExpenseOperating", {}))
        self.assertTrue(X.is_nonoperating("us-gaap:OtherNonoperatingIncomeExpense", {}))

    def test_extract_operating_downloads_calc(self):
        sec = FakeSEC()
        got, nonop = A.extract_operating(sec, 1, "0000000001-26-000001")
        self.assertAlmostEqual(got[("2026-07-01", "2026-09-30")] / 1e6, 2300.0)
        self.assertTrue(any(u.endswith("_cal.xml") for u in sec.requests))

    def test_statement_marks_derived(self):
        """强生不列营业利润：申报里推算的数只用在同一份申报的那一行，出处注明“推算”，第四季度 = 全年 − 9 个月也注明。"""
        facts = F.Facts(fixture("jnj_companyfacts.json"))
        built = F.build_statements(facts, 2021)
        rows, _ = F.split_tol(built.rows)
        self.assertIsNone(row(rows["income"], "2025", "Q3")["operating_income"])
        extra = {}
        for p in ("Q3", "9M", "FY"):
            u = built.used[("2025", p)]
            pt = facts.pick(F.INCOME_MAP[7][1], (u["start"], u["end"]), "latest", u["accn"])
            extra.setdefault(u["accn"], {})[(u["start"], u["end"])] = (pt[0] + 500e6, "money")
        for accn, periods in extra.items():
            facts.add_instance(accn, "", "", {"calc:OperatingIncomeLoss": periods})
        built = F.build_statements(facts, 2021)
        rows, _ = F.split_tol(built.rows)
        q3, q4 = row(rows["income"], "2025", "Q3"), row(rows["income"], "2025", "Q4")
        self.assertAlmostEqual(q3["operating_income"], q3["pretax_income"] + 500)
        self.assertAlmostEqual(q4["operating_income"], q4["pretax_income"])          # 两边都 +500，相减抵掉
        self.assertIn("营业利润为推算", q3["source"])
        self.assertIn("营业利润为推算", q4["source"])
        self.assertNotIn("营业利润为推算", row(rows["income"], "2025", "Q1")["source"])
        self.assertIn("营业利润为推算", " ".join(built.notes))
        self.assertEqual(S.problems("income", rows["income"]), [])


class TestGroupHarmonize(unittest.TestCase):
    """收入构成分组跨期间统一（sec.harmonize_groups）。"""

    @staticmethod
    def rows(spec):
        out = []
        for fy, fp, end, member, group in spec:
            out.append({"fiscal_year": fy, "fiscal_period": fp, "period_end": end, "axis": "product", "member": member,
                        "name_en": member, "group": group, "value": 1.0})
        return out

    def test_renamed_groups_and_member_case(self):
        """美敦力：事业部改名（旧组的产品后来都归到同一个新组）；成员名只差大小写的统一成最近的写法。"""
        rows = self.rows([
            ("2021", "Q1", "2020-07-31", "CardiacRhythmandHeartFailure", "Cardiac & Vascular Group"),
            ("2021", "Q1", "2020-07-31", "CoronaryandStructuralHeart", "Cardiac & Vascular Group"),
            ("2022", "Q1", "2021-07-30", "CardiacRhythmAndHeartFailure", "Cardiovascular"),
            ("2022", "Q1", "2021-07-30", "Neuromodulation", "Neuroscience"),
            ("2021", "Q1", "2020-07-31", "Neuromodulation", "Restorative Therapies Group"),
        ])
        notes = A.harmonize_groups(rows, pharma=False)
        self.assertEqual({r["group"] for r in rows if r["member"].lower().startswith("cardiac")}, {"Cardiovascular"})
        self.assertEqual([r["group"] for r in rows if r["member"] == "CoronaryandStructuralHeart"], ["Cardiovascular"])
        self.assertEqual({r["member"] for r in rows if r["member"].lower().startswith("cardiac")}, {"CardiacRhythmAndHeartFailure"})
        self.assertEqual({r["group"] for r in rows if r["member"] == "Neuromodulation"}, {"Neuroscience"})
        self.assertIn("Cardiac & Vascular Group → Cardiovascular", " ".join(notes))

    def test_pharma_switching_schemes_keeps_areas_only(self):
        """百时美施贵宝：同一产品时而归治疗领域、时而归“在售产品 / 增长组合”——只留治疗领域，其余等 GPT 归类。"""
        rows = self.rows([
            ("2021", "FY", "2021-12-31", "Opdivo", "Oncology"),
            ("2022", "Q3", "2022-09-30", "Opdivo", "In-Line Products"),
            ("2025", "Q1", "2025-03-31", "Opdivo", "Growth Portfolio"),
            ("2025", "Q1", "2025-03-31", "Cobenfy", "Growth Portfolio"),
        ])
        A.harmonize_groups(rows, pharma=True)
        self.assertEqual({r["group"] for r in rows if r["member"] == "Opdivo"}, {"Oncology"})
        self.assertEqual([r["group"] for r in rows if r["member"] == "Cobenfy"], [""])

    def test_pharma_consistent_own_groups_kept(self):
        """吉利德一直按 HIV / 丙肝分组：不动。"""
        rows = self.rows([("2021", "Q1", "2021-03-31", "Biktarvy", "HIV"), ("2026", "Q1", "2026-03-31", "Biktarvy", "HIV"),
                          ("2026", "Q1", "2026-03-31", "Trodelvy", "Oncology")])
        self.assertEqual(A.harmonize_groups(rows, pharma=True), [])
        self.assertEqual({r["group"] for r in rows if r["member"] == "Biktarvy"}, {"HIV"})

    def test_case_variants_in_same_period_not_merged(self):
        rows = self.rows([("2026", "Q1", "2026-03-31", "Xa", "G"), ("2026", "Q1", "2026-03-31", "XA", "G")])
        A.harmonize_groups(rows, pharma=False)
        self.assertEqual(sorted(r["member"] for r in rows), ["XA", "Xa"])


class TestSwappedLabels(unittest.TestCase):
    """同一期两个成员的英文名互换（sec.fix_swapped_labels）：薛定谔 2026 年第 1、2 季的 10-Q 把 EMEA、APAC 标反了。"""

    @staticmethod
    def rows(names_by_period):
        return [{"fiscal_year": fy, "fiscal_period": fp, "axis": "geography", "member": m, "name_en": n}
                for (fy, fp), names in names_by_period for m, n in names.items()]

    def test_swap_is_undone(self):
        ok = {"APAC": "APAC", "EMEA": "EMEA", "US": "United States"}
        rows = self.rows([(("2025", "Q3"), ok), (("2025", "FY"), ok), (("2026", "Q1"), {"APAC": "EMEA", "EMEA": "APAC", "US": "United States"}),
                          (("2026", "Q3"), ok)])
        got = A.fix_swapped_labels(rows)
        self.assertEqual(sorted(x[2] for x in got), ["APAC", "EMEA"])
        self.assertTrue(all(r["name_en"] == r["member"] or r["member"] == "US" for r in rows))

    def test_plain_rename_kept(self):
        # 只有一个成员换了叫法，或换成的名字没人用：不动
        rows = self.rows([(("2025", "Q3"), {"A": "Alpha", "B": "Beta"}), (("2025", "FY"), {"A": "Alpha", "B": "Beta"}),
                          (("2026", "Q1"), {"A": "Beta", "B": "Beta"}), (("2026", "Q2"), {"A": "Gamma", "B": "Beta"})])
        self.assertEqual(A.fix_swapped_labels(rows), [])


class TestMemberRenames(unittest.TestCase):
    """成员改科目名（sec.member_renames / apply_renames）：Ionis 把 Eplontersen 改成 WAINUA、改正拼错的 WainusRoyalties。"""

    @staticmethod
    def filing(filed, per, members):
        return {"filed": filed, "period_end": per.split("|")[1], "periods": {per: {"product": [
            "x", "us-gaap:Revenue", sum(v for _, _, v in members),
            [[m, "ions:%sMember" % m, lab, "", v, 0.0005, "reported"] for m, lab, v in members]]}}}

    def filings(self):
        fy22 = "2022-01-01|2022-12-31"
        return {
            "a": self.filing("2023-02-22", fy22, [("EplontersenJointDevelopmentRevenue", "Eplontersen Joint Development Revenue", 76.787),
                                                   ("Pifeltro", "Pifeltro", 5.0), ("Spinraza", "SPINRAZA", 200.0)]),
            "b": self.filing("2024-02-21", fy22, [("WainuaJointDevelopmentRevenue", "WAINUA Joint Development Revenue", 76.787),
                                                   ("AllianceRevenueKoselugo", "Alliance revenue - Koselugo", 5.0), ("Spinraza", "SPINRAZA", 200.0)]),
            "c": self.filing("2025-10-29", "2025-07-01|2025-09-30", [("WainusRoyalties", "WAINUA Royalties", 13.32)]),
            "d": self.filing("2026-11-09", "2025-07-01|2025-09-30", [("WainuaRoyalties", "WAINUA Royalties", 13.32)]),
        }

    def test_renames_need_same_value_and_label(self):
        ren = A.member_renames(self.filings())["product"]
        self.assertEqual(ren["EplontersenJointDevelopmentRevenue"], "WainuaJointDevelopmentRevenue")
        self.assertEqual(ren["WainusRoyalties"], "WainuaRoyalties")
        self.assertNotIn("Pifeltro", ren)              # 数碰巧一样、名字完全不同：不是改名

    def test_rename_cycle_is_stable(self):
        """史赛克：OtherOrthopaedics → OrthopaedicsandSpine/OtherOrthopaedics → 又改回去。接到最近还在用的名字，每次运行都一样。"""
        per = "2024-01-01|2024-03-31"
        fl = {"a": self.filing("2024-05-01", per, [("OtherOrthopaedics", "Other Orthopaedics", 97.0)]),
              "b": self.filing("2025-05-01", per, [("OrthopaedicsandSpine/OtherOrthopaedics", "Other Orthopaedics", 97.0)]),
              "c": self.filing("2026-05-01", per, [("OtherOrthopaedics", "Other Orthopaedics", 97.0)])}
        got = A.member_renames(fl)
        self.assertEqual(got.get("product"), {"OrthopaedicsandSpine/OtherOrthopaedics": "OtherOrthopaedics"})

    def test_apply_renames(self):
        rows = [{"fiscal_year": "2022", "fiscal_period": "FY", "period_end": "2022-12-31", "axis": "product",
                 "member": "EplontersenJointDevelopmentRevenue", "name_en": "Eplontersen Joint Development Revenue", "group": ""},
                {"fiscal_year": "2023", "fiscal_period": "FY", "period_end": "2023-12-31", "axis": "product",
                 "member": "WainuaJointDevelopmentRevenue", "name_en": "WAINUA Joint Development Revenue", "group": ""}]
        merged = A.apply_renames(rows, {"product": {"EplontersenJointDevelopmentRevenue": "WainuaJointDevelopmentRevenue"}})
        self.assertEqual(merged, [("product", "WainuaJointDevelopmentRevenue", ["EplontersenJointDevelopmentRevenue"])])
        self.assertEqual({(r["member"], r["name_en"]) for r in rows}, {("WainuaJointDevelopmentRevenue", "WAINUA Joint Development Revenue")})

    def test_both_names_in_same_period_not_merged(self):
        rows = [{"fiscal_year": "2022", "fiscal_period": "FY", "period_end": "2022-12-31", "axis": "product", "member": m,
                 "name_en": m, "group": ""} for m in ("Old", "New")]
        self.assertEqual(A.apply_renames(rows, {"product": {"Old": "New"}}), [])
        self.assertEqual(sorted(r["member"] for r in rows), ["New", "Old"])

    def test_label_members_uses_group_of_longest_name(self):
        """改名前后 GPT 各归过一次类（WAINUA Royalties：旧写法 罕见病、新写法 心血管代谢）：用覆盖期间多的那个。"""
        run = object.__new__(A.Run)
        run.state = {"names_zh": {"product|WainuaRoyalties": "WAINUA 特许权使用费"},
                     "product_groups": {"WainusRoyalties": "Rare Disease", "WainuaRoyalties": "Cardiometabolic Health"}}
        run.co, run.cid = {"categories": ["rna"], "name_en": "Ionis"}, "ions"
        run.seg = {"filings": {k: v for k, v in self.filings().items() if k in "cd"}}
        from agent.core import llmq
        run.ctx = type("C", (), {"gpt": None, "llm": lambda self, cid, kind: llmq.Responder("/nonexistent", cid, None, queue=False)})()
        run.res = type("R", (), {"notes": [], "warnings": []})()
        rows = [{"fiscal_year": "2025", "fiscal_period": q, "period_end": e, "axis": "product", "member": "WainusRoyalties",
                 "name_en": "WAINUA Royalties", "group": "", "name_zh": ""} for q, e in (("Q1", "2025-03-31"), ("Q2", "2025-06-30"))]
        rows.append({"fiscal_year": "2025", "fiscal_period": "Q3", "period_end": "2025-09-30", "axis": "product",
                     "member": "WainuaRoyalties", "name_en": "WAINUA Royalties", "group": "", "name_zh": ""})
        run.label_members(rows)
        self.assertEqual({(r["member"], r["group"]) for r in rows}, {("WainuaRoyalties", "Rare Disease")})


class TestBreakdown(unittest.TestCase):
    """XBRL 实例 -> 收入构成。"""

    def breakdown(self, folder):
        inst, labels, children = load_filing(folder)
        out, warns, pending = X.filing_breakdown(inst, labels, children, inst.dei["DocumentPeriodEndDate"])
        return out, warns, pending

    def assertSums(self, b):
        self.assertAlmostEqual(sum(m["value"] for m in b["members"]), b["total"], delta=0.5 * (len(b["members"]) + 1))

    def test_amgen_drops_product_sales_total(self):
        out, warns, pending = self.breakdown("amgn_10q")
        b = out[("2026-07-01", "2026-09-30")]["product"]
        self.assertIn("Product sales", b["method"])
        names = {m["name"] for m in b["members"]}
        self.assertIn("Prolia", names)
        self.assertNotIn("Product sales", names)
        self.assertEqual(b["total"], 10365.0)
        self.assertSums(b)

    def test_merck_scope_partial_and_nested(self):
        """默沙东：分部口径的数不当成合并总收入；两个分部之外的收入作为“其他（未单列）”；产品挂在分部下（组 = 分部）。"""
        out, _, _ = self.breakdown("mrk_10q")
        q = out[("2026-07-01", "2026-09-30")]
        seg = {m["member"]: m for m in q["segment"]["members"]}
        self.assertEqual(seg[X.OTHER_MEMBER]["value"], 141.0)
        self.assertEqual(seg[X.OTHER_MEMBER]["basis"], "derived")
        geo = [m["name"] for m in q["geography"]["members"]]
        self.assertNotIn("Non-US", geo)
        self.assertEqual(len(geo), 7)
        keytruda = [m for m in q["product"]["members"] if m["member"] == "Keytruda"][0]
        self.assertEqual((keytruda["group"], keytruda["value"]), ("Pharmaceutical", 7771.0))
        for fam in ("segment", "geography", "product"):
            self.assertSums(q[fam])

    def test_bms_needs_judgement(self):
        """百时美施贵宝：同一产品轴上叠着几种拆法，规则拆不开——列为待判定；GPT 提议的拆法要经过数值核对才采用。"""
        out, warns, pending = self.breakdown("bmy_10q")
        self.assertNotIn("product", out[("2026-07-01", "2026-09-30")])
        item = [p for p in pending if p["period"] == ("2026-07-01", "2026-09-30")][0]
        good = ["bmy:NetProductSalesMember", "bmy:AllianceAndOtherRevenuesMember", "bmy:AllianceRevenuesMember",
                "bmy:OtherRevenuesMember", "bmy:SalesRevenueGrossMember", "bmy:GrowthBrandsMember", "bmy:LegacyBrandsMember"]
        self.assertEqual(A.verify_aggregates(item, good), (True, ""))
        self.assertFalse(A.verify_aggregates(item, good[:-1])[0])
        self.assertFalse(A.verify_aggregates(item, ["bmy:NotAMember"])[0])
        inst, labels, children = load_filing("bmy_10q")
        out2, _, pending2 = X.filing_breakdown(inst, labels, children, "2026-09-30", exclude={"product": set(good)})
        b = out2[("2026-07-01", "2026-09-30")]["product"]
        self.assertIn("Eliquis", {m["name"] for m in b["members"]})
        self.assertSums(b)

    def test_custom_axes_and_definition_hierarchy(self):
        out, _, _ = self.breakdown("beone_10k")          # 百济神州：产品名在公司自定义的 ProductNameAxis 上
        names = [m["name"] for m in out[("2025-01-01", "2025-12-31")]["product"]["members"]]
        self.assertIn("BRUKINSA", " ".join(names).upper())
        out, _, _ = self.breakdown("gild_10q")            # 吉利德：定义链接库给出层级，组 = 最近的非泛称上级（Total HIV -> HIV）
        b = out[("2026-04-01", "2026-06-30")]["product"]
        self.assertEqual(b["method"], "定义链接库的末级成员")
        biktarvy = [m for m in b["members"] if "Biktarvy" in m["name"]][0]
        self.assertEqual(biktarvy["group"], "HIV")
        out, _, _ = self.breakdown("isrg_10q")            # 直觉外科：两个“服务”成员数值相同，不算两种拆法
        self.assertEqual(len(out[("2026-07-01", "2026-09-30")]["product"]["members"]), 3)

    def test_cost_of_sales_from_product_and_service(self):
        """赛默飞：营业成本只按“产品 / 服务”两个标准成员列示、没有合计——两者相加作为营业成本。"""
        inst, _, _ = load_filing("tmo_10q")
        cogs = X.plain_facts(inst)["CostOfGoodsAndServicesSold"]
        self.assertEqual(cogs[("2026-06-28", "2026-09-26")], (7006000000.0, "money"))

    def test_find_partition_rules(self):
        lab = {}

        def mem(**kw):
            return {k: (v, 0.5, "x:%sMember" % k) for k, v in kw.items()}
        sel, how, partial = X.find_partition(mem(A=60, B=40), 100, 0.5)
        self.assertEqual((sorted(sel), partial), (["A", "B"], False))
        sel, how, _ = X.find_partition(mem(US=60, International=40, Europe=25, Japan=15), 100, 0.5, labels=lab)
        self.assertEqual(sorted(sel), ["Europe", "Japan", "US"])                   # 去掉“International”合计
        sel, how, _ = X.find_partition(mem(A=50, B=50, C=50, D=50), 100, 0.5)
        self.assertIsNone(sel)                                                    # 多种拆法，判断不了
        self.assertIn("多种拆法", how)
        sel, how, partial = X.find_partition(mem(A=80, B=15), 100, 0.5)
        self.assertTrue(partial)                                                  # 只列了一部分（95%）
        sel, how, _ = X.find_partition(mem(A=60, B=20), 100, 0.5)
        self.assertIsNone(sel)                                                    # 不到九成，不接受


class TestQ4Breakdown(unittest.TestCase):
    """第四季度收入构成 = 全年 − 9 个月；两边成员不同时，独有成员的差额合并为“其他（未单列）”，差额为负或太大就不推算。"""

    @staticmethod
    def version(total, **members):
        return ["全部成员", "us-gaap:Revenues", total, [[k, "", k, "", v, 0.5, "reported"] for k, v in members.items()]]

    def test_same_members(self):
        q4, why = A._q4_members(self.version(100, A=70, B=30), self.version(75, A=50, B=25))
        self.assertEqual(({r[0]: r[4] for r in q4}, why), ({"A": 20, "B": 5}, ""))

    def test_new_member_goes_to_other(self):
        q4, why = A._q4_members(self.version(100, A=70, B=25, C=5), self.version(75, A=50, B=25))
        got = {r[0]: r[4] for r in q4}
        self.assertEqual(got, {"A": 20, "B": 0, X.OTHER_MEMBER: 5})
        self.assertAlmostEqual(sum(got.values()), 25)
        self.assertIn("C", why)

    def test_negative_or_large_difference_is_refused(self):
        q4, why = A._q4_members(self.version(100, A=70, B=30), self.version(75, A=40, C=35))
        self.assertIsNone(q4)
        q4, why = A._q4_members(self.version(100, A=50, D=50), self.version(75, A=40, C=35))
        self.assertIsNone(q4)


class TestAdapter(unittest.TestCase):
    """适配器接口：update / backtest / check / selftest（FakeSEC 提供固定样本）。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        shutil.copytree(os.path.join(ROOT, "data", "lly"), os.path.join(self.tmp, "data", "lly"))
        os.makedirs(os.path.join(self.tmp, "state"))
        with open(os.path.join(ROOT, "agent", "config.json"), encoding="utf-8") as f:
            self.cfg = json.load(f)
        self.sec = FakeSEC()
        self.saved = A.make_client
        A.make_client = lambda ctx: self.sec
        A._REFERENCE.clear()
        self.reg = RG.load(ROOT)

    def tearDown(self):
        A.make_client = self.saved
        A._REFERENCE.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ctx(self, gpt=None):
        return Context(self.tmp, self.cfg, today=dt.date(2026, 11, 9), gpt=gpt)

    def test_update_writes_checked_rows_and_state(self):
        co = RG.get(self.reg, "amgn")
        ctx = self.ctx()
        res = A.update(co, ctx)
        self.assertTrue(res.ok, [c for c in res.checks if not c["ok"]])
        names = [c["name"] for c in res.checks]
        self.assertIn("礼来回测（解析器检验）", names)
        self.assertIn("收入构成之和 = 营收", names)
        self.assertTrue(res.replace)
        for name in ("income", "balance", "cashflow", "segments"):
            self.assertEqual(S.problems(name, res.rows[name]), [], name)
        self.assertEqual(row(res.rows["income"], "2026", "Q3")["revenue"], 10365.0)
        seg = [r for r in res.rows["segments"] if r["fiscal_year"] == "2026" and r["fiscal_period"] == "Q3" and r["axis"] == "product"]
        self.assertAlmostEqual(sum(r["value"] for r in seg), 10365.0, delta=0.5 * (len(seg) + 1))
        self.assertTrue(all(r["source"].startswith("SEC 10-Q ") for r in seg))
        CR.apply(co, res, ctx)                                   # 框架核对、写入
        self.assertTrue(res.ok, res.errors)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "data", "amgn", "segments.csv")))
        st = ctx.load_state("amgn")
        self.assertEqual((st["cik"], st["ticker"], st["form_type"]), ("0000318154", "AMGN", "10-K"))
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "state", "amgn", A.SEG_FILE)))
        self.assertEqual(A.check(co, ctx), [])
        res2 = A.update(co, ctx)                                 # 没有新申报、程序没改：不动数据
        self.assertEqual((res2.ok, res2.rows), (True, {}))
        self.assertIn("没有新的 10-K/10-Q", " ".join(l for t, ls in res2.notes for l in ls))

    def test_failed_write_does_not_advance_parser_version(self):
        co, ctx = RG.get(self.reg, "amgn"), self.ctx()
        CR.run_company(co, "auto", ctx)
        st = ctx.load_state("amgn")
        self.assertEqual(st["code_hash"], A.code_hash())
        st["code_hash"] = "previous"
        ctx.save_state("amgn", st)
        ctx.save_state("amgn", {"key": "labels-99"}, "llm/labels-99.ask.json")
        ctx.save_state("amgn", {"data": {}}, "llm/labels-99.answer.json")
        res = A.update(co, ctx)
        # 解析成功后，框架仍可能因历史少了一期而拒收。不能把新版本记为已处理。
        res.rows["income"].pop()
        CR.apply(co, res, ctx)
        self.assertFalse(res.ok)
        self.assertEqual(ctx.load_state("amgn")["code_hash"], "previous")
        self.assertTrue(ctx.load_state("amgn", "llm/labels-99.answer.json"))
        retried = CR.run_company(co, "auto", ctx)
        self.assertTrue(retried.ok and retried.rows)
        self.assertEqual(ctx.load_state("amgn")["code_hash"], A.code_hash())
        self.assertFalse(ctx.load_state("amgn", "llm/labels-99.answer.json"))

    def test_retry_only_unanswered_mappings_without_new_filing(self):
        co, ctx = RG.get(self.reg, "amgn"), self.ctx()
        tags = ["ext:test:ReceivableA", "ext:test:ReceivableB"]
        run = A.Run(co, ctx, self.sec, Result("amgn"))
        run.seg = {"filings": {"f": {"ext_labels": {t: "current receivable" for t in tags}}}}
        run.state["mapping_tried"] = {"receivables": ",".join(tags)}  # 旧版没有问也会留下标记
        facts = F.Facts({})
        facts.add_instance("f", "10-Q", "2025-04-30", {t: {(None, "2025-03-31"): (1e6, "money")} for t in tags})
        built = F.Built()
        built.rows = {"income": [], "balance": [{"period_end": "2025-03-31", "receivables": None}], "cashflow": []}
        for gpt in (None, FakeGPT({"concept": "unlisted"}), FakeGPT({})):
            ctx.gpt = gpt
            self.assertFalse(run.map_extensions(facts, built))
            self.assertEqual(run.state["pending_mapping"], ["receivables"])
        ctx.gpt = FakeGPT({"concept": ""})
        self.assertFalse(run.map_extensions(facts, built))
        self.assertNotIn("pending_mapping", run.state)
        self.assertFalse(run.map_extensions(facts, built))
        self.assertEqual(len(ctx.gpt.calls), 1)
        # 已有数据、申报未变，仍需处理上次暂缓的问题。
        self.assertTrue(CR.run_company(co, "auto", self.ctx()).ok)
        state = ctx.load_state("amgn")
        state["pending_mapping"] = ["receivables"]
        ctx.save_state("amgn", state)
        self.assertFalse(CR.run_company(co, "auto", self.ctx()).rows)
        self.assertTrue(CR.run_company(co, "auto", ctx).rows)
        self.assertNotIn("pending_mapping", ctx.load_state("amgn"))

    def test_foreign_issuer_annual_only_reads_releases(self):
        """20-F 公司走 sec_foreign：诺和诺德的 6-K 没有 XBRL，只有全年数，季度数要从业绩公告读（sec_release）；
        这里没有公告样本（discover 换成空的），数据不写、不算失败。"""
        from agent.adapters import sec_release
        old = sec_release.discover
        sec_release.discover = lambda *a, **k: []
        try:
            res = A.update(RG.get(self.reg, "nvo"), self.ctx())
        finally:
            sec_release.discover = old
        self.assertTrue(res.ok, res.errors)
        self.assertIn("业绩公告", res.skipped)
        self.assertFalse(res.rows)
        st = self.ctx().load_state("nvo")
        self.assertEqual((st["form_type"], st["taxonomy"], st["cadence"]), ("20-F", "ifrs-full", "y"))
        self.assertIn("报告币种 DKK", " ".join(l for t, ls in res.notes for l in ls))

    def test_unknown_ticker_and_network_errors_only_warn(self):
        co = dict(RG.get(self.reg, "amgn"), id="zzzz", listings=[{"exchange": "NASDAQ", "code": "ZZZZ"}])
        res = A.update(co, self.ctx())
        self.assertTrue(res.ok)
        self.assertIn("查不到 ZZZZ", " ".join(res.warnings))
        self.assertEqual(res.rows, {})

    def test_backtest_against_lilly(self):
        res = A.backtest(RG.get(self.reg, "lly"), self.ctx())
        self.assertTrue(res.ok, res.errors)
        detail = [c for c in res.checks if c["name"].startswith("礼来回测")][0]["detail"]
        self.assertIn("不一致 0 个", detail)
        res = A.backtest(RG.get(self.reg, "amgn"), self.ctx())
        self.assertTrue(res.ok, res.errors)
        self.assertTrue(self.ctx().load_state("amgn")["backtest"]["ok"])

    def test_gpt_labels_are_checked(self):
        items = [("product|Repatha", "product", "Repatha", True), ("product|Prolia", "product", "Prolia", True),
                 ("geography|US", "geography", "U.S.", False), ("product|Foo", "product", "Foo", True)]
        proposed = {"product|Repatha": {"name_zh": "瑞百安", "group": "Cardiovascular"},
                    "product|Prolia": {"name_zh": "Prolia", "group": "Bone health"},          # 组不在清单里
                    "geography|US": {"name_zh": "美国", "group": ""},
                    "product|Foo": {"name_zh": "a very long made up name that is clearly not chinese", "group": "Other"}}
        names, groups, bad = A.verify_labels(items, proposed, A.AREAS)
        self.assertEqual(names, {"geography|US": "美国"})
        self.assertEqual(groups, {"product|Repatha": "Cardiovascular", "product|Foo": "Other"})
        self.assertEqual(bad, 4)  # 三条未经核实的产品译名和一个无效分组

    def test_only_sourced_brand_names_are_published(self):
        r = dict(axis="product", member="Ozempic", name_zh="欧唐静", name_en="Ozempic", source="SEC 20-F 1", value="100")
        self.assertEqual(public_zh(r), "诺和泰")
        self.assertEqual(public_zh(dict(r, member="Zejula", name_en="ZEJULA")), "则乐")
        self.assertEqual(public_zh(dict(r, name_en="Ozempic / Rybelsus")), "")
        self.assertEqual(public_zh(dict(r, member="Kymriah", name_en="Kymriah", name_zh="可瑞达")), "")
        self.assertEqual(public_zh(dict(r, source="https://example.com", name_zh="原文")), "原文")
        src, dst = os.path.join(self.tmp, "segments.csv"), os.path.join(self.tmp, "published.csv")
        with open(src, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(r))
            w.writeheader()
            w.writerow(r)
        copy_download(src, dst)
        self.assertEqual(read_csv(src), [r])
        # 公开下载补上每项是什么（kind，这里还没定类型）和属于哪一套拆分（scheme）
        self.assertEqual(read_csv(dst), [dict(r, name_zh="诺和泰", kind="", scheme="product.other.1")])

    def test_gpt_names_and_groups_once(self):
        def answer(req):
            return {"items": [{"id": i["id"], "name_zh": "中文" + i["name"][:3],
                               "group": ("Other" if "Other" in i["name"] else "Cardiovascular") if i["need_group"] else ""}
                              for i in req["items"]]}
        gpt = FakeGPT(answer)
        ctx = self.ctx(gpt)
        res = A.update(RG.get(self.reg, "amgn"), ctx)
        self.assertTrue(res.ok, res.errors)
        seg = res.rows["segments"]
        self.assertTrue(seg and all(r["name_zh"] for r in seg if r["axis"] != "product"))
        self.assertTrue(all(not r["name_zh"] for r in seg if r["axis"] == "product" and r["member"] not in A.FIXED_ZH))
        self.assertTrue(all(r["group"] for r in seg if r["axis"] == "product"))
        calls = gpt.usage["calls"]
        CR.apply(RG.get(self.reg, "amgn"), res, ctx)
        st = ctx.load_state("amgn")
        self.assertTrue(st["product_groups"])
        self.assertFalse(any(k.startswith("product|") for k in st["names_zh"]))
        res2 = A.backtest(RG.get(self.reg, "amgn"), ctx)          # 以前判定过的直接用，不再问 GPT
        self.assertTrue(res2.ok, res2.errors)
        self.assertEqual(gpt.usage["calls"], calls)


class TestQ1NotRecast(unittest.TestCase):
    """碧迪 2026 财年：年中出售业务后，上半年、9 个月、全年改按持续经营列示，第一季度要等下一年的一季报才重述。
    新口径的 Q1 = 上半年 − 第二季度，第四季度照常推算；上一财年也用 10-K 里重述后的新口径。"""

    def facts(self):
        rev, ni = [], []

        def f(lst, start, end, val, accn, form, filed):
            lst.append({"start": start, "end": end, "val": val * 1e6, "accn": accn, "fy": 2026, "fp": "Q1", "form": form, "filed": filed})
        for lst, vals in ((rev, {"q1": 5168, "q2": 5272, "h1": 10440, "q3": 5509, "9m": 15949, "fy": 21840,
                                 "q2r": 4480, "h1r": 8813, "q3r": 4726, "9mr": 13539, "fyr": 18544,
                                 "Q1": 5252, "Q2": 4714, "H1": 9200, "Q3": 4983, "9M": 14183, "FY": 19457}),
                          (ni, {"q1": 303, "q2": 308, "h1": 611, "q3": 574, "9m": 1185, "fy": 1678,
                                "q2r": 308, "h1r": 611, "q3r": 574, "9mr": 1185, "fyr": 1678,
                                "Q1": 382, "Q2": -311, "H1": 71, "Q3": 377, "9M": 448, "FY": 1145})):
            # 2025 财年首次申报（含后来出售的业务）
            f(lst, "2024-10-01", "2024-12-31", vals["q1"], "q1-25", "10-Q", "2025-02-05")
            f(lst, "2025-01-01", "2025-03-31", vals["q2"], "q2-25", "10-Q", "2025-05-01")
            f(lst, "2024-10-01", "2025-03-31", vals["h1"], "q2-25", "10-Q", "2025-05-01")
            f(lst, "2025-04-01", "2025-06-30", vals["q3"], "q3-25", "10-Q", "2025-08-07")
            f(lst, "2024-10-01", "2025-06-30", vals["9m"], "q3-25", "10-Q", "2025-08-07")
            f(lst, "2024-10-01", "2025-09-30", vals["fy"], "k-25", "10-K", "2025-11-25")
            # 2026 财年：一季报在出售之前（上年同期没重述），之后的申报按持续经营重述上年同期
            f(lst, "2025-10-01", "2025-12-31", vals["Q1"], "q1-26", "10-Q", "2026-02-05")
            f(lst, "2024-10-01", "2024-12-31", vals["q1"], "q1-26", "10-Q", "2026-02-05")
            f(lst, "2026-01-01", "2026-03-31", vals["Q2"], "q2-26", "10-Q", "2026-05-07")
            f(lst, "2025-10-01", "2026-03-31", vals["H1"], "q2-26", "10-Q", "2026-05-07")
            f(lst, "2025-01-01", "2025-03-31", vals["q2r"], "q2-26", "10-Q", "2026-05-07")
            f(lst, "2024-10-01", "2025-03-31", vals["h1r"], "q2-26", "10-Q", "2026-05-07")
            f(lst, "2026-04-01", "2026-06-30", vals["Q3"], "q3-26", "10-Q", "2026-08-06")
            f(lst, "2025-10-01", "2026-06-30", vals["9M"], "q3-26", "10-Q", "2026-08-06")
            f(lst, "2025-04-01", "2025-06-30", vals["q3r"], "q3-26", "10-Q", "2026-08-06")
            f(lst, "2024-10-01", "2025-06-30", vals["9mr"], "q3-26", "10-Q", "2026-08-06")
            f(lst, "2025-10-01", "2026-09-30", vals["FY"], "k-26", "10-K", "2026-11-24")
            f(lst, "2024-10-01", "2025-09-30", vals["fyr"], "k-26", "10-K", "2026-11-24")
        cf = {"cik": 1, "entityName": "X", "facts": {"us-gaap": {
            "Revenues": {"label": "", "units": {"USD": rev}}, "NetIncomeLoss": {"label": "", "units": {"USD": ni}}}}}
        return F.Facts(cf)

    def test_q1_from_half_year(self):
        built = F.build_statements(self.facts(), 2025)
        rows, _ = F.split_tol(built.rows)
        inc = rows["income"]
        q1, q4 = row(inc, "2026", "Q1"), row(inc, "2026", "Q4")
        self.assertEqual((q1["revenue"], q1["basis"]), (4486.0, "derived"))
        self.assertEqual((q4["revenue"], q4["basis"]), (19457.0 - 14183.0, "derived"))
        self.assertEqual(q1["net_income_parent"], 71.0 + 311.0)
        self.assertEqual(row(inc, "2025", "FY")["revenue"], 18544.0)            # 上一财年也用重述后的新口径
        self.assertEqual(row(inc, "2025", "Q1")["revenue"], 8813.0 - 4480.0)
        self.assertEqual(row(inc, "2025", "Q4")["revenue"], 18544.0 - 13539.0)
        self.assertFalse([w for w in built.warns if "不推算第四季度" in w])
        self.assertIsNone(built.used[("2026", "Q1")]["revenue"])               # 不和一季报的收入构成对齐
        self.assertTrue(any("用新口径的上半年 − 第二季度推算" in n for n in built.notes))

    def test_full_year_still_old_basis(self):
        """Certara 2025 财年：上半年、9 个月在下一年的季报里重述了，但全年还是旧 10-K 的口径：不推算 Q1，用首次申报的一套数。"""
        facts = self.facts()
        for tag in facts.by_tag.values():
            for key, recs in tag.items():
                tag[key] = [r for r in recs if r[1] != "k-26"]          # 还没有新的 10-K
        built = F.build_statements(facts, 2025)
        inc = F.split_tol(built.rows)[0]["income"]
        self.assertEqual(row(inc, "2025", "Q1")["revenue"], 5168.0)
        self.assertEqual(row(inc, "2025", "FY")["revenue"], 21840.0)
        self.assertEqual(row(inc, "2025", "Q4")["revenue"], 21840.0 - 15949.0)

    def test_small_revision_keeps_loose_match(self):
        """季度之和与年初至今只差一点（后续申报的小修订，宽松容差内）：照旧，不推算 Q1。"""
        vals = {"Q1": {"revenue": F.Value(100.0, ["a"], [1e-3]), "_accn": "a"}, "Q2": {"revenue": F.Value(100.0, ["b"], [1e-3]), "_accn": "b"},
                "H1": {"revenue": F.Value(201.0, ["b"], [1e-3]), "_accn": "b"}}
        self.assertFalse(F._year_problems(vals, True))


class TestRoundedCashTotal(unittest.TestCase):
    """Beam：10-Q 正文里“约 12 亿美元”被标成现金及短期投资（按 1 亿取整、含长期有价证券）；用报表的现金 + 短期投资。"""

    def facts(self, total):
        def fact(val):
            return {"end": "2025-06-30", "val": val, "accn": "a-1", "fy": 2025, "fp": "Q2", "form": "10-Q", "filed": "2025-08-05"}
        tags = {"Assets": 1500e6, "CashAndCashEquivalentsAtCarryingValue": 282.132e6, "MarketableSecuritiesCurrent": 868.205e6,
                "CashCashEquivalentsAndShortTermInvestments": total, "AssetsCurrent": 1175.464e6}
        cf = {"cik": 1, "entityName": "X", "facts": {"us-gaap": {t: {"label": "", "units": {"USD": [fact(v)]}} for t, v in tags.items()}}}
        return F.Facts(cf)

    def test_rounded_total_replaced(self):
        m = F.Mapper(self.facts(1200e6), None)
        self.assertAlmostEqual(F.balance_values(m, "2025-06-30", "latest")["cash_and_sti"].v, 1150.337)
        m = F.Mapper(self.facts(1150.337e6), None)          # 报表上的合计数照用
        self.assertAlmostEqual(F.balance_values(m, "2025-06-30", "latest")["cash_and_sti"].v, 1150.337)
        m = F.Mapper(self.facts(1160.5e6), None)            # 不是整亿、也不超过流动资产合计：可能含别的项目，以公司标的为准
        self.assertAlmostEqual(F.balance_values(m, "2025-06-30", "latest")["cash_and_sti"].v, 1160.5)
        m = F.Mapper(self.facts(1300.5e6), None)            # 比流动资产合计（1175.5）还大：不是流动资产里的数
        self.assertAlmostEqual(F.balance_values(m, "2025-06-30", "latest")["cash_and_sti"].v, 1150.337)


class TestRevenueStops(unittest.TestCase):
    """Summit：2023 年还列合作收入，2024 年起不再列营收，只有净利润。2024 年照样建行，营收留空，现金流量表也不缺。"""

    def facts(self):
        def f(tag, start, end, val, accn, form, filed, fy):
            return tag, {"start": start, "end": end, "val": val * 1e6, "accn": accn, "fy": fy, "fp": "Q1", "form": form, "filed": filed}
        rows = []
        for y, acc in ((2023, "23"), (2024, "24")):
            q = [("%d-01-01" % y, "%d-03-31" % y, "q1-" + acc, "10-Q", "%d-05-01" % y),
                 ("%d-04-01" % y, "%d-06-30" % y, "q2-" + acc, "10-Q", "%d-08-01" % y),
                 ("%d-07-01" % y, "%d-09-30" % y, "q3-" + acc, "10-Q", "%d-11-01" % y)]
            for i, (s0, e0, a, form, filed) in enumerate(q):
                rows.append(f("NetIncomeLoss", s0, e0, -10 - i, a, form, filed, y))
                rows.append(f("NetCashProvidedByUsedInOperatingActivities", "%d-01-01" % y, e0, -9 * (i + 1), a, form, filed, y))
                if y == 2023:
                    rows.append(f("Revenues", s0, e0, 1.0, a, form, filed, y))
            rows.append(f("NetIncomeLoss", "%d-01-01" % y, "%d-12-31" % y, -50, "k-" + acc, "10-K", "%d-02-20" % (y + 1), y))
            rows.append(f("NetCashProvidedByUsedInOperatingActivities", "%d-01-01" % y, "%d-12-31" % y, -40, "k-" + acc, "10-K", "%d-02-20" % (y + 1), y))
            if y == 2023:
                rows.append(f("Revenues", "2023-01-01", "2023-12-31", 4.0, "k-23", "10-K", "2024-02-20", y))
        tags = {}
        for tag, r in rows:
            tags.setdefault(tag, {"label": "", "units": {"USD": []}})["units"]["USD"].append(r)
        return F.Facts({"cik": 1, "entityName": "X", "facts": {"us-gaap": tags}})

    def test_rows_without_revenue(self):
        built = F.build_statements(self.facts(), 2023)
        rows = F.split_tol(built.rows)[0]
        q3 = row(rows["income"], "2024", "Q3")
        self.assertIsNotNone(q3)
        self.assertIsNone(q3["revenue"])
        self.assertEqual(q3["net_income_parent"], -12.0)
        self.assertEqual(row(rows["income"], "2023", "Q1")["revenue"], 1.0)     # 有营收的年份照旧
        self.assertEqual(row(rows["cashflow"], "2024", "Q4")["cfo"], -40.0 + 27.0)
        self.assertTrue(any("没有列营收" in n for n in built.notes))


class TestProfitLossOnly(unittest.TestCase):
    """Cullinan 2026 年的 10-Q 只标 ProfitLoss（没有 NetIncomeLoss，也没有营收）：照样建行，归母净利润 = 净利润。"""

    def test_rows(self):
        def fact(start, end, val, accn, form, filed):
            return {"start": start, "end": end, "val": val * 1e6, "accn": accn, "fy": 2026, "fp": "Q1", "form": form, "filed": filed}
        ni = [fact("2025-01-01", "2025-12-31", -219.9, "k-25", "10-K", "2026-03-10")]
        pl = [fact("2026-01-01", "2026-03-31", -49.661, "q1", "10-Q", "2026-05-07"),
              fact("2026-04-01", "2026-06-30", -53.704, "q2", "10-Q", "2026-08-06"),
              fact("2026-01-01", "2026-06-30", -103.365, "q2", "10-Q", "2026-08-06"),
              fact("2026-07-01", "2026-09-30", -49.388, "q3", "10-Q", "2026-11-10"),
              fact("2026-01-01", "2026-09-30", -152.753, "q3", "10-Q", "2026-11-10")]
        f = F.Facts({"cik": 1, "entityName": "X", "facts": {"us-gaap": {"NetIncomeLoss": {"label": "", "units": {"USD": ni}},
                                                                         "ProfitLoss": {"label": "", "units": {"USD": pl}}}}})
        inc = F.split_tol(F.build_statements(f, 2025).rows)[0]["income"]
        q3 = row(inc, "2026", "Q3")
        self.assertIsNotNone(q3)
        self.assertEqual((q3["net_income"], q3["net_income_parent"]), (-49.388, -49.388))


class TestCustomTemporaryEquity(unittest.TestCase):
    """BridgeBio 早年的 10-Q：可赎回可转换少数股东权益（夹层，可能为负）用公司自定义科目，资产负债表要加上它才配平。"""

    def facts(self, mezz):
        def fact(val):
            return {"end": "2025-06-30", "val": val, "accn": "a-1", "fy": 2025, "fp": "Q2", "form": "10-Q", "filed": "2025-08-05"}
        tags = {"Assets": 1080.190e6, "Liabilities": 2858.609e6, "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest": -1777.974e6,
                "LiabilitiesAndStockholdersEquity": 1080.190e6}
        f = F.Facts({"cik": 1, "entityName": "X", "facts": {"us-gaap": {t: {"label": "", "units": {"USD": [fact(v)]}} for t, v in tags.items()}}})
        f.add_instance("a-1", "10-Q", "2025-08-05", {"ext:bbio:RedeemableConvertibleNoncontrollingInterests": {(None, "2025-06-30"): (mezz, "money")},
                                                     "ext:bbio:ReceivableFromCollaboration": {(None, "2025-06-30"): (-0.445e6, "money")}})
        return f

    def test_custom_mezzanine(self):
        b = F.balance_values(F.Mapper(self.facts(-0.445e6), None), "2025-06-30", "latest")
        self.assertAlmostEqual(b["temporary_equity"].v, -0.445)
        b = F.balance_values(F.Mapper(self.facts(-9.0e6), None), "2025-06-30", "latest")
        self.assertIsNone(b["temporary_equity"])          # 配不平就不采用（名字不像夹层权益的科目也不会被拿来凑数）


class TestCompanySpecificLines(unittest.TestCase):
    """公司自定义科目：经核对的映射才用；推算的恒等关系。"""

    def facts(self):
        def fact(start, end, val, accn, form="10-Q", filed="2026-05-01"):
            return {"start": start, "end": end, "val": val, "accn": accn, "fy": 2026, "fp": "Q1", "form": form, "filed": filed}
        cf = {"cik": 1, "entityName": "X", "facts": {"us-gaap": {
            "Revenues": {"label": "", "units": {"USD": [fact("2025-01-01", "2025-12-31", 1000e6, "a-1", "10-K", "2026-02-01"),
                                                       fact("2026-01-01", "2026-03-31", 300e6, "a-2")]}},
            "GrossProfit": {"label": "", "units": {"USD": [fact("2026-01-01", "2026-03-31", 210e6, "a-2")]}},
        }}}
        f = F.Facts(cf)
        f.add_instance("a-1", "10-K", "2026-02-01", {"ext:x:CostOfProductSold": {("2025-01-01", "2025-12-31"): (400e6, "money")}})
        return f

    def test_identities_and_mapping(self):
        built = F.build_statements(self.facts(), 2021)
        rows, _ = F.split_tol(built.rows)
        q1 = row(rows["income"], "2026", "Q1")
        self.assertEqual(q1["cost_of_sales"], 90.0)                  # 营业成本 = 营收 − 毛利
        fy = row(rows["income"], "2025", "FY")
        self.assertIsNone(fy["cost_of_sales"])
        built = F.build_statements(self.facts(), 2021, {"cost_of_sales": ["ext:x:CostOfProductSold"]})
        fy = row(F.split_tol(built.rows)[0]["income"], "2025", "FY")
        self.assertEqual((fy["cost_of_sales"], fy["gross_profit"]), (400.0, 600.0))

    def test_plausibility(self):
        self.assertTrue(A.plausible("cost_of_sales", {"cost_of_sales": 40, "revenue": 100}))
        self.assertFalse(A.plausible("cost_of_sales", {"cost_of_sales": 140, "revenue": 100}))
        self.assertFalse(A.plausible("rnd", {"rnd": -3}))
        self.assertFalse(A.plausible("receivables", {"receivables": 50, "total_current_assets": 40}))
        # Cullinan：“长期投资及应收利息”207.9 被当成应收账款，现金及短期投资 + 它 > 流动资产合计
        self.assertFalse(A.plausible("receivables", {"receivables": 207.9, "cash_and_sti": 399.0, "total_current_assets": 414.7}))
        self.assertTrue(A.plausible("receivables", {"receivables": 10.0, "cash_and_sti": 399.0, "total_current_assets": 414.7}))
        self.assertTrue(A.EXT_FIELD_EXCLUDE["receivables"].search("Long-term investments and interest receivable"))
        self.assertFalse(A.EXT_FIELD_EXCLUDE["receivables"].search("Accounts receivable, net"))

    def test_cash_and_sti_bigger_than_current_assets(self):
        """Praxis 2025-12-31：CashCashEquivalentsAndShortTermInvestments 926.1 含长期有价证券，比流动资产合计 610.9 还大。"""
        def fact(val):
            return {"end": "2025-12-31", "val": val * 1e6, "accn": "k-1", "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-20"}
        cf = {"cik": 1, "entityName": "X", "facts": {"us-gaap": {t: {"label": "", "units": {"USD": [fact(v)]}} for t, v in {
            "CashAndCashEquivalentsAtCarryingValue": 357.329, "ShortTermInvestments": 242.002,
            "CashCashEquivalentsAndShortTermInvestments": 926.1, "AssetsCurrent": 610.911, "Assets": 937.907,
            "LiabilitiesCurrent": 59.771, "Liabilities": 59.771, "StockholdersEquity": 878.136,
            "LiabilitiesAndStockholdersEquity": 937.907}.items()}}}
        b = F.balance_values(F.Mapper(F.Facts(cf), None), "2025-12-31", "latest")
        self.assertAlmostEqual(b["cash_and_sti"].v, 599.331)


class TestGrossProfitNotOnStatement(unittest.TestCase):
    """IQVIA：利润表上没有毛利行，2021–2024 的 10-Q 把分部利润合计标成 GrossProfit（和 营收 − 营业成本 对不上）。"""

    def facts(self):
        def fact(val, start="2026-01-01", end="2026-03-31", accn="q-1", form="10-Q", filed="2026-05-01"):
            return {"start": start, "end": end, "val": val, "accn": accn, "fy": 2026, "fp": "Q1", "form": form, "filed": filed}
        cf = {"cik": 1, "entityName": "X", "facts": {"us-gaap": {
            "Revenues": {"label": "", "units": {"USD": [fact(13000e6, "2025-01-01", "2025-12-31", "k-1", "10-K", "2026-02-01"),
                                                       fact(3348e6)]}},
            "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization": {"label": "", "units": {"USD": [fact(2293e6)]}},
            "GrossProfit": {"label": "", "units": {"USD": [fact(731e6)]}},
        }}}
        return F.Facts(cf)

    def test_unverified_mismatch_is_still_an_error(self):
        from agent.core import schema as S
        built = F.build_statements(self.facts(), 2021)
        q1 = row(F.split_tol(built.rows)[0]["income"], "2026", "Q1")
        self.assertEqual(q1["gross_profit"], 731.0)
        self.assertEqual(built.mapper.gp_mismatch, {"q-1"})
        self.assertTrue(S.problems("income", [q1]))                   # 没核对过就照样报错

    def test_verified_not_on_statement(self):
        built = F.build_statements(self.facts(), 2021, gp_off={"q-1"})
        q1 = row(F.split_tol(built.rows)[0]["income"], "2026", "Q1")
        self.assertEqual((q1["cost_of_sales"], q1["gross_profit"]), (2293.0, 1055.0))
        self.assertIn("毛利 = 营收 − 营业成本", q1["source"])
        self.assertTrue(any("利润表上没有毛利这一行" in n and "2026 Q1" in n for n in built.notes))
        self.assertFalse(built.mapper.gp_mismatch)

    def test_calc_linkbase_role(self):
        stmt = "http://www.x.com/role/CONDENSEDCONSOLIDATEDSTATEMENTSOFINCOME"
        seg = "http://www.x.com/role/SegmentInformationSummaryOfOperatingResultsDetails"
        no_gp = {stmt: {"us-gaap:OperatingIncomeLoss": [("us-gaap:Revenues", 1.0), ("us-gaap:CostsAndExpenses", -1.0)]},
                 seg: {"us-gaap:OperatingIncomeLoss": [("us-gaap:GrossProfit", 1.0)]}}
        self.assertIs(X.gross_profit_on_statement(no_gp), False)      # 附注明细里的 GrossProfit 不算
        has_gp = {stmt: {"us-gaap:GrossProfit": [("us-gaap:Revenues", 1.0), ("us-gaap:CostOfRevenue", -1.0)],
                         "us-gaap:OperatingIncomeLoss": [("us-gaap:GrossProfit", 1.0)]}}
        self.assertIs(X.gross_profit_on_statement(has_gp), True)
        self.assertIsNone(X.gross_profit_on_statement({seg: no_gp[seg]}))   # 认不出利润表：不下结论
        self.assertIsNone(X.gross_profit_on_statement({}))


class TestIfrsBreakdownAxes(unittest.TestCase):
    """20-F（IFRS）的收入构成：营收科目和产品 / 分部 / 地区轴也认 ifrs-full 的标准写法。"""

    def test_axes(self):
        self.assertIn("ifrs-full:Revenue", X.REVENUE_CONCEPTS)
        self.assertEqual(X._axis_family("ifrs-full:ProductsAndServicesAxis"), "product")
        self.assertEqual(X._axis_family("ifrs-full:SegmentsAxis"), "segment")
        self.assertEqual(X._axis_family("ifrs-full:GeographicalAreasAxis"), "geography")
        self.assertIsNone(X._custom_axis("ifrs-full:ProductsAndServicesAxis"))
        self.assertEqual(X._custom_axis("azn:ProductAxis"), "product")
        self.assertEqual(X._scope({"ifrs-full:SegmentConsolidationItemsAxis": "ifrs-full:OperatingSegmentsMember"}), ("segments", {}))
        self.assertIn("ifrs-full:RevenueFromSaleOfGoods", X.REVENUE_CONCEPTS)
        names, _, bad = A.verify_labels([("product|Fasenra", "product", "Fasenra (benralizumab)", False)],
                                        {"product|Fasenra": {"name_zh": "非思力（本ralizumab）", "group": ""}}, [])
        self.assertEqual((names, bad), ({}, 1))                                          # 半译半抄的中文名不要
        lab = {"nvs:LeqvioMember": {"http://www.xbrl.org/2003/role/label": "Leqvio [member]"}}
        self.assertEqual(X.best_label(lab, "nvs:LeqvioMember"), "Leqvio")          # IFRS 标签结尾是小写“[member]”
        self.assertEqual(X._axis_family("ifrs-full:MarketsOfCustomersAxis"), "geography")

    def test_partial_leaves_from_definitions(self):
        """诺和诺德式：小计（GLP-1、某类疾病）下面只列了部分产品——按定义链接库取末级成员，差额作为“其他（未单列）”；
        下级之和大于上级（层级对不上）时不接受。"""
        k = 1000.0
        m = {"t1": (100 * k, 0.5, "x:Total1"), "a": (60 * k, 0.5, "x:A"), "b": (35 * k, 0.5, "x:B"), "p": (50 * k, 0.5, "x:Parent"),
             "c": (30 * k, 0.5, "x:C"), "d": (15 * k, 0.5, "x:D"), "t": (150 * k, 0.5, "x:TotalAll")}
        ch = {"x:Total1": ["x:A", "x:B"], "x:Parent": ["x:C", "x:D"], "x:TotalAll": ["x:Total1", "x:Parent"]}
        sel, how, partial = X.find_partition(m, 152 * k, 0.5, ch, {})
        self.assertEqual((sorted(sel), partial), (["a", "b", "c", "d"], True))
        self.assertIn("末级成员", how)
        self.assertIsNone(X.find_partition(m, 152 * k, 0.5, None, {})[0])                       # 没有层级：照旧拆不出
        self.assertIsNone(X.find_partition(dict(m, c=(45 * k, 0.5, "x:C")), 167 * k, 0.5, ch, {})[0])   # 下级之和 > 上级

    IFRS = "https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full"

    def instance(self):
        """诺华式：只标了产品销售额（RevenueFromSaleOfGoods，100），产品挂在公司自定义的治疗领域轴下；没有总收入。"""
        ctx = lambda cid, dims: (
            '<xbrli:context id="%s"><xbrli:entity><xbrli:identifier scheme="http://www.sec.gov/CIK">1</xbrli:identifier>'
            '<xbrli:segment>%s</xbrli:segment></xbrli:entity><xbrli:period><xbrli:startDate>2025-01-01</xbrli:startDate>'
            '<xbrli:endDate>2025-12-31</xbrli:endDate></xbrli:period></xbrli:context>' % (cid, "".join(
                '<xbrldi:explicitMember dimension="%s">%s</xbrldi:explicitMember>' % d for d in dims)))
        fact = lambda cid, v: '<ifrs-full:RevenueFromSaleOfGoods contextRef="%s" unitRef="usd" decimals="-6">%d</ifrs-full:RevenueFromSaleOfGoods>' % (cid, v)
        xml = ('<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:xbrldi="http://xbrl.org/2006/xbrldi" '
               'xmlns:iso4217="http://www.xbrl.org/2003/iso4217" xmlns:ifrs-full="%s" xmlns:nvs="http://www.novartis.com/20251231">'
               '<xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>' % self.IFRS
               + ctx("c0", []) + ctx("c1", [("nvs:CoreTherapeuticAreaAxis", "nvs:OncologyMember"), ("ifrs-full:ProductsAndServicesAxis", "nvs:KisqaliMember")])
               + ctx("c2", [("nvs:CoreTherapeuticAreaAxis", "nvs:ImmunologyMember"), ("ifrs-full:ProductsAndServicesAxis", "nvs:CosentyxMember")])
               + fact("c0", 100000000) + fact("c1", 60000000) + fact("c2", 40000000) + '</xbrli:xbrl>')
        return X.Instance(xml.encode("utf-8"))

    def test_sale_of_goods_with_statement_total(self):
        key = ("2025-01-01", "2025-12-31")
        out, _, _ = X.filing_breakdown(self.instance(), {}, {}, None)
        b = out[key]["product"]
        self.assertEqual((b["concept"], b["total"]), ("ifrs-full:RevenueFromSaleOfGoods", 100.0))
        self.assertEqual({m["member"]: m["group"] for m in b["members"]}, {"Kisqali": "Oncology", "Cosentyx": "Immunology"})
        # 20-F：利润表营收 105 —— 差额 5 作为“其他收入”另列，构成之和 = 营收
        out, _, _ = X.filing_breakdown(self.instance(), {}, {}, None, {key: 105.0}, statement_total=True)
        b = out[key]["product"]
        self.assertEqual(b["total"], 105.0)
        other = [m for m in b["members"] if m["member"] == X.OTHER_REVENUE][0]
        self.assertEqual((other["value"], other["basis"]), (5.0, "derived"))
        self.assertAlmostEqual(sum(m["value"] for m in b["members"]), 105.0)
        # 10-K 公司（statement_total 默认 False）不变；差额超过营收两成也不推算
        out, _, _ = X.filing_breakdown(self.instance(), {}, {}, None, {key: 105.0})
        self.assertEqual(out[key]["product"]["total"], 100.0)
        out, _, _ = X.filing_breakdown(self.instance(), {}, {}, None, {key: 200.0}, statement_total=True)
        self.assertEqual(out[key]["product"]["total"], 100.0)


if __name__ == "__main__":
    unittest.main()


class TestAcquiredIprdOnStatement(unittest.TestCase):
    """外购在研项目只有在利润表上单独扣减时才保留（见 sec_facts._iprd_not_on_statement）。"""

    @staticmethod
    def vals(**kw):
        return {k: (F.Value(v, units=[0.001]) if v is not None else None) for k, v in kw.items()}

    def test_separate_line_kept(self):
        # Arrowhead 2026 财年：营收 450.817 − 研发 739.144 − 销售管理 202.045 − 外购在研 215 ≈ 营业利润 −707.171（差 1.9 是其他费用）
        v = self.vals(revenue=450.817, rnd=739.144, sga=202.045, acquired_iprd=215.0, operating_income=-707.171)
        self.assertFalse(F._iprd_not_on_statement(v))

    def test_included_in_rnd_dropped(self):
        # Beam 2025 财年：营收 − 研发 − 销售管理 已经等于营业利润，附注里的 14.507 含在研发里
        v = self.vals(revenue=139.743, rnd=409.618, sga=113.818, acquired_iprd=14.507, operating_income=-383.693)
        self.assertTrue(F._iprd_not_on_statement(v))

    def test_capitalized_in_acquisition_dropped(self):
        # 雅培 2026 年一季度：197.98 亿是收购 Exact Sciences 确认为资产的在研项目，营业利润里没有扣
        v = self.vals(revenue=11164, cost_of_sales=4890, gross_profit=6274, rnd=767, sga=3740, acquired_iprd=19798,
                      operating_income=1345)
        self.assertTrue(F._iprd_not_on_statement(v))

    def test_separate_line_with_operating_income_kept(self):
        # 艾伯维 2025 年：外购在研 5016 单列；其他费用 4775 略小，是因为还有一笔其他营业收入
        v = self.vals(revenue=61160, cost_of_sales=18204, gross_profit=42956, rnd=9096, sga=14010, acquired_iprd=5016,
                      operating_income=15075)
        self.assertFalse(F._iprd_not_on_statement(v))

    def test_unknown_kept(self):
        v = self.vals(revenue=100.0, rnd=50.0, sga=10.0, acquired_iprd=500.0, operating_income=None)
        self.assertFalse(F._iprd_not_on_statement(v))

    def test_decided_by_full_year(self):
        # 艾伯维 2023 年二季度单看会误判（其他费用 111 < 外购在研 280 的一半），按全年判断保留
        q2 = self.vals(revenue=13865, gross_profit=9625, rnd=1733, sga=3268, acquired_iprd=280, operating_income=4513)
        fy = self.vals(revenue=54318, gross_profit=33903, rnd=7675, sga=12872, acquired_iprd=778, operating_income=12757)
        self.assertTrue(F._iprd_not_on_statement(q2))
        F._drop_iprd({"Q2": q2, "FY": fy})
        self.assertEqual(q2["acquired_iprd"].v, 280)
        # 默沙东 2023 年：全年看出外购在研含在研发里，各季度一并留空
        q1 = self.vals(revenue=14487, gross_profit=11000, rnd=3600, sga=2500, acquired_iprd=1192, operating_income=4800)
        fy = self.vals(revenue=60115, gross_profit=43989, rnd=30531, sga=10504, acquired_iprd=11409, operating_income=2355)
        F._drop_iprd({"Q1": q1, "FY": fy})
        self.assertIsNone(q1["acquired_iprd"])
        self.assertIsNone(fy["acquired_iprd"])
        self.assertTrue(q1["_iprd_dropped"])


class TestIprdAllInQ4(unittest.TestCase):
    @staticmethod
    def vals(**kw):
        return {k: (F.Value(v, units=[0.001]) if v is not None else None) for k, v in kw.items()}

    def test_arrowhead_2026(self):
        fy = self.vals(revenue=450.817, rnd=739.144, sga=202.045, acquired_iprd=215.0, operating_income=-707.171)
        nine = self.vals(revenue=413.023, rnd=548.679, sga=134.888, acquired_iprd=None, operating_income=-270.544)
        q4 = {k: (fy[k] - nine[k] if fy[k] is not None and nine[k] is not None else None) for k in fy}
        self.assertTrue(F._iprd_all_in_q4(fy, nine, q4))

    def test_spread_over_year_not_moved(self):
        # 前三季度的其他费用里已经有这笔钱（只是季报没打标签）：不能全记到第四季度
        fy = self.vals(revenue=400.0, rnd=500.0, sga=100.0, acquired_iprd=200.0, operating_income=-400.0)
        nine = self.vals(revenue=300.0, rnd=375.0, sga=75.0, acquired_iprd=None, operating_income=-300.0)
        q4 = {k: (fy[k] - nine[k] if fy[k] is not None and nine[k] is not None else None) for k in fy}
        self.assertFalse(F._iprd_all_in_q4(fy, nine, q4))


class TestDebtLongTermPart(unittest.TestCase):
    """有息负债：只取到一年内到期的部分时，不能当成全部债务。"""

    def balance(self, tags):
        def fact(val):
            return {"end": "2026-09-30", "val": val, "accn": "a-1", "fy": 2026, "fp": "Q3", "form": "10-Q", "filed": "2026-11-05"}
        tags = dict({"Assets": 3000e6, "AssetsCurrent": 2000e6, "CashAndCashEquivalentsAtCarryingValue": 500e6}, **tags)
        cf = {"cik": 1, "entityName": "X", "facts": {"us-gaap": {t: {"label": "", "units": {"USD": [fact(v)]}} for t, v in tags.items()}}}
        return F.balance_values(F.Mapper(F.Facts(cf), None), "2026-09-30", "latest")

    def test_sarepta_long_term_debt_total(self):
        # Sarepta 2026 年第三季度：LongTermDebtCurrent 1.58 亿，合计记在 LongTermDebt（含一年内到期部分）
        b = self.balance({"LongTermDebtCurrent": 157.971e6, "LongTermDebt": 857.364e6})
        self.assertAlmostEqual(b["total_debt"].v, 857.364)

    def test_ionis_current_repaid(self):
        # Ionis 2026：一年内到期的可转债还清（0），长期部分在没收的科目里：不知道，不是 0
        self.assertIsNone(self.balance({"ConvertibleDebtCurrent": 0.0})["total_debt"])

    def test_short_term_only_unchanged(self):
        self.assertAlmostEqual(self.balance({"ShortTermBorrowings": 252.365e6})["total_debt"].v, 252.365)
        b = self.balance({"LongTermDebtCurrent": 7e6, "LongTermDebtNoncurrent": 90e6})
        self.assertAlmostEqual(b["total_debt"].v, 97.0)
