"""疾病金字塔接入网站：生成 _site/pyramid/、首页入口、公司对照表。不访问网络。"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agent.core import registry as RG  # noqa: E402
from agent.core import site as SITE  # noqa: E402

PYR = os.path.join(ROOT, SITE.PYRAMID_DIR)


class PyramidSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = RG.load(ROOT)

    def test_link_table_points_to_real_companies(self):
        with open(os.path.join(PYR, "config", "dashboard_links.json"), encoding="utf-8") as f:
            table = json.load(f)["companies"]
        with open(os.path.join(PYR, "data", "companies.json"), encoding="utf-8") as f:
            pyr_ids = {c["id"] for c in json.load(f)}
        reg_ids = {c["id"] for c in self.reg["companies"]}
        self.assertTrue(table)
        self.assertEqual(sorted(set(table) - pyr_ids), [], "对照表里有金字塔没有的公司")
        self.assertEqual(sorted(set(table.values()) - reg_ids), [], "对照表里有公司清单没有的公司")

    def test_links_prefer_company_pages(self):
        links = SITE.pyramid_links(ROOT, self.reg, built={"lly"})
        self.assertEqual(links.get("lilly"), "../c/lly/")
        self.assertEqual(links.get("pfizer"), "../#co-pfe")

    def test_pyramid_data_has_no_errors(self):
        r = subprocess.run([sys.executable, os.path.join(PYR, "pyr.py"), "check", "--level", "error"], cwd=PYR, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-800:])

    def test_site_contains_pyramid(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "_site")
            info = SITE.build(ROOT, out, self.reg, "2026-11-30")
            self.assertEqual([x for x in info["problems"] if "金字塔" in x], [], info["problems"])
            self.assertIn("pyramid/index.html", info["pages"])
            self.assertNotIn("pyramid/clinical.html", info["pages"])     # 临床竞争页 2026-12 起下线
            with open(os.path.join(out, "pyramid", "index.html"), encoding="utf-8") as f:
                page = f.read()
            self.assertTrue(page.startswith("<!doctype html>"))
            self.assertIn('"home":"../"', page)
            self.assertIn('"lilly":"../c/lly/"', page)
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                home = f.read()
            self.assertIn('href="pyramid/"', home)
            self.assertIn("Disease Pyramid", home)
            self.assertIn('id="co-lly"', home)

    def test_site_survives_missing_pyramid(self):
        """金字塔目录缺失时只记提醒，首页照常生成、没有入口。"""
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "_site")
            old = SITE.PYRAMID_DIR
            SITE.PYRAMID_DIR = "no_such_dir"
            try:
                info = SITE.build(ROOT, out, self.reg, "2026-11-30")
            finally:
                SITE.PYRAMID_DIR = old
            self.assertTrue([x for x in info["problems"] if "金字塔" in x])
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                self.assertNotIn('href="pyramid/"', f.read())


if __name__ == "__main__":
    unittest.main()
