import csv
from pathlib import Path
import tempfile
import unittest

from agent.core.segment_names import public_en
from agent.search.build import make_bundle
from master.bridge import LegacyDrugs, connect_catalyst
from master.catalog import Catalog, Matcher, evidence_rows, read, quoted, sales_brand
from master.intake import Intake
from master.m import sync

ROOT = Path(__file__).resolve().parents[2]


class Identities(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = Catalog(ROOT).add_sales(ROOT / "data")

    def test_consistency_and_coverage(self):
        c = self.c
        self.assertEqual(c.check(), [])
        self.assertEqual(len(c.maps["pipeline"]), len(read(ROOT / "disease_pyramid/data/pipeline.json")))
        self.assertTrue(all(c.maps["pipeline"].values()))
        self.assertGreater(c.coverage()["sales_matched_rows"], 2500)
        self.assertEqual(c.maps["pyramid_drugs"]["tirzepatide"], "sub:tirzepatide")
        self.assertTrue(c.maps["pyramid_drugs"]["reg_keynote189"].startswith("rgm:"))
        self.assertTrue(all(i in c.objects for i in c.redirects.values()))

    def test_research_code_and_chinese_brand(self):
        resolve = self.c.matcher.resolve
        for names, mid in [
                (["AZD‐9291", "ＡＺＤ９２９１", "泰瑞沙", "奥希替尼", "Tagrisso®"], "sub:osimertinib"),
                (["LY-3298176", "替尔泊肽", "穆峰达", "Mounjaro", "Zepbound"], "sub:tirzepatide"),
                (["可瑞达", "MK-3475", "pembrolizumab"], "sub:pembrolizumab")]:
            self.assertEqual({resolve(n)["id"] for n in names}, {mid})
        self.assertEqual(resolve("Mounjaro", "prd")["id"], "prd:mounjaro")
        self.assertEqual(resolve("Zepbound", "prd")["id"], "prd:zepbound")
        self.assertIsNone(resolve("tirzepatide", "prd")["id"])
        self.assertIsNone(resolve("K药")["id"])
        self.assertIsNone(resolve("Keytruda Qlex")["id"])
        self.assertIsNone(resolve("Mounjaro / Zepbound")["id"])
        self.assertIsNone(resolve("tirzepatid")["id"])
        self.assertEqual(resolve("Merck", "co")["status"], "ambiguous")

    def test_scope_and_ambiguous(self):
        obj = {"sub:" + s: {"names": [dict(text="AB-921", type="code", context="co:"+s, status="verified")],
                            "type": "sub", "stmts": []} for s in ("a", "b")}
        matcher = Matcher(obj)
        self.assertEqual(matcher.resolve("ab921")["status"], "ambiguous")
        self.assertEqual(matcher.resolve("AB-921", company="co:b")["id"], "sub:b")
        self.assertIsNone(matcher.resolve("AB-921", company="co:c")["id"])

    def test_citation_integrity(self):
        self.assertFalse(quoted("MK-347", "MK-3475"))
        bad = dict(sub="osimertinib", names=["XYZ-000"], url="https://www.sec.gov/test", quote="osimertinib")
        with self.assertRaises(ValueError):
            list(evidence_rows([bad]))
        rows = read(ROOT / "master/evidence/drugs.json")
        self.assertEqual(len(list(evidence_rows(list(reversed(rows))))), len(rows))

    def test_financial_corrections(self):
        examples = {"azn/Orphatys": "prd:orpathys", "nvo/Awigli": "prd:awiqli"}
        for k, mid in examples.items():
            self.assertEqual(self.c.sales[k]["product"], mid)
        self.assertEqual(self.c.history["azn/Orphatys"], "Orpathys")
        self.assertEqual(public_en(dict(axis="product", source="SEC 20-F other", member="Orphatys", name_en="Orphatys")), "Orphatys")
        for cid, expect in [("crl", 24), ("gehc", 2)]:
            with (ROOT / "data" / cid / "segments.csv").open(encoding="utf8") as f:
                changed = [r for r in csv.DictReader(f) if public_en(r) != r["name_en"]]
            self.assertGreaterEqual(len(changed), expect)
            self.assertTrue(all(public_en(r) == r["member"] for r in changed))

    def test_brand_sales_lines(self):
        # 收入表“品牌名 + Sales（, Net）”按品牌认；多品牌合计、收入类型不认
        self.assertEqual(sales_brand("TRYNGOLZA Sales, Net"), "TRYNGOLZA")
        self.assertEqual(sales_brand("DAWNZERA Sales"), "DAWNZERA")
        for text in ("TEGSEDI and WAYLIVRA Revenue, Net", "Product sales", "Net product revenue", "SPINRAZA Royalties"):
            self.assertEqual(sales_brand(text), text)
        for k, mid in {"ions/TryngolzaSalesNet": "prd:tryngolza", "ions/DawnzeraSalesNet": "prd:dawnzera",
                       "arwr/Product": "prd:redemplo", "bbio/Attruby": "prd:attruby"}.items():
            self.assertEqual(self.c.sales[k]["product"], mid, k)
        self.assertIsNone(self.c.sales["ions/TegsediAndWaylivra"]["product"])

    def test_snapshot_and_reconciliation(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            sync(self.c, d)
            old = (d / "data/sub.jsonl").read_bytes()
            sync(self.c, d)
            self.assertEqual((d / "data/sub.jsonl").read_bytes(), old)
            legacy = LegacyDrugs("pyramid_drugs", ["tirzepatide"], d / "dist")
            self.assertEqual(legacy.resolve("ＬＹ-３２９８１７６"), {"tirzepatide"})
            self.assertFalse(legacy.resolve("Mounjaro + other"))
            checker = Intake(d / "dist")
            row = dict(axis="product", member="Mounjaro", name_en="穆峰达", name_zh="", value="20")
            self.assertEqual(checker.check("lly", [row]), ([], []))
            self.assertTrue(checker.check("lly", [dict(row, name_en="Zepbound")])[0])
            self.assertTrue(checker.check("lly", [dict(row, name_zh="泰瑞沙")])[0])
            self.assertEqual(checker.check("lly", [dict(row, member="New", name_en="未知")]), ([], ["未知"]))

    def test_consumers(self):
        b, report = make_bundle(ROOT, catalog=self.c)
        rows = [s for s in b["sales"] if s["t"] == "lly" and s["e"] == "drug:tirzepatide"]
        self.assertEqual({s["product"] for s in rows}, {"prd:mounjaro", "prd:zepbound"})
        az = [s for s in b["sales"] if s["t"] == "azn" and s["product"] == "prd:orpathys"]
        self.assertEqual(len(az), 1)
        self.assertEqual(az[0]["per"], "Q")
        self.assertIn("2023Q1", az[0]["p"])
        self.assertTrue(any(s["t"] == "azn" and "2026Q3" in s["p"] for s in b["sales"]))
        self.assertTrue(all("Q" in p for p in az[0]["p"]))
        from agent.core.product_sources import merge_segments
        with (ROOT / "data/azn/segments.csv").open(encoding="utf8") as f:
            raw = merge_segments(ROOT / "data/azn", csv.DictReader(f))
        history = {r["fiscal_period"]: float(r["value"]) for r in raw
                   if r["fiscal_year"] == "2023" and public_en(r) == "Orpathys"}
        self.assertEqual(history["FY"], 44)
        self.assertLessEqual(abs(sum(history["Q%d" % i] for i in range(1, 5)) - 44), 2)
        cat = read(ROOT / "catalyst/dist/site/catalysts.json")
        connect_catalyst(cat, self.c)
        items = [it for it in cat["fin"]["LLY"]["prod"]["items"] if it.get("mid") == "sub:tirzepatide"]
        self.assertEqual({s["product"] for s in items}, {"prd:mounjaro", "prd:zepbound"})
