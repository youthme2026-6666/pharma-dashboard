"""发布检查的模块规则：跟公司页内容清单走，没有数据的模块不生成不算缺。"""
import unittest

from agent.core import page_contents
from agent.core.pagedata import apply_subs
from master.check_site import module_problems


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


if __name__ == "__main__":
    unittest.main()
