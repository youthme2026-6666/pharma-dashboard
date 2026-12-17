"""临床证据页：数据核对通过、能生成页面、间接比较的算术。"""
import json
import math
import os
import tempfile
import unittest

from evidence import build as EV

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class EvidenceTest(unittest.TestCase):
    def test_all_data_checks(self):
        ds, errs = EV.load_all(ROOT)
        self.assertEqual(errs, [])
        ids = [d["id"] for d in ds]
        for want in ("nsclc", "breast", "crc", "gastric", "hcc", "prostate", "pdac", "obesity", "t2d", "hf", "mash"):
            self.assertIn(want, ids)

    def test_every_trial_has_a_source(self):
        ds, _ = EV.load_all(ROOT)
        for d in ds:
            items = d.get("trials", []) + d.get("pend", []) + d.get("clues", []) + d.get("rows", []) + d.get("h2h", [])
            for t in items:
                self.assertTrue(t.get("src"), "%s/%s 没有来源" % (d["id"], t.get("id")))
                for k in t["src"]:
                    self.assertIn(k, d["src"])

    def test_nsclc_imports_from_pyramid(self):
        ds, _ = EV.load_all(ROOT)
        d = [x for x in ds if x["id"] == "nsclc"][0]
        self.assertGreater(len(d["trials"]), 10)
        self.assertTrue(all(t.get("from") == "pyramid" for t in d["trials"]))

    def test_build_writes_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = EV.build(ROOT, tmp, "2026-12-16")
            self.assertNotIn("error", out)
            with open(os.path.join(tmp, "index.html"), encoding="utf-8") as f:
                doc = f.read()
            self.assertNotIn("{{", doc)
            start = doc.index('<script id="ev-data" type="application/json">') + len('<script id="ev-data" type="application/json">')
            blob = json.loads(doc[start:doc.index("</script>", start)])
            self.assertEqual(len(blob["d"]), out["diseases"])

    def test_bucher_arithmetic_on_hcc(self):
        """IMbrave150 和 CARES-310 都对索拉非尼：间接 HR = 0.64 / 0.66，方差相加。"""
        ds, _ = EV.load_all(ROOT)
        d = [x for x in ds if x["id"] == "hcc"][0]
        t = {x["id"]: x for x in d["trials"]}
        a, b = t["cares310"]["ep"]["os"], t["imbrave150"]["ep"]["os"]
        se = lambda e: (math.log(e["hi"]) - math.log(e["lo"])) / (2 * 1.96)
        hr = a["hr"] / b["hr"]
        s = math.sqrt(se(a) ** 2 + se(b) ** 2)
        self.assertAlmostEqual(hr, 0.97, places=2)
        self.assertLess(math.exp(math.log(hr) - 1.96 * s), 1)
        self.assertGreater(math.exp(math.log(hr) + 1.96 * s), 1)


if __name__ == "__main__":
    unittest.main()
