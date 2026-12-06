"""全景页（/hub/）与药城两个三维页面（/space/、/box/）：对照表、实体索引、跳转表、网站生成。不访问网络。"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agent.core import hub as HB  # noqa: E402
from agent.core import registry as RG  # noqa: E402
from agent.core import site as SITE  # noqa: E402

YC = os.path.join(ROOT, HB.YAOCHENG_DIR)


def _embedded(doc, i):
    m = re.search(r'<script id="%s" type="application/json">(.*?)</script>' % i, doc, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


class Hub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = RG.load(ROOT)
        cls.feed = HB.pyramid_feed(ROOT)
        cls.v7, cls.v6 = HB.yaocheng_data(ROOT)
        cls.problems = []
        cls.built = {"lly"}
        cls.idx = HB.build_index(ROOT, cls.reg, cls.built, cls.feed, cls.v7, cls.v6, lambda c: SITE.summary(os.path.join(ROOT, "data"), c), cls.problems)

    def test_inputs_present(self):
        self.assertNotIn("error", self.feed)
        self.assertIsNotNone(self.v7)
        self.assertIsNotNone(self.v6)

    def test_link_tables_clean(self):
        """两张公司对照表：不冲突、不重复；左边的 id 在金字塔或药城里，右边的 id 在公司清单里。"""
        table, problems = HB.link_table(ROOT)
        self.assertEqual(problems, [])
        shared = {c["id"] for c in self.feed["companies"]} | {c["id"] for c in self.v7["cos"]} | set(self.v6["cos"])
        self.assertEqual(sorted(set(table) - shared), [])
        self.assertEqual(sorted(set(table.values()) - {c["id"] for c in self.reg["companies"]}), [])

    def test_no_problems(self):
        self.assertEqual(self.problems, [])

    def test_every_module_entity_is_indexed(self):
        """金字塔、统一空间、空间盒子里的每个实体在全景页都有一项；跳转表里的键都存在。"""
        ents = self.idx["entities"]
        for mod, kinds in self.idx["maps"].items():
            if mod == "dash":
                for rid, key in kinds.items():
                    self.assertIn(key, ents, rid)
                continue
            for k, table in kinds.items():
                for src, key in table.items():
                    self.assertIn(key, ents, "%s/%s:%s → %s" % (mod, k, src, key))
        self.assertEqual(len(self.idx["maps"]["pyramid"]["r"]), len(self.feed["drugs"]))
        self.assertEqual(len(self.idx["maps"]["space"]["co"]), len(self.v7["cos"]))
        self.assertEqual(len(self.idx["maps"]["box"]["tech"]), len(self.v6["tree"]["nodes"]))
        live = [c["id"] for c in self.reg["companies"] if c.get("status") != "removed"]
        self.assertEqual(sorted(self.idx["maps"]["dash"]), sorted(live))

    def test_relations_resolve(self):
        ents = self.idx["entities"]
        for key, e in ents.items():
            for lst in (e.get("rel") or {}).values():
                for x in lst:
                    self.assertIn(x, ents, key)
            for m in e["mods"]:
                for t in m.get("trials", []):
                    self.assertIn(t, self.idx["trials"], key)

    def test_same_company_across_modules(self):
        """礼来：看板（有页面、有最新一期数字）、金字塔、统一空间、空间盒子是同一项。"""
        e = self.idx["entities"]["co/lilly"]
        mods = {m["m"]: m for m in e["mods"]}
        for m in ("hub_m_dash", "hub_m_pyr", "hub_m_space", "hub_m_box"):
            self.assertIn(m, mods)
        self.assertEqual(e["mods"][0]["m"], "hub_m_dash")
        self.assertEqual(mods["hub_m_dash"]["href"], "../c/lly/")
        rows = {r[0]: r for r in mods["hub_m_dash"]["rows"]}
        self.assertEqual(rows["revenue"][2:], ["money", "USD"])
        self.assertEqual(mods["hub_m_pyr"]["href"], "../pyramid/#c-lilly")
        self.assertEqual(mods["hub_m_space"]["href"], "../space/#co.lilly")
        self.assertEqual(mods["hub_m_box"]["href"], "../box/#box.lilly")
        # 没有页面的公司指向首页卡片
        az = {m["m"]: m for m in self.idx["entities"]["co/az"]["mods"]}
        self.assertEqual(az["hub_m_dash"]["href"], "../#co-azn")

    def test_company_keys(self):
        keys = HB.company_keys(ROOT, self.reg, self.feed, self.v7, self.v6)
        self.assertEqual(keys["lly"], "co/lilly")
        self.assertEqual(keys["azn"], "co/az")
        self.assertEqual(keys["crsp"], "co/crsp")      # 只在看板里的公司用看板 id

    def test_drug_links_trials_and_arenas(self):
        e = self.idx["entities"]["drug/osimertinib"]
        self.assertIn("co/az", e["rel"]["co"])
        clin = next(m for m in e["mods"] if m["m"] == "hub_m_clin")
        self.assertTrue(clin["trials"])
        self.assertTrue(all(a[1].startswith("../pyramid/clinical.html#niche-") for a in clin["arenas"]))

    def test_only_built_modules_are_linked(self):
        ents, trials = HB._only_built(self.idx, {"hub_m_dash"})
        for e in ents.values():
            for m in e["mods"]:
                if m["m"] != "hub_m_dash":
                    self.assertNotIn("href", m)
        self.assertTrue(all(t["a"] is None for t in trials.values()))


class Yaocheng(unittest.TestCase):
    def test_site_and_artifact_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            xl = {"space": {"co": {"az": "co/az"}}, "box": {"co": {"az": "co/az"}}}
            p = os.path.join(tmp, "xl.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(xl, f)
            r = subprocess.run([sys.executable, os.path.join(YC, "site.py"), "--out", tmp, "--home", "../", "--hub", "../hub/", "--xlinks", p],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            for k in ("space", "box"):
                with open(os.path.join(tmp, k, "index.html"), encoding="utf-8") as f:
                    doc = f.read()
                self.assertTrue(doc.startswith("<!doctype html>"))
                self.assertEqual(_embedded(doc, "XL"), {"home": "../", "hub": "../hub/", "ids": xl[k]})
                self.assertIn("asOf", _embedded(doc, "DATA"))
            r = subprocess.run([sys.executable, os.path.join(YC, "site.py"), "--out", tmp, "--variant", "artifact"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(os.path.join(tmp, "space.html"), encoding="utf-8") as f:
                art = f.read()
            self.assertFalse(art.lower().startswith("<!doctype"))
            self.assertNotIn("<script id=\"XL\"", art)

    def test_data_json_matches_sources(self):
        """data.json 由 build_data.py 从 yaocheng/ 里的源生成；改了源要重新生成，两者必须一致。"""
        with tempfile.TemporaryDirectory() as tmp:
            dst = os.path.join(tmp, "yc")
            shutil.copytree(YC, dst, ignore=shutil.ignore_patterns("__pycache__"))
            for v in ("v6", "v7"):
                r = subprocess.run([sys.executable, "-I", os.path.join(dst, v, "build_data.py")], cwd=tmp, capture_output=True, text=True, timeout=300)
                self.assertEqual(r.returncode, 0, r.stderr[-800:])
                with open(os.path.join(dst, v, "data.json"), encoding="utf-8") as a, open(os.path.join(YC, v, "data.json"), encoding="utf-8") as b:
                    self.assertEqual(json.load(a), json.load(b), "%s/data.json 和源不一致：先运行 python3 -I yaocheng/%s/build_data.py" % (v, v))


class SiteHub(unittest.TestCase):
    def test_site_has_hub_space_box(self):
        """网站里有全景页、统一空间、空间盒子；首页有入口；公司页顶部能跳到全景页。金字塔换成空目录（它的子进程很慢）。"""
        reg = RG.load(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "_site")
            old = SITE.PYRAMID_DIR
            SITE.PYRAMID_DIR = "no_such_dir"
            try:
                info = SITE.build(ROOT, out, reg, "2026-12-06")
            finally:
                SITE.PYRAMID_DIR = old
            for p in ("hub/index.html", "space/index.html", "box/index.html"):
                self.assertIn(p, info["pages"])
            self.assertEqual([x for x in info["problems"] if "全景" in x or "药城" in x], [])
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                home = f.read()
            for h in ('href="hub/"', 'href="space/"', 'href="box/"'):
                self.assertIn(h, home)
            with open(os.path.join(out, "hub", "index.html"), encoding="utf-8") as f:
                data = _embedded(f.read(), "hb-data")
            lilly = {m["m"]: m for m in data["e"]["co/lilly"]["mods"]}
            self.assertNotIn("href", lilly["hub_m_pyr"])             # 这次没有生成金字塔：不放链接
            self.assertEqual(lilly["hub_m_space"]["href"], "../space/#co.lilly")
            with open(os.path.join(out, "c", "lly", "index.html"), encoding="utf-8") as f:
                self.assertIn('href="../../hub/#co/lilly"', f.read())
            with open(os.path.join(out, "space", "index.html"), encoding="utf-8") as f:
                xl = _embedded(f.read(), "XL")
            self.assertEqual(xl["ids"]["co"]["lilly"], "co/lilly")


if __name__ == "__main__":
    unittest.main()
