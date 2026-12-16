"""发布检查的模块规则：跟公司页内容清单走，没有数据的模块不生成不算缺。"""
import unittest

from agent.core import page_contents
from agent.core.pagedata import apply_subs
from master.check_site import condition_problems, module_problems


def page():
    with open(page_contents.TEMPLATE, encoding="utf-8") as f:
        return f.read() + '<nav class="ly-module-nav"></nav>'


class ModuleProblems(unittest.TestCase):
    def test_full_page_passes(self):
        self.assertEqual(module_problems(page()), [])

    def test_conditional_module_may_be_absent(self):
        # 没有价量拆分、没有产品收入的公司，这几块整块不生成
        doc = apply_subs(page(), {"growth-card": None, "heat-card": None, "tree-card": None, "product-card": None})
        self.assertNotIn('id="growth"', doc)
        self.assertEqual(module_problems(doc), [])

    def test_always_module_required(self):
        doc = page().replace('id="statement"', 'id="statement-old"', 1)
        self.assertIn("缺 statement", module_problems(doc))

    def test_unlisted_module_rejected(self):
        doc = page().replace('<article class="ly-card" id="events"',
                             '<article class="ly-card" id="filings"></article><article class="ly-card" id="events"', 1)
        self.assertIn("清单里没有的模块 filings", module_problems(doc))

    def test_nav_required(self):
        doc = page().replace('<nav class="ly-module-nav"></nav>', "")
        self.assertIn("缺模块导航", module_problems(doc))


class ConditionProblems(unittest.TestCase):
    """发布前逐家核对出现条件（页面 <head> 里的 ly-conditions）。"""

    def doc(self, conds):
        return '<meta name="ly-conditions" content="%s">' % " ".join(conds) + page()

    def test_meta_required(self):
        self.assertTrue(any("没有写出现条件" in p for p in condition_problems(page_contents.load(), {"x": page()})))

    # 第 4 步以后清单里已经没有“条件未实现”的债；这里造三条，检查登记过的先放过、修好以后要删
    DEBTS = [{"rule": "条件未实现", "items": ["kpis.acquired_iprd"], "on": "有外购在研", "fix": "删掉这行"},
             {"rule": "条件未实现", "items": ["flow.iprd_note"], "on": "有外购在研", "fix": "删掉这句"},
             {"rule": "条件未实现", "items": ["market.shares_note"], "on": "美股季报", "fix": "删掉这句"}]

    def test_pending_debts_pass(self):
        reg = dict(page_contents.load(), debts=self.DEBTS)
        conds = set(reg["conditions"]) - {"有外购在研", "美股季报"}
        self.assertEqual(condition_problems(reg, {"x": self.doc(conds)}), [])

    def test_unmet_condition_rejected(self):
        reg = dict(page_contents.load(), debts=[])
        conds = set(reg["conditions"]) - {"美股季报"}
        probs = condition_problems(reg, {"x": self.doc(conds)})
        self.assertIn("x：market.shares_note 只该在“美股季报”的公司出现", probs)

    def test_fixed_debt_must_be_removed(self):
        # 所有公司都满足条件（或者第 4 步已经按条件删掉）时，“条件未实现”这条债要删掉
        reg = dict(page_contents.load(), debts=self.DEBTS)
        probs = condition_problems(reg, {"x": self.doc(reg["conditions"])})
        self.assertTrue(any("已经没有公司违反" in p and "kpis.acquired_iprd" in p for p in probs), probs)


if __name__ == "__main__":
    unittest.main()
