"""全景页（/hub/）：把财务看板和疾病金字塔连起来——对照表、实体索引、跳转表、网站生成。不访问网络。
（临床竞争页、统一空间、空间盒子 2026-12 起下线，代码在分支 archive/space-box-clinical。）"""
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agent.core import hub as HB  # noqa: E402
from agent.core import registry as RG  # noqa: E402
from agent.core import site as SITE  # noqa: E402


def _embedded(doc, i):
    m = re.search(r'<script id="%s" type="application/json">(.*?)</script>' % i, doc, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


class Hub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = RG.load(ROOT)
        cls.feed = HB.pyramid_feed(ROOT)
        cls.problems = []
        cls.built = {"lly"}
        cls.idx = HB.build_index(ROOT, cls.reg, cls.built, cls.feed, lambda c: SITE.summary(os.path.join(ROOT, "data"), c), cls.problems)

    def test_inputs_present(self):
        self.assertNotIn("error", self.feed)

    def test_link_table_clean(self):
        """公司对照表：不冲突、不重复；左边的 id 在金字塔里，右边的 id 在公司清单里。"""
        table, problems = HB.link_table(ROOT)
        self.assertEqual(problems, [])
        self.assertEqual(sorted(set(table) - {c["id"] for c in self.feed["companies"]}), [])
        self.assertEqual(sorted(set(table.values()) - {c["id"] for c in self.reg["companies"]}), [])

    def test_no_problems(self):
        self.assertEqual(self.problems, [])

    def test_every_module_entity_is_indexed(self):
        """金字塔里的每个实体、看板里的每家公司在全景页都有一项；跳转表里的键都存在；模块只有看板、金字塔和公司管线。"""
        ents = self.idx["entities"]
        self.assertEqual(set(self.idx["maps"]), {"pyramid", "dash"})
        for rid, key in self.idx["maps"]["dash"].items():
            self.assertIn(key, ents, rid)
        for k, table in self.idx["maps"]["pyramid"].items():
            for src, key in table.items():
                self.assertIn(key, ents, "pyramid/%s:%s → %s" % (k, src, key))
        self.assertEqual(len(self.idx["maps"]["pyramid"]["r"]), len(self.feed["drugs"]))
        live = [c["id"] for c in self.reg["companies"] if c.get("status") != "removed"]
        self.assertEqual(sorted(self.idx["maps"]["dash"]), sorted(live))
        self.assertEqual({m["m"] for e in ents.values() for m in e["mods"]} - {"hub_m_dash", "hub_m_pyr", "hub_m_pipe"}, set())
        self.assertEqual({e["k"] for e in ents.values()} - set(HB.KINDS), set())

    def test_relations_resolve(self):
        ents = self.idx["entities"]
        for key, e in ents.items():
            for lst in (e.get("rel") or {}).values():
                for x in lst:
                    self.assertIn(x, ents, key)

    def test_same_company_across_modules(self):
        """礼来：看板（有页面、有最新一期数字）和金字塔是同一项。"""
        e = self.idx["entities"]["co/lilly"]
        mods = {m["m"]: m for m in e["mods"]}
        self.assertEqual(set(mods) - {"hub_m_pipe"}, {"hub_m_dash", "hub_m_pyr"})      # 有管线数据时还有“公司管线”一栏
        self.assertEqual(e["mods"][0]["m"], "hub_m_dash")
        self.assertEqual(mods["hub_m_dash"]["href"], "../c/lly/")
        rows = {r[0]: r for r in mods["hub_m_dash"]["rows"]}
        self.assertEqual(rows["revenue"][2:], ["money", "USD"])
        self.assertEqual(mods["hub_m_pyr"]["href"], "../pyramid/#c-lilly")
        # 没有页面的公司指向首页卡片
        az = {m["m"]: m for m in self.idx["entities"]["co/az"]["mods"]}
        self.assertEqual(az["hub_m_dash"]["href"], "../#co-azn")

    def test_company_keys(self):
        keys = HB.company_keys(ROOT, self.reg, self.feed)
        self.assertEqual(keys["lly"], "co/lilly")
        self.assertEqual(keys["azn"], "co/az")
        self.assertEqual(keys["crsp"], "co/crispr")    # 两边都有的公司合成一个实体（2026-12-22 补登 16 家）
        self.assertEqual(keys["mindray"], "co/mindray")  # 只在看板里的公司用看板 id

    def test_drug_links_company(self):
        e = self.idx["entities"]["drug/osimertinib"]
        self.assertIn("co/az", e["rel"]["co"])
        self.assertEqual([m["m"] for m in e["mods"]], ["hub_m_pyr"])

    def test_only_built_modules_are_linked(self):
        ents = HB._only_built(self.idx, {"hub_m_dash"})
        for e in ents.values():
            for m in e["mods"]:
                if m["m"] != "hub_m_dash":
                    self.assertNotIn("href", m)


class SiteHub(unittest.TestCase):
    def test_site_has_hub_without_removed_modules(self):
        """网站里有全景页，没有临床竞争页、统一空间、空间盒子；首页有入口；公司页顶部能跳到全景页。
        金字塔换成空目录（它的子进程很慢）。"""
        reg = RG.load(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "_site")
            old = SITE.PYRAMID_DIR
            SITE.PYRAMID_DIR = "no_such_dir"
            try:
                info = SITE.build(ROOT, out, reg, "2026-12-06")
            finally:
                SITE.PYRAMID_DIR = old
            self.assertIn("hub/index.html", info["pages"])
            for p in ("space/index.html", "box/index.html", "pyramid/clinical.html"):
                self.assertNotIn(p, info["pages"])
                self.assertFalse(os.path.exists(os.path.join(out, p)))
            self.assertEqual([x for x in info["problems"] if "全景" in x], [])
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                home = f.read()
            self.assertIn('href="hub/"', home)
            for h in ('href="space/"', 'href="box/"', "clinical.html"):
                self.assertNotIn(h, home)
            with open(os.path.join(out, "hub", "index.html"), encoding="utf-8") as f:
                doc = f.read()
            data = _embedded(doc, "hb-data")
            for h in ("../space/", "../box/", "clinical.html"):
                self.assertNotIn(h, doc)
            lilly = {m["m"]: m for m in data["e"]["co/lilly"]["mods"]}
            self.assertNotIn("href", lilly["hub_m_pyr"])             # 这次没有生成金字塔：不放链接
            with open(os.path.join(out, "c", "lly", "index.html"), encoding="utf-8") as f:
                self.assertIn('href="../../hub/#co/lilly"', f.read())


if __name__ == "__main__":
    unittest.main()
