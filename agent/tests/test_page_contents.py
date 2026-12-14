"""公司页内容清单（page/contents.json）和页面、代码一致；并且能拦住 2026-12-13 那一轮出现过的几类重复。"""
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
        # 产品版图下面的全表，和收入构成的产品列表是同一个量、同一粒度
        reg = copy.deepcopy(self.reg)
        tree = next(c for c in reg["cards"] if c["id"] == "tree")
        tree["items"].append({"id": "tree.table", "name": "产品金额表", "role": "primary", "measure": "营收",
                              "grain": ["当期×产品"], "form": "table", "draws": ["treetable"]})
        html = inject(self.html, "tree", '<table data-draw="treetable"></table>')
        self.assertTrue(self.found(pc.problems(reg, html), "已经在 mix.composition", "tree.table"))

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
        # 页头的资金摘要
        reg = copy.deepcopy(self.reg)
        head = reg["cards"][0]["items"]
        head.append(dict(next(it for it in head if it["role"] == "summary"), id="overview.fund_take", draws=[]))
        self.assertTrue(self.found(pc.problems(reg, self.html), "摘要最多一条"))

    def test_registered_but_missing(self):
        html = self.html.replace('data-draw="bsbars"', 'data-draw="bsbars2"')
        self.assertTrue(self.found(pc.problems(self.reg, html), "登记了 bsbars", "模块 balance 里没有"))

    def test_stale_overlap(self):
        reg = copy.deepcopy(self.reg)
        reg["overlaps"].append({"items": ["kpis.eps", "market.price"], "status": "保留", "why": "试验"})
        self.assertTrue(self.found(pc.problems(reg, self.html), "已经不重叠"))


class Conditions(unittest.TestCase):
    """清单里写的出现条件，和 pagedata.card_subs、funds.drops 里删卡的规则一致。"""
    FLAGS = {"有营收": "has_revenue", "有产品收入": "has_products", "有收入构成": "has_mix", "有价量拆分": "has_prv"}

    def subs(self, cond, ok):
        if cond in self.FLAGS:
            kw = dict(has_revenue=True, has_products=True, has_mix=True, has_prv=True)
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
        return funds.drops(rows)

    def units(self):
        reg = pc.load()
        out = [(c["id"], c.get("co"), c.get("when", "总有")) for c in reg["cards"]]
        return out + [(it["id"], it.get("co"), it.get("when", "总有")) for _, it in pc.items(reg)]

    def test_listed_conditions_match_code(self):
        checked = 0
        for name, co, cond in self.units():
            if cond == "总有" or not co:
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
        for cond in pc.load()["conditions"]:
            if cond == "总有":
                continue
            for k, v in self.subs(cond, False).items():
                if v is None and k in cos:
                    self.assertIn(k, conditional, "代码会删掉 %s，清单却写“总有”" % k)


if __name__ == "__main__":
    unittest.main()
