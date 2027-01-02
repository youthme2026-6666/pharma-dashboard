"""出图规格（page/contract.json）和它的核对程序。不访问网络。"""
import copy
import csv
import json
import os
import re
import tempfile
import unittest

from agent.core import contract as CT
from agent.core import page_contents as PC

ROOT = CT.ROOT
CO = {"id": "demo", "name_zh": "示例", "name_en": "Demo", "source": "sec", "currency": "USD", "categories": ["big_pharma_us"]}
QS = [(y, q) for y in (2024, 2025) for q in ("Q1", "Q2", "Q3", "Q4")]
END = {"Q1": "03-31", "Q2": "06-30", "Q3": "09-30", "Q4": "12-31"}


def read(name):
    with open(os.path.join(ROOT, "data", "lly", name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def line(y, q, **kw):
    return dict({"fiscal_year": str(y), "fiscal_period": q, "period_end": "%d-%s" % (y, END[q]), "months": "3",
                 "currency": "USD", "unit": "millions", "basis": "reported", "source": "测试"}, **{k: str(v) for k, v in kw.items()})


def demo():
    inc = [line(y, q, revenue=1000, cost_of_sales=300, gross_profit=700, rnd=200, sga=200, operating_income=300, pretax_income=300,
                income_tax=60, net_income=240, eps_diluted=1) for y, q in QS]
    bal = [line(y, q, cash_and_sti=1, receivables=1, inventories=1, total_current_assets=3, total_assets=9, total_current_liabilities=2,
                total_debt=1, total_liabilities=4, total_equity=5) for y, q in QS]
    cf = [line(y, q, cfo=100, capex=10, fcf=90) for y, q in QS]
    seg = [line(y, q, axis="product", member=m, name_en=m, kind="product", value=500) for y, q in QS for m in ("AAA", "BBB")]
    return {"income": inc, "balance": bal, "cashflow": cf, "segments": seg}


def prows(rows):
    return [{"quarter": r["fiscal_year"] + r["fiscal_period"], "product": r["member"], "kind": "product", "total": r["value"], "us": None, "intl": None}
            for r in rows["segments"]]


def found(rows, spec=None, **kw):
    chk = CT.evaluate(spec or CT.load(), CO, rows, prows(rows), only_data=True, **kw)
    return [(f["card"], f["kind"], f["field"], f["periods"]) for f in chk.findings if not f["echo"]]


class SpecTest(unittest.TestCase):
    def setUp(self):
        self.spec = CT.load()

    def test_every_module_has_a_contract(self):
        cards = [c["id"] for c in PC.load()["cards"] if c.get("module") or c["id"] == "kpis"]
        self.assertEqual(cards, [c["id"] for c in self.spec["cards"]], "页面的模块和出图规格要一一对应，先后一致")

    def test_levels_types_and_reasons(self):
        words = set(self.spec["types"])
        for c in self.spec["cards"]:
            self.assertTrue(c["ask"])
            items = [f for k in ("fields", "rows", "slots") for f in c["grid"].get(k, [])] + ([c["grid"]] if "level" in c["grid"] else [])
            self.assertTrue(items, c["id"])
            for f in items:
                self.assertIn(f["level"], self.spec["levels"])
                for x in [f] + f.get("soften", []) + f.get("blank_ok", []):
                    for w in (x.get("when") or "全部").split("或"):
                        self.assertIn(w, words, "%s %s 的公司类型没有说明" % (c["id"], f.get("f")))
                for x in f.get("blank_ok", []):
                    self.assertTrue(x["why"], "可以空的要写理由")
            if c.get("echo"):
                self.assertIn(c["echo"], [x["id"] for x in self.spec["cards"]])
        for r in self.spec["reasons"]:
            self.assertTrue(r["why"] and re.match(r"https?://", r["url"]) and re.match(r"\d{4}-\d\d-\d\d$", r["checked"]), r)

    def test_debts_point_at_real_things(self):
        cards, kinds = {c["id"] for c in self.spec["cards"]}, set(self.spec["kinds"])
        with open(os.path.join(ROOT, "companies", "registry.json"), encoding="utf-8") as f:
            ids = {c["id"] for c in json.load(f)["companies"]}
        for k, v in CT.load_debts().items():
            co, card, kind, _ = k.split("|", 3)
            self.assertTrue(co in ids and card in cards and kind in kinds, k)
            self.assertNotEqual(co + "|" + kind, "lly|blank", "礼来是标准，必填格子不能欠")

    def test_lilly_is_the_standard(self):
        """礼来的三张报表、收入拆分和产品：必须填满的格子一格都不空。"""
        co = {"id": "lly", "name_zh": "礼来", "name_en": "Eli Lilly", "source": "lilly_deep", "currency": "USD", "categories": ["big_pharma_us"]}
        rows = {n: read(n + ".csv") for n in ("income", "balance", "cashflow", "segments")}
        pr = [dict(r, kind="brand_group" if r["product"].startswith("Other") else "product") for r in read("product_revenue.csv")]
        bad = [f["text"] for f in CT.evaluate(CT.load(), co, rows, pr, only_data=True).findings if f["block"]]
        self.assertEqual(bad, [])


class CheckTest(unittest.TestCase):
    def test_complete_company_has_no_blocking_gap(self):
        chk = CT.evaluate(CT.load(), CO, demo(), prows(demo()), only_data=True)
        self.assertEqual([f for f in chk.findings if f["block"]], [])

    def test_blank_gap_and_absent(self):
        rows = demo()
        rows["income"][2]["rnd"] = ""
        self.assertIn(("statement", "blank", "rnd", ["2024Q3"]), found(rows))
        rows = demo()
        del rows["cashflow"][3]
        self.assertIn(("cashflow", "gap", "*", ["2024Q4"]), found(rows))
        rows = demo()
        for r in rows["segments"]:
            r["kind"] = "line"
        got = [(f["card"], f["kind"]) for f in CT.evaluate(CT.load(), CO, rows, [dict(p, kind="line") for p in prows(rows)], only_data=True).findings]
        self.assertIn(("heat", "absent"), got, "只有业务线、没有单个产品，要报出来")

    def test_product_hole_dropped_and_discontinued(self):
        rows = demo()
        hole = [r for r in rows["segments"] if not (r["member"] == "BBB" and r["fiscal_year"] == "2024" and r["fiscal_period"] == "Q3")]
        self.assertIn(("heat", "blank", "BBB", ["2024Q3"]), found(dict(rows, segments=hole)))
        last = [r for r in rows["segments"] if not (r["member"] == "BBB" and r["fiscal_year"] == "2025" and r["fiscal_period"] == "Q4")]
        self.assertIn(("heat", "dropped", "BBB", ["2025Q4"]), found(dict(rows, segments=last)), "刚少了一期就预警")
        gone = [r for r in rows["segments"] if not (r["member"] == "BBB" and r["fiscal_year"] == "2025")]
        self.assertFalse([x for x in found(dict(rows, segments=gone)) if x[2] == "BBB"], "早就停止单列的不算空格")

    def test_stale_warns_and_whole_period_gap_blocks(self):
        rows = demo()
        late = [r for r in rows["segments"] if not (r["fiscal_year"] == "2025" and r["fiscal_period"] == "Q4")]
        self.assertIn(("heat", "stale", "*", ["2025Q4"]), found(dict(rows, segments=late)))
        mid = [r for r in rows["segments"] if not (r["fiscal_year"] == "2025" and r["fiscal_period"] == "Q2")]
        self.assertIn(("heat", "gap", "*", ["2025Q2"]), found(dict(rows, segments=mid)))

    def test_allowed_blanks_need_their_stated_reason(self):
        rows = demo()
        for r in rows["income"]:
            if r["fiscal_period"] == "Q4":
                r.update(eps_diluted="", basis="derived")
        self.assertFalse([x for x in found(rows) if x[2] == "eps_diluted"])
        rows["income"][0]["eps_diluted"] = ""
        self.assertIn(("statement", "blank", "eps_diluted", ["2024Q1"]), found(rows))

    def test_registered_reason_clears_the_gap(self):
        rows = demo()
        rows["cashflow"][0]["capex"] = ""
        spec = copy.deepcopy(CT.load())
        self.assertIn(("cashflow", "blank", "capex", ["2024Q1"]), found(rows, spec))
        spec["reasons"] = [{"company": "demo", "card": "cashflow", "field": "capex", "periods": ["2024Q1"], "why": "这一季没有单列",
                            "url": "https://example.com", "checked": "2027-01-01"}]
        self.assertFalse([x for x in found(rows, spec) if x[2] == "capex"])

    def test_year_end_balance_counts_as_fourth_quarter(self):
        rows = demo()
        for r in rows["balance"]:
            if r["fiscal_period"] == "Q4":
                r["fiscal_period"] = "FY"
        self.assertFalse([x for x in found(rows) if x[0] == "balance-trend"])


class GateTest(unittest.TestCase):
    def setUp(self):
        self.spec = CT.load()

    def gaps(self, before, after):
        with tempfile.TemporaryDirectory() as d:
            return CT.new_gaps(self.spec, CO, before, after, {}, os.path.join(d, "data", "demo"))

    def test_intake_holds_only_what_this_update_broke(self):
        old = demo()
        for n in old:
            old[n] = [r for r in old[n] if (r["fiscal_year"], r["fiscal_period"]) != ("2025", "Q4")]
        new = demo()
        self.assertEqual(self.gaps(old, new), [])
        new["income"][-1]["sga"] = ""
        got = self.gaps(old, new)
        self.assertEqual(len(got), 1)
        self.assertIn("2025Q4", got[0])
        self.assertEqual(self.gaps({"income": []}, new), [], "第一次接入不拦")

    def test_standing_gap_does_not_hold_new_quarters(self):
        """一直空着的那一行，新季度还空着：是同一笔欠账，不拦新数据。"""
        old, new = demo(), demo()
        for r in old["income"] + new["income"]:
            r["cost_of_sales"] = r["gross_profit"] = ""
        for n in old:
            old[n] = [r for r in old[n] if (r["fiscal_year"], r["fiscal_period"]) != ("2025", "Q4")]
        self.assertEqual(self.gaps(old, new), [])

    def test_intake_catches_cells_that_lost_their_number(self):
        new = demo()
        new["income"][2]["rnd"] = ""
        self.assertEqual(len(self.gaps(demo(), new)), 1)
        new = demo()
        new["segments"] = [r for r in new["segments"] if r["member"] != "BBB"]
        self.assertTrue(any("BBB" in x for x in self.gaps(demo(), new)), "整个产品不见了")

    def test_intake_catches_a_lost_latest_split(self):
        new = demo()
        new["segments"] = [r for r in new["segments"] if (r["fiscal_year"], r["fiscal_period"]) != ("2025", "Q4")]
        self.assertTrue(self.gaps(demo(), new), "最新一期的产品拆分原来有，这次没了")

    def test_filling_in_part_of_the_data_is_progress(self):
        """从没有单个产品，到补上了最近几期：前面还缺，但不拦。"""
        old = demo()
        old["segments"] = []
        new = demo()
        new["segments"] = [r for r in new["segments"] if r["fiscal_year"] == "2025"]
        self.assertEqual(self.gaps(old, new), [])

    def test_late_product_split_does_not_hold_the_income_statement(self):
        old, new = demo(), demo()
        for n in old:
            old[n] = [r for r in old[n] if (r["fiscal_year"], r["fiscal_period"]) != ("2025", "Q4")]
        new["segments"] = list(old["segments"])
        self.assertEqual(self.gaps(old, new), [])

    def test_compare_only_lets_listed_debts_pass(self):
        f = {"card": "cashflow", "kind": "blank", "field": "capex", "zh": "资本开支", "periods": ["2024Q1"], "block": True, "echo": None, "text": ""}
        k = CT.key("demo", f)
        block, _, _ = CT.compare({"demo": [f]}, {})
        self.assertEqual(len(block), 1)
        block, _, _ = CT.compare({"demo": [f]}, {k: {"periods": ["2024Q1"]}})
        self.assertEqual(block, [])
        block, _, _ = CT.compare({"demo": [dict(f, periods=["2024Q1", "2024Q2"])]}, {k: {"periods": ["2024Q1"]}})
        self.assertEqual(block[0][2], ["2024Q2"], "多了一期要报出来")
        _, _, fixed = CT.compare({"demo": []}, {k: {"periods": ["2024Q1"]}})
        self.assertEqual(fixed, [k])

    def test_shrink_never_adds(self):
        f = {"card": "cashflow", "kind": "blank", "field": "capex", "zh": "资本开支", "periods": ["2024Q1"], "block": True, "echo": None, "text": "x"}
        g = dict(f, field="cfo", zh="经营活动现金流")
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "audit"))
            with open(os.path.join(d, "audit", "contract.json"), "w", encoding="utf-8") as h:
                json.dump({"companies": [{"id": "demo", "name": "示例", "findings": [f, g]}]}, h)
            path = os.path.join(d, "debts.json")
            old, CT.DEBTS, load = CT.DEBTS, path, CT.load_debts
            CT.load_debts = lambda p=path: load(p)
            try:
                with open(path, "w", encoding="utf-8") as h:
                    json.dump({"items": {CT.key("demo", f): {"periods": ["2024Q1", "2024Q2"]}, "demo|heat|gap|*": {"periods": ["2024Q3"]}}}, h)
                self.assertEqual(CT.main([d, "--baseline"]), 1, "已有欠账单不能重建")
                self.assertEqual(CT.main([d]), 1, "没登记的新缺口拦下")
                self.assertEqual(CT.main([d, "--shrink"]), 0)
                self.assertEqual(CT.load_debts(), {CT.key("demo", f): {"periods": ["2024Q1"]}})
            finally:
                CT.DEBTS, CT.load_debts = old, load


if __name__ == "__main__":
    unittest.main()
