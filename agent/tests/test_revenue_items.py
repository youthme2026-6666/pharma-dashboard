"""收入构成各项的类型（kind）和口径（scheme）：agent/core/revenue_items.py，以及页面数据里用到它们的规则。"""
import json
import os
import shutil
import tempfile
import unittest

from agent.core import revenue_items as RI
from agent.core import pagedata as PD
from agent.core.segment_names import public_zh


def row(axis, member, value, fy="2025", fp="Q1", end="2025-03-31", months=3, **kw):
    r = {"axis": axis, "member": member, "value": str(value), "fiscal_year": fy, "fiscal_period": fp,
         "period_end": end, "months": str(months), "name_en": kw.pop("en", member), "name_zh": kw.pop("zh", ""),
         "group": kw.pop("group", ""), "currency": "USD", "unit": "millions"}
    r.update(kw)
    return r


QUARTERS = [("2024", "Q1", "2024-03-31"), ("2024", "Q2", "2024-06-30"), ("2025", "Q1", "2025-03-31"), ("2025", "Q2", "2025-06-30")]


class AutoKind(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()          # 没有 master/dist/sales.json：只看名字和方向

    def tearDown(self):
        shutil.rmtree(self.root)

    def test_residuals_regions_and_unknowns(self):
        k = lambda **r: RI.auto_kind("x", dict({"axis": "product", "member": "M", "name_en": "", "name_zh": ""}, **r), self.root)
        self.assertEqual(k(member="OtherNotItemized"), "residual")
        self.assertEqual(k(name_en="Other revenue"), "residual")
        self.assertEqual(k(name_zh="营收减上述创新药销售（差额）"), "residual")
        self.assertEqual(k(axis="geography", member="UnitedStates", name_en="United States"), "region")
        self.assertIsNone(k(member="Keytruda", name_en="Keytruda"))
        self.assertIsNone(k(member="OtherOncology", name_en="Other Oncology"))   # 某领域的“其他产品”是多品牌合计，要问


class Verify(unittest.TestCase):
    ITEMS = {"product|A": {"axis": "product", "member": "A", "name_en": "Licence", "name_zh": "", "group": ""},
             "product|B": {"axis": "product", "member": "B", "name_en": "Keytruda", "name_zh": "", "group": ""},
             "geography|C": {"axis": "geography", "member": "C", "name_en": "China", "name_zh": "中国", "group": ""}}

    def test_good_answer(self):
        ok, probs = RI.verify({"items": [{"axis": "product", "member": "A", "kind": "revenue_type", "zh": "许可收入"},
                                         {"axis": "product", "member": "B", "kind": "product"},
                                         {"axis": "geography", "member": "C", "kind": "region"}]}, self.ITEMS, list(self.ITEMS))
        self.assertEqual(probs, [])
        self.assertEqual(ok["product|A"], {"kind": "revenue_type", "zh": "许可收入"})

    def test_bad_answers_are_refused(self):
        ok, probs = RI.verify({"items": [{"axis": "product", "member": "A", "kind": "revenue_type", "zh": "授权费"},
                                         {"axis": "product", "member": "B", "kind": "region"},
                                         {"axis": "geography", "member": "C", "kind": "product"}]}, self.ITEMS, list(self.ITEMS))
        self.assertEqual(ok, {})
        self.assertEqual(len(probs), 3)
        ok, probs = RI.verify({"items": [{"axis": "product", "member": "B", "kind": "product", "zh": "产品销售"}]},
                              self.ITEMS, list(self.ITEMS))
        self.assertTrue(any("中文名" in p for p in probs))               # 只有收入类型能补中文名
        self.assertTrue(any("没有答" in p for p in probs))
        _, probs = RI.verify({"items": [{"axis": "product", "member": "B", "kind": "nonsense"}]}, self.ITEMS, ["product|B"])
        self.assertTrue(any("词表" in p for p in probs))


class Schemes(unittest.TestCase):
    def kinds(self, rows, kinds):
        for r in rows:
            r["kind"] = kinds.get(r["member"], "product")
        return rows

    def test_same_items_one_version_and_method_from_largest_kind(self):
        rows = []
        for fy, fp, end in QUARTERS:
            rows += [row("product", "A", 60, fy, fp, end), row("product", "B", 30, fy, fp, end), row("product", "Other", 10, fy, fp, end)]
        RI.assign_schemes(self.kinds(rows, {"Other": "residual"}))
        self.assertEqual({r["scheme"] for r in rows}, {"product.product.1"})
        rows = [row("product", "Sales", 80), row("product", "License", 20)]
        RI.assign_schemes(self.kinds(rows, {"Sales": "revenue_type", "License": "revenue_type"}))
        self.assertEqual({r["scheme"] for r in rows}, {"product.type.1"})

    def test_new_split_gets_new_version(self):
        rows = [row("segment", "Old1", 50, "2024", "Q1", "2024-03-31"), row("segment", "Old2", 50, "2024", "Q1", "2024-03-31"),
                row("segment", "New1", 70, "2025", "Q1", "2025-03-31"), row("segment", "New2", 30, "2025", "Q1", "2025-03-31")]
        RI.assign_schemes(self.kinds(rows, dict.fromkeys(["Old1", "Old2", "New1", "New2"], "line")))
        self.assertEqual([r["scheme"] for r in rows], ["segment.line.1"] * 2 + ["segment.line.2"] * 2)

    def test_same_items_keep_version_when_largest_kind_flips(self):
        # BioNTech：新冠疫苗（产品）和对外许可收入（收入类型）轮流居多，列项没变，同比照算
        rows = [row("product", "Vaccine", 85, "2025", "Q3", "2025-09-30"), row("product", "OutLicensing", 61, "2025", "Q3", "2025-09-30"),
                row("product", "Vaccine", 55, "2026", "Q3", "2026-09-30"), row("product", "OutLicensing", 68, "2026", "Q3", "2026-09-30")]
        RI.assign_schemes(self.kinds(rows, {"OutLicensing": "revenue_type"}))
        self.assertEqual({r["scheme"] for r in rows}, {"product.product.1"})

    def test_revenue_type_synonyms_continue_across_member_keys(self):
        # 荣昌：同一类收入各期成员键和写法不同（商品销售 / 药品销售），仍是同一套拆分
        rows = [row("product", "SalesOfGoods", 90, "2025", "H1", "2025-06-30", 6), row("product", "ServiceIncome", 10, "2025", "H1", "2025-06-30", 6),
                row("product", "SaleOfMedicalProducts", 95, "2026", "H1", "2026-06-30", 6), row("product", "RenderingOfServices", 5, "2026", "H1", "2026-06-30", 6)]
        names = {"SalesOfGoods": "商品销售", "ServiceIncome": "服务收入", "SaleOfMedicalProducts": "药品销售", "RenderingOfServices": "服务收入"}
        for r in rows:
            r["name_zh"] = names[r["member"]]
        RI.assign_schemes(self.kinds(rows, dict.fromkeys(names, "revenue_type")))
        self.assertEqual({r["scheme"] for r in rows}, {"product.type.1"})

    def test_half_year_and_full_year_items_each_continue(self):
        # 长春高新：半年报和年报的地区成员名不同（CentralChina / CentralChina2），不能每期一个版本
        rows = []
        for fy in ("2023", "2024"):
            rows += [row("geography", "East", 50, fy, "H1", fy + "-06-30", 6), row("geography", "West", 50, fy, "H1", fy + "-06-30", 6),
                     row("geography", "East2", 90, fy, "FY", fy + "-12-31", 12), row("geography", "West2", 110, fy, "FY", fy + "-12-31", 12)]
        RI.assign_schemes(self.kinds(rows, {}))
        got = {(r["fiscal_year"], r["fiscal_period"]): r["scheme"] for r in rows}
        self.assertEqual(got[("2023", "H1")], got[("2024", "H1")])
        self.assertEqual(got[("2023", "FY")], got[("2024", "FY")])
        self.assertNotEqual(got[("2023", "H1")], got[("2023", "FY")])

    def test_restated_item_breaks_alone_and_only_once(self):
        # 2025Q1 的季报重述了 2024Q1 的 A；2025Q2 的季报又重述 2024Q2 的 A：只算一次分界，B 照常
        restated = {"product": [("2025-03-31", [("2024-03-31", "A")]), ("2025-06-30", [("2024-06-30", "A")])]}
        self.assertEqual(RI.member_cuts(restated), {("product", "A"): ["2025-03-31"]})
        rows = []
        for fy, fp, end in QUARTERS:
            rows += [row("product", "A", 60, fy, fp, end), row("product", "B", 40, fy, fp, end)]
        RI.assign_schemes(self.kinds(rows, {}), restated)
        got = {(r["member"], r["fiscal_year"] + r["fiscal_period"]): r["scheme"] for r in rows}
        self.assertEqual(got[("A", "2024Q1")], "product.product.1")
        self.assertEqual(got[("A", "2025Q1")], "product.product.1r1")
        self.assertEqual(got[("A", "2025Q2")], "product.product.1r1")
        self.assertEqual(got[("B", "2025Q2")], got[("B", "2024Q2")])

    def test_restatements_read_from_sec_comparatives(self):
        state = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(state, "x"))
            spec = ["Product", "Revenue", 100, [["A", "q:A", "A", "", 75, "", ""], ["B", "q:B", "B", "", 25, "", ""]]]
            with open(os.path.join(state, "x", "sec_segments.json"), "w", encoding="utf-8") as f:
                json.dump({"filings": {"1": {"period_end": "2025-03-31", "periods": {"2024-01-01|2024-03-31": {"product": spec}}}}}, f)
            rows = [dict(row("product", "A", 60, "2024", "Q1", "2024-03-31"), kind="product"),
                    dict(row("product", "B", 25, "2024", "Q1", "2024-03-31"), kind="product")]
            self.assertEqual(RI.restatements("x", rows, state), {"product": [("2025-03-31", [("2024-03-31", "A")])]})
        finally:
            shutil.rmtree(state)

    def test_renamed_member_found_from_comparatives(self):
        # Veeva 式改名：2025 年起叫 New，申报里用 New 列的 2024 年两季和旧成员 Old 一样；Other 碰巧和 C 那期一样，但类型不同、只一期
        state = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(state, "x"))
            spec = lambda new, other: ["Product", "Revenue", 100, [["New", "", "New", "", new, "", ""], ["Other", "", "Other", "", other, "", ""]]]
            filings = {"1": {"period_end": "2025-03-31", "periods": {"2024-01-01|2024-03-31": {"product": spec(60, 40)}}},
                       "2": {"period_end": "2025-06-30", "periods": {"2024-04-01|2024-06-30": {"product": spec(66.2, 9)}}}}
            with open(os.path.join(state, "x", "sec_segments.json"), "w", encoding="utf-8") as f:
                json.dump({"filings": filings}, f)
            rows = []
            for (fy, fp, end), (a, c) in zip(QUARTERS[:2], [(60, 40), (66.2, 33.8)]):
                rows += [dict(row("product", "Old", a, fy, fp, end), kind="line"), dict(row("product", "C", c, fy, fp, end), kind="product")]
            for fy, fp, end in QUARTERS[2:]:
                rows += [dict(row("product", "New", 70, fy, fp, end), kind="line"), dict(row("product", "Other", 30, fy, fp, end), kind="residual")]
            self.assertEqual(RI.renames("x", rows, state), {("product", "New"): "Old"})
            # 只对上一期的不算
            filings["2"]["periods"]["2024-04-01|2024-06-30"]["product"] = spec(50, 9)
            with open(os.path.join(state, "x", "sec_segments.json"), "w", encoding="utf-8") as f:
                json.dump({"filings": filings}, f)
            self.assertEqual(RI.renames("x", rows, state), {})
        finally:
            shutil.rmtree(state)

    def test_page_joins_renamed_member(self):
        rows = [row("product", "Old", 60, "2024", "Q1", "2024-03-31", en="R&D Solutions", kind="line"),
                row("product", "New", 70, "2025", "Q1", "2025-03-31", en="R&D and Quality Solutions", kind="line", series="Old")]
        products, _ = PD.product_rows(rows, {}, own_all=True)
        self.assertEqual({p["product"] for p in products}, {"R&D and Quality Solutions"})


class AskAndCollect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.state = os.path.join(self.tmp, "state")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_round_trip(self):
        rows = [row("product", "Lic", 20, en="License income"), row("product", "Big", 80, en="Bigdrug")]
        income = [{"fiscal_year": "2025", "fiscal_period": "Q1", "revenue": "100"}]
        n = RI.ask({"id": "x", "name_zh": "某公司", "name_en": "X"}, rows, income, self.state, root=self.tmp)
        self.assertEqual(n, 2)
        d = os.path.join(self.state, "x", "llm")
        key = [p for p in os.listdir(d) if p.endswith(".ask.json")][0][:-len(".ask.json")]
        with open(os.path.join(d, key + ".answer.json"), "w", encoding="utf-8") as f:
            json.dump({"key": key, "answered_by": "Claude", "at": "2026-12-15T00:00:00Z", "data": {"items": [
                {"axis": "product", "member": "Lic", "kind": "revenue_type", "zh": "许可收入"},
                {"axis": "product", "member": "Big", "kind": "product"}]}}, f)
        got, probs = RI.collect("x", self.state)
        self.assertEqual((got, probs), (2, []))
        self.assertEqual(os.listdir(d), [])                                   # 问题和答案都收走了
        RI.annotate("x", rows, self.state, root=self.tmp)
        self.assertEqual([(r["kind"], r["name_zh"], r["scheme"]) for r in rows],
                         [("revenue_type", "", "product.product.1"), ("product", "", "product.product.1")])
        self.assertNotIn("type_zh", rows[0])                                 # 写进 data/ 的行不带补的叫法，原名不动
        RI.annotate("x", rows, self.state, root=self.tmp, labels=True)
        self.assertEqual((rows[0]["type_zh"], rows[0]["name_zh"], public_zh(rows[0])), ("许可收入", "", "许可收入"))
        self.assertNotIn("type_zh", rows[1])
        self.assertEqual(RI.ask({"id": "x"}, rows, income, self.state, root=self.tmp), 0)

    def test_wrong_answer_is_not_stored(self):
        rows = [row("product", "Big", 80, en="Bigdrug")]
        RI.ask({"id": "x"}, rows, [], self.state, root=self.tmp)
        d = os.path.join(self.state, "x", "llm")
        key = os.listdir(d)[0][:-len(".ask.json")]
        with open(os.path.join(d, key + ".answer.json"), "w", encoding="utf-8") as f:
            json.dump({"data": {"items": [{"axis": "product", "member": "Big", "kind": "region"}]}}, f)
        got, probs = RI.collect("x", self.state)
        self.assertEqual(got, 0)
        self.assertTrue(probs)
        self.assertEqual(RI.load(self.state, "x"), {"items": {}})


class UpdateHook(unittest.TestCase):
    """每天更新时 run.apply 调的 revenue_items：收答案、给没定的项排队、写 kind 和 scheme。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_hook_queues_unknown_items_and_writes_columns(self):
        import datetime as dt
        from agent.adapters.base import Context, Result
        from agent.core import run as RUN
        from agent.core.store import UnifiedStore
        ctx = Context(self.tmp, {}, today=dt.date(2026, 12, 15))
        st = UnifiedStore(os.path.join(self.tmp, "data", "x"))
        st.rows["segments"] = [row("product", "Big", 80, en="Bigdrug"), row("product", "OtherNotItemized", 20, en="Other")]
        res = Result("x")
        RUN.revenue_items({"id": "x", "name_zh": "某公司", "name_en": "X"}, st, ctx, res)
        self.assertEqual([r["kind"] for r in st.rows["segments"]], ["", "residual"])
        self.assertEqual({r["scheme"] for r in st.rows["segments"]}, {"product.other.1"})
        self.assertEqual([n[0] for n in res.notes], ["收入项待分类"])
        asks = os.listdir(os.path.join(self.tmp, "state", "x", "llm"))
        self.assertEqual(len(asks), 1)
        self.assertTrue(asks[0].startswith(RI.PREFIX))


class PageRules(unittest.TestCase):
    def test_readable_split(self):
        part = lambda v, kind: {"value": str(v), "kind": kind}
        self.assertTrue(PD.readable_split([part(60, "region"), part(40, "residual")], 100))
        self.assertFalse(PD.readable_split([part(2, "region"), part(98, "residual")], 100))    # 传奇生物：其他占 98%
        self.assertFalse(PD.readable_split([part(50, "region"), part(50, "residual")], 100))
        self.assertFalse(PD.readable_split([part(101, "region"), part(-1, "region")], 100))
        self.assertTrue(PD.readable_split([part(101, "region"), part(-1, "residual")], 100))

    def test_latest_unreadable_split_is_dropped(self):
        income = [{"fiscal_year": fy, "fiscal_period": "Q1", "months": "3", "revenue": "100", "currency": "USD", "unit": "millions",
                   "period_end": fy + "-03-31"} for fy in ("2024", "2025")]
        seg = []
        for fy, other in (("2024", 30), ("2025", 98)):
            seg += [dict(row("geography", "US", 100 - other, fy, "Q1", fy + "-03-31"), kind="region"),
                    dict(row("geography", "Other", other, fy, "Q1", fy + "-03-31"), kind="residual")]
        axes, _ = PD.revenue_views(income, seg, "USD")
        self.assertNotIn("geography", axes)
        seg[3]["value"], seg[2]["value"] = "30", "70"
        axes, _ = PD.revenue_views(income, seg, "USD")
        self.assertEqual(sorted(axes["geography"]), ["2024Q1", "2025Q1"])

    def test_same_split(self):
        products = [{"quarter": "2025Q1", "area": "Pharma", "total": 90.0}, {"quarter": "2025Q1", "area": "Other", "total": 3.0},
                    {"quarter": "2025Q1", "area": "Animal Health", "total": 10.0}]
        segs = [row("segment", "P", 92, en="Pharmaceutical segment"), row("segment", "A", 10, en="Animal Health")]
        segs[0]["name_en"] = "Pharma segment"
        self.assertTrue(PD.same_split(products, segs))                    # 差的 2 由“其他”分组吸收
        self.assertFalse(PD.same_split(products + [{"quarter": "2025Q1", "area": "Vaccines", "total": 5.0}], segs))
        self.assertFalse(PD.same_split(products + [{"quarter": "2025Q2", "area": "Pharma", "total": 1.0}], segs))   # 分部没覆盖最近一期
        segs[1]["value"] = "30"
        self.assertFalse(PD.same_split(products, segs))

    def test_product_rows_carry_kind_and_lines_are_their_own_group(self):
        seg = [dict(row("product", "Onc", 70, zh="抗肿瘤", source="巨潮"), kind="line", scheme="product.line.1"),
               dict(row("product", "Diff", 30, zh="差额", source="巨潮"), kind="residual", scheme="product.line.1")]
        out, areas = PD.product_rows(seg, {})
        got = {r["product"]: (r["area"], r["kind"], r["scheme"]) for r in out}
        self.assertEqual(got["抗肿瘤"], ("抗肿瘤", "line", "product.line.1"))
        self.assertEqual(got["差额"], ("Other", "residual", "product.line.1"))
        self.assertEqual(areas[-1], "Other")


if __name__ == "__main__":
    unittest.main()
