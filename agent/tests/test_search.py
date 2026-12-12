"""检索层（agent/search/）：规范化、认名字、生成页面、给每个页面加入口。不访问网络。"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from agent.search import build as SB
from agent.search import names as N

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


CASES = json.loads(read(os.path.join(ROOT, "agent", "search", "cases.json")))


class TestKey(unittest.TestCase):
    def test_cases(self):
        for raw, want in CASES["key"]:
            self.assertEqual(N.key(raw), want, raw)

    def test_js_same_as_python(self):
        """两个页面里的 key() 和 Python 一致（机器上没有 node 就跳过）。"""
        node = shutil.which("node")
        if not node:
            self.skipTest("没有 node")
        for rel in ("agent/search/web/widget.js", "agent/search/web/index.html"):
            src = read(os.path.join(ROOT, rel))
            m = re.search(r"/\* key-start \*/(.*?)/\* key-end \*/", src, re.S)
            self.assertIsNotNone(m, rel)
            js = m.group(1) + "\nconsole.log(JSON.stringify(%s.map(c => key(c[0]))));" % json.dumps(CASES["key"], ensure_ascii=False)
            out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(json.loads(out.stdout), [w for _r, w in CASES["key"]], rel)


class TestVariants(unittest.TestCase):
    def test_drug_short(self):
        self.assertIn(("依沃西", "short"), N.drug_variants("依沃西单抗", "name_zh"))

    def test_company_short(self):
        self.assertIn(("恒瑞", "short"), N.company_variants("恒瑞医药"))
        self.assertIn(("Summit", "short"), N.company_variants("Summit Therapeutics"))

    def test_tickers(self):
        v = [t for t, _ in N.ticker_variants("HKEX", "09926")]
        self.assertIn("9926", v)
        self.assertIn("9926.HK", v)

    def test_inn_type(self):
        self.assertEqual(N.latin_type("Dupilumab"), "inn")
        self.assertEqual(N.latin_type("LY3298176"), "code")


class TestLexicon(unittest.TestCase):
    """用仓库里的真实数据建一次名录（只读）。"""
    @classmethod
    def setUpClass(cls):
        cls.L = N.build(ROOT, SB.PENDING)
        cls.ix = N.Index(cls.L)

    def test_resolve_cases(self):
        for q, want in CASES["resolve"]:
            hits = self.ix.search(q, 5)
            self.assertTrue(hits, q)
            got = [self.L.get(h["eid"])["eid"] for h in hits]
            self.assertIn(want, got[:3], q)

    def test_pending_marked(self):
        e = self.L.get("drug:pembrolizumab")
        k = [a for a in e["al"] if a[0] == "K药"]
        self.assertTrue(k and all(s.startswith("待核:") for s in k[0][2]))


class TestBuild(unittest.TestCase):
    def test_build_and_inject(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = os.path.join(tmp, "_site")
            os.makedirs(os.path.join(site, "c", "lly"))
            for p in ("index.html", "c/lly/index.html"):
                with open(os.path.join(site, p), "w", encoding="utf-8") as f:
                    f.write("<html><body><p>x</p></body></html>")
            info = SB.build(ROOT, os.path.join(site, "search"))
            self.assertNotIn("error", info)
            for n in ("index.html", "widget.js", "names.json", "bundle.json", "health.json"):
                self.assertTrue(os.path.exists(os.path.join(site, "search", n)), n)
            page = read(os.path.join(site, "search", "index.html"))
            self.assertNotIn("/*THEME*/", page)
            names = json.loads(read(os.path.join(site, "search", "names.json")))
            self.assertGreater(len(names["ents"]), 1000)
            self.assertEqual(SB.inject_widget(os.path.join(site, "search"), site), 2)
            self.assertEqual(SB.inject_widget(os.path.join(site, "search"), site), 0)   # 不重复加
            deep = read(os.path.join(site, "c", "lly", "index.html"))
            self.assertIn('src="../../search/widget.js"', deep)
            self.assertIn('src="search/widget.js"', read(os.path.join(site, "index.html")))
            self.assertNotIn("data-yc-search", page)                                   # 检索页自己不加


if __name__ == "__main__":
    unittest.main()
