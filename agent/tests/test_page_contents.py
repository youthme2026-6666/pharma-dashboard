"""公司页内容清单（page/contents.json）和页面、代码一致；并且能拦住 2026-12-13 那一轮出现过的几类重复，
以及 2026-12-15 全站检查里查出的放错板块、下钻表默认显示已有走势、说明不分公司类型。"""
import copy
import re
import unittest

from agent.core import funds
from agent.core import page_contents as pc
from agent.core.pagedata import card_subs


def template():
    with open(pc.TEMPLATE, encoding="utf-8") as f:
        return f.read()


def inject(html, block, snippet):
    """把一段 HTML 放进某个模块开头。"""
    i = html.index('id="%s"' % block)
    j = html.index(">", i) + 1
    return html[:j] + snippet + html[j:]


class Consistent(unittest.TestCase):
    def test_registry_matches_template(self):
        self.assertEqual(pc.check(), [])

    def test_doc_is_current(self):
        with open(pc.DOC, encoding="utf-8") as f:
            self.assertEqual(f.read(), pc.render(pc.load()),
                             "docs/page-contents.md 过期：运行 python3 -m agent.core.page_contents")

    def test_module_flag_matches_nav(self):
        """模块导航列的是页面上的 article 卡片；清单的 module 标记、导航名字都和它对得上。"""
        from agent.core.company_modules import SECTIONS
        arts = re.findall(r'<article class="ly-card[^"]*"\s+id="([^"]+)"', template())
        self.assertEqual([c["id"] for c in pc.load()["cards"] if c.get("module")], arts)
        self.assertEqual(list(SECTIONS), arts)


class CatchesPastProblems(unittest.TestCase):
    """每一条对应 2026-12-13 版本里实际出现过的问题。"""

    def setUp(self):
        self.reg, self.html = pc.load(), template()

    def found(self, probs, *words):
        return any(all(w in p for w in words) for p in probs)

    def test_header_restating_kpi(self):
        # 页头复述营收、同比、营业利润率
        html = inject(self.html, "overview", '<b data-draw="kpinum" data-k="revenue_yi">—</b>')
        probs = pc.problems(self.reg, html)
        self.assertTrue(self.found(probs, "kpinum.revenue_yi", "同时出现在"), probs)
        self.assertTrue(self.found(probs, "kpinum.revenue_yi", "没有登记"), probs)

    def test_unregistered_block(self):
        # 不先查清单就加的“营收同比变化”
        html = inject(self.html, "trend", '<div data-draw="growthRevenue"></div>')
        self.assertTrue(self.found(pc.problems(self.reg, html), "growthRevenue", "没有登记"))

    def test_same_view_registered_twice(self):
        # 产品版图下面的全表，和产品版图本身是同一个量、同一粒度
        reg = copy.deepcopy(self.reg)
        tree = next(c for c in reg["cards"] if c["id"] == "tree")
        tree["items"].append({"id": "tree.table", "name": "产品金额表", "role": "primary", "measure": "营收",
                              "grain": ["当期×产品"], "form": "table", "draws": ["treetable"]})
        html = inject(self.html, "tree", '<table data-draw="treetable"></table>')
        self.assertTrue(self.found(pc.problems(reg, html), "已经在 tree.map", "tree.table"))

    def test_product_tab_back_in_mix(self):
        # 收入构成加回“产品”页签：当期各产品已经在产品版图，而且产品只能放在「产品」板块
        reg = copy.deepcopy(self.reg)
        next(it for _, it in pc.items(reg) if it["id"] == "mix.composition")["grain"].append("当期×产品")
        probs = pc.problems(reg, self.html)
        self.assertTrue(self.found(probs, "已经在 mix.composition", "tree.map") or self.found(probs, "已经在 tree.map", "mix.composition"), probs)
        self.assertTrue(self.found(probs, "mix.composition", "只能放在「产品」板块"), probs)

    def test_new_card_must_be_registered(self):
        # “财报导航”卡片
        html = self.html.replace('<article class="ly-card" id="events"',
                                 '<article class="ly-card" id="filings"></article>\n<article class="ly-card" id="events"', 1)
        self.assertTrue(self.found(pc.problems(self.reg, html), "模块顺序"))

    def test_unregistered_co_key(self):
        # 资产负债表里加的“非流动资产明细”
        html = inject(self.html, "balance", '<p data-co="nca">—</p>')
        self.assertTrue(self.found(pc.problems(self.reg, html), "data-co=nca", "没有登记"))

    def test_only_one_summary(self):
        # 页头的产品摘要句加上资金摘要句（2026-12-15 起页头一句摘要都不放）
        reg = copy.deepcopy(self.reg)
        head = reg["cards"][0]["items"]
        take = {"id": "overview.take", "name": "摘要句", "role": "summary", "of": "tree.map", "measure": "营收",
                "grain": ["当期"], "form": "text", "draws": []}
        head += [take, dict(take, id="overview.fund_take")]
        self.assertTrue(self.found(pc.problems(reg, self.html), "摘要最多一条"))

    def test_registered_but_missing(self):
        html = self.html.replace('data-draw="bsbars"', 'data-draw="bsbars2"')
        self.assertTrue(self.found(pc.problems(self.reg, html), "登记了 bsbars", "模块 balance 里没有"))

    def test_stale_debt(self):
        # 已经清掉的问题要从 debts 删掉，清单只能越来越干净
        reg = copy.deepcopy(self.reg)
        reg["debts"].append({"rule": "重复", "items": ["kpis.eps", "market.price"], "on": "每股收益 · 当期", "fix": "试验"})
        self.assertTrue(self.found(pc.problems(reg, self.html), "已经清掉了"))

    def test_no_escape_for_new_duplicates(self):
        # 不再有“保留”“待定”这种例外：各地区增长拆分又写上各地区营收，就是重复，只能去掉
        reg = copy.deepcopy(self.reg)
        regions = next(it for _, it in pc.items(reg) if it["id"] == "growth.regions")
        regions["also"] = [["营收", "当期×地区"]]
        regions["overlaps"] = ["mix.composition"]
        self.assertTrue(self.found(pc.problems(reg, self.html), "已经在 mix.composition", "growth.regions"))

    def test_sparkline_counts_as_trend(self):
        # 核心指标卡的小折线已经画了净利润逐期走势，再加一张净利润走势图算重复
        reg = copy.deepcopy(self.reg)
        next(c for c in reg["cards"] if c["id"] == "statement")["items"].append(
            {"id": "statement.ni_trend", "name": "净利润走势", "role": "primary", "measure": "净利润", "grain": ["逐期"],
             "form": "trend", "draws": ["nitrend"]})
        html = inject(self.html, "statement", '<svg data-draw="nitrend"></svg>')
        self.assertTrue(self.found(pc.problems(reg, html), "已经在 kpis.net_income", "statement.ni_trend"))

    def test_product_grain_only_in_products(self):
        # 按产品拆的只放「产品」板块
        reg = copy.deepcopy(self.reg)
        next(c for c in reg["cards"] if c["id"] == "flow")["items"].append(
            {"id": "flow.products", "name": "各产品营收", "role": "primary", "measure": "毛利", "grain": ["当期×产品"],
             "form": "list", "draws": ["flowprod"]})
        html = inject(self.html, "flow", '<ul data-draw="flowprod"></ul>')
        self.assertTrue(self.found(pc.problems(reg, html), "flow.products", "只能放在「产品」板块"))

    def test_section_order(self):
        # 「产品」板块（第 4 步挪完以后）不能再插回公司营收和利润中间
        a = self.html.index('  <section class="ly-section" id="sec-products"')
        b = self.html.index('  <section class="ly-section" id="sec-events"')
        moved = self.html[:a] + self.html[b:]
        k = moved.index('  <section class="ly-section" id="sec-profit"')
        moved = moved[:k] + self.html[a:b] + moved[k:]
        probs = pc.problems(self.reg, moved)
        self.assertTrue(self.found(probs, "「产品」板块", "不在该在的位置"), probs)
        self.assertTrue(self.found(probs, "模板里的板块和清单不一致"), probs)

    def test_module_in_its_section(self):
        # 模块放在清单写的板块里：清单把现金与资金写进「股价与估值」，模板里它在「资产负债与现金」
        reg = copy.deepcopy(self.reg)
        next(c for c in reg["cards"] if c["id"] == "funds")["section"] = "market"
        probs = pc.problems(reg, self.html)
        self.assertTrue(self.found(probs, "模块 funds 在模板里放在 sec-balance", "sec-market"), probs)

    def test_section_title_matches(self):
        html = self.html.replace('id="sec-products-title">产品 <span class="ly-en">Products</span>',
                                 'id="sec-products-title">产品线 <span class="ly-en">Products</span>', 1)
        self.assertTrue(self.found(pc.problems(self.reg, html), "sec-products", "产品线"))

    def test_every_module_has_a_section(self):
        reg = copy.deepcopy(self.reg)
        next(c for c in reg["cards"] if c["id"] == "market").pop("section")
        self.assertTrue(self.found(pc.problems(reg, self.html), "market", "属于哪个板块"))

    def test_source_default_not_already_drawn(self):
        # 资产负债科目下钻的快捷按钮加上营收：营收走势已经在收入趋势
        reg = copy.deepcopy(self.reg)
        next(it for _, it in pc.items(reg) if it["id"] == "balance_trend.items")["shortcuts"].append("营收")
        probs = pc.problems(reg, self.html)
        self.assertTrue(self.found(probs, "balance_trend.items", "营收", "trend.chart"), probs)
        # 利润表默认显示净利润：净利润的走势已经在核心指标的小折线里
        reg = copy.deepcopy(self.reg)
        next(it for _, it in pc.items(reg) if it["id"] == "statement.table")["default"] = "净利润"
        probs = pc.problems(reg, self.html)
        self.assertTrue(self.found(probs, "statement.table", "净利润", "kpis.net_income"), probs)

    def test_source_offers_no_products(self):
        reg = copy.deepcopy(self.reg)
        next(it for _, it in pc.items(reg) if it["id"] == "balance_trend.items")["offers"].append("产品")
        self.assertTrue(self.found(pc.problems(reg, self.html), "balance_trend.items", "选项里有 产品"))
        reg = copy.deepcopy(self.reg)
        next(it for _, it in pc.items(reg) if it["id"] == "statement.table")["offers"] += ["营收分组", "产品"]
        self.assertTrue(self.found(pc.problems(reg, self.html), "statement.table", "选项里有 产品、营收分组"))

    def test_control_shows_no_numbers(self):
        reg = copy.deepcopy(self.reg)
        next(it for _, it in pc.items(reg) if it["id"] == "mix.period")["shows"] = [["营收", "当期"]]
        self.assertTrue(self.found(pc.problems(reg, self.html), "控件 mix.period"))

    def test_refs_point_at_primary(self):
        # 营收去向里的研发要和核心指标读同一个数：引用必须指向主位置
        reg = copy.deepcopy(self.reg)
        next(it for _, it in pc.items(reg) if it["id"] == "flow.chart")["refs"][0]["of"] = "statement.table"
        self.assertTrue(self.found(pc.problems(reg, self.html), "flow.chart", "研发投入"))


class Conditions(unittest.TestCase):
    """清单里写的出现条件，和 pagedata.card_subs、funds.drops 里删卡的规则一致；还没有代码实现的条件要登记在 debts。"""
    FLAGS = {"有营收": "has_revenue", "有产品收入": "has_products", "有收入构成": "has_mix", "有价量拆分": "has_prv",
             "有外购在研": "has_iprd", "美股季报": "us_quarterly", "产品超过两项": "product_tree"}
    FUNDS = {"有资金数据", "有市值", "有现金流量表", "非自给", "自给", "有净负债"}

    def subs(self, cond, ok):
        if cond in self.FLAGS:
            kw = dict(has_revenue=True, has_products=True, has_mix=True, has_prv=True, has_iprd=True, us_quarterly=True, product_tree=True)
            kw[self.FLAGS[cond]] = ok
            return card_subs(subs={}, **kw)
        row = {"self_funded": False, "mcap": 100.0}
        rows = {"funding": [row], "cash_flow": [{}]}
        if cond == "有资金数据" and not ok:
            rows.pop("funding")
        elif cond == "有市值" and not ok:
            row["mcap"] = None
        elif cond == "有现金流量表" and not ok:
            rows.pop("cash_flow")
        elif cond == "非自给":
            row["self_funded"] = not ok
        elif cond == "自给":
            row["self_funded"] = ok
        elif cond == "有净负债":
            row.update(self_funded=True, net_cash=-100.0 if ok else 50.0, cfo_4q=40.0)
        return funds.drops(rows)

    def units(self):
        reg = pc.load()
        out = [(c["id"], c.get("co"), c.get("when", "总有")) for c in reg["cards"]]
        return out + [(it["id"], it.get("co"), it.get("when", "总有")) for _, it in pc.items(reg)]

    def test_listed_conditions_match_code(self):
        pending = {d["items"][0] for d in pc.load()["debts"] if d["rule"] == pc.CONDITION_DEBT}
        checked = 0
        for name, co, cond in self.units():
            if cond == "总有":
                continue
            if cond not in self.FLAGS and cond not in self.FUNDS:
                self.assertIn(name, pending, "%s：条件“%s”还没有代码实现，要登记在 debts（条件未实现）" % (name, cond))
                continue
            if not co:
                continue
            off, on = self.subs(cond, False), self.subs(cond, True)
            self.assertIn(co, off, "%s：条件“%s”不满足时代码没有删掉它" % (name, cond))
            self.assertIsNone(off[co], name)
            self.assertIsNotNone(on.get(co, "KEEP"), "%s：条件“%s”满足时却被删掉" % (name, cond))
            checked += 1
        self.assertGreaterEqual(checked, 15)

    def test_code_drops_only_listed(self):
        units = self.units()
        cos = {co for _, co, _ in units if co}
        conditional = {co for _, co, cond in units if co and cond != "总有"}
        for cond in list(self.FLAGS) + sorted(self.FUNDS):
            for k, v in self.subs(cond, False).items():
                if v is None and k in cos:
                    self.assertIn(k, conditional, "代码会删掉 %s，清单却写“总有”" % k)

    def test_conditions_for(self):
        """按公司类型推出来的条件：A 股半年报药企、美股季报器械公司、外国发行人。"""
        funds_rows = {"funding": [{"self_funded": True, "mcap": 1.0}], "cash_flow": [{}]}
        flags = dict(has_revenue=True, has_products=False, has_mix=True, has_prv=False, mode="h", has_iprd=False)
        got = pc.conditions_for({"source": "cninfo", "categories": ["china_innovative"]}, flags, funds_rows, "cninfo")
        self.assertTrue({"A股", "半年报告", "药企", "自给", "有市值"} <= set(got), got)
        self.assertFalse({"美股季报", "季度报告", "有外购在研", "有产品收入", "器械"} & set(got), got)
        got = pc.conditions_for({"source": "sec", "categories": ["devices"]}, dict(flags, mode="q", has_iprd=True), {}, "sec")
        self.assertTrue({"美股季报", "季度报告", "有外购在研", "器械"} <= set(got), got)
        self.assertFalse({"有资金数据", "有市值", "药企"} & set(got), got)
        got = pc.conditions_for({"source": "sec", "categories": ["big_pharma_eu"]}, flags, {}, "sec_foreign")
        self.assertIn("外国发行人", got)
        self.assertNotIn("美股季报", got)
        self.assertTrue(set(got) <= set(pc.load()["conditions"]))

    def test_page_conditions(self):
        """不满足条件的项出现在页面上就报错（第 4 步已按条件删掉，清单里不再有“条件未实现”的债）。"""
        reg = pc.load()
        self.assertEqual(pc.page_condition_problems(reg, template(), set(reg["conditions"]))[0], [])
        bad, hit = pc.page_condition_problems(reg, template(), set(reg["conditions"]) - {"有外购在研", "美股季报"})
        self.assertEqual(hit, set())
        self.assertTrue(any("kpis.acquired_iprd" in b and "有外购在研" in b for b in bad), bad)
        self.assertTrue(any("market.shares_note" in b and "美股季报" in b for b in bad), bad)
        bad, _ = pc.page_condition_problems(reg, template(), set(reg["conditions"]) - {"有产品收入"})
        self.assertTrue(any(b.startswith("heat ") for b in bad), bad)
        # 只有一两项产品的公司不生成产品版图
        bad, _ = pc.page_condition_problems(reg, template(), set(reg["conditions"]) - {"产品超过两项"})
        self.assertTrue(any(b.startswith("tree ") for b in bad), bad)


if __name__ == "__main__":
    unittest.main()
