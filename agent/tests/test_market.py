"""减重赛道：手工录入的数要自洽（各地区之和等于合计），输出的口径关系要对。不访问网络。"""
import json
import os
import unittest

from agent.market import obesity

HERE = os.path.dirname(os.path.abspath(__file__))


class Inputs(unittest.TestCase):
    def setUp(self):
        self.inp = obesity.load_inputs()

    def test_novo_new_structure_sums(self):
        for y, d in self.inp["novo"]["new"].items():
            for p, v in d["rows"].items():
                self.assertEqual(sum(v[:5]), v[5], "%s %s 各地区之和不等于合计" % (y, p))

    def test_novo_old_structure_sums(self):
        for y, d in self.inp["novo"]["old"].items():
            for grp in ("obesity", "glp1"):
                g = d[grp]
                self.assertEqual(g["nao"] + g["emea"] + g["china"] + g["row"], g["total"], "%s %s" % (y, grp))
                self.assertLessEqual(g["us"], g["nao"])
            self.assertEqual(d["products"]["Wegovy"] + d["products"]["Saxenda"], d["obesity"]["total"])
            self.assertEqual(d["products"]["Ozempic"] + d["products"]["Rybelsus"] + d["products"]["Victoza"], d["glp1"]["total"])

    def test_every_ref_has_source(self):
        for r in self.inp["refs"]:
            self.assertTrue(r["src"].startswith("https://"), r["id"])


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = obesity.build()

    def test_scope_order(self):
        rows = self.data["scopes"][0]
        tot = {}
        for r in rows:
            tot[(r["year"], r["scope"])] = tot.get((r["year"], r["scope"]), 0) + r["usd_m"]
        for y in range(2021, 2027):
            self.assertLessEqual(tot[(y, "A")], tot[(y, "C")] + 1e-6)
            self.assertLessEqual(tot[(y, "C")], tot[(y, "B")] + 1e-6)

    def test_lilly_matches_dashboard(self):
        """礼来按地区分摊后，各地区之和要等于看板里的美国 + 美国以外。"""
        q = obesity.lilly_quarters()
        want = sum(sum(v) for k, d in q.items() if k[0] == 2025 for v in d.values())
        got = sum(r["usd_m"] for r in self.data["realized"][0] if r["company"] == "礼来" and r["year"] == 2025)
        self.assertAlmostEqual(want, got, delta=1)

    def test_bridge_adds_up(self):
        st = {s["step"]: s for s in self.data["bridge"][0]}
        self.assertAlmostEqual(st[1]["usd_bn"] + st[2]["usd_bn"] + st[3]["usd_bn"], st[4]["usd_bn"], delta=0.02)
        self.assertAlmostEqual(st[4]["usd_bn"] + st[5]["usd_bn"] + st[6]["usd_bn"], st[7]["usd_bn"], delta=0.02)

    def test_outputs_have_code(self):
        for name in self.data:
            with open(os.path.join(obesity.OUT, name + ".json"), encoding="utf-8") as f:
                d = json.load(f)
            self.assertTrue(any(m.get("type") == "code" for m in d["meta"]))


class Tracks(unittest.TestCase):
    """四个新赛道：产品加总、病人流、参照对照。"""

    @classmethod
    def setUpClass(cls):
        from agent.market import tracks
        cls.t = tracks
        cls.data = tracks.build()

    def test_every_number_has_a_source(self):
        inp = self.t.load()
        for p in inp["products"]:
            self.assertTrue(p["src"], p["product"])
            lo, mid, hi = p["share"]
            self.assertTrue(0 < lo <= mid <= hi <= 1, p["product"])
        for r in inp["refs"]:
            self.assertTrue(r["src"].startswith("https://"), r["who"])

    def test_summary_adds_up(self):
        prods = self.data["trk_products"][0]
        for s in self.data["trk_summary"][0]:
            ps = [p for p in prods if p["track"] == s["track"]]
            self.assertEqual(s["sum2025"], sum(p["trk2025"] for p in ps))
            self.assertLessEqual(s["sum2025_low"], s["sum2025"])
            self.assertLessEqual(s["sum2025"], s["sum2025_high"])

    def test_flow_is_cases_times_rate_times_cost(self):
        for r in self.data["trk_flow"][0]:
            self.assertAlmostEqual(r["usd_m_mid"], round(round(r["cases"] * r["rate_mid"]) * r["cost_mid"] / 1e6), delta=1)
            self.assertLessEqual(r["usd_m_low"], r["usd_m_mid"])
            self.assertLessEqual(r["usd_m_mid"], r["usd_m_high"])

    def test_refs_have_unique_ids_and_diff(self):
        rows = self.data["trk_refs"][0]
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        for r in rows:
            if r.get("ours"):
                self.assertEqual(r["diff_pct"], round((r["ref_aligned"] - r["ours"]) / r["ours"] * 100))
