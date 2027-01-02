"""主数据首批对照表的只读验收。"""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agent.search import names
from master import registry as r


ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class RegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.objects, cls.maps, cls.issues = r.collect(ROOT)

    def test_legacy_coverage_and_references(self):
        cat = read(r.CAT)
        expected = {
            "dashboard": read(r.REGISTRY)["companies"],
            "catalyst_companies": cat["tickers"],
            "pyramid_companies": read(r.PYR + "companies.json"),
            "targets": read(r.PYR + "targets.json"),
            "catalyst_trials": cat["trials"],
            "studies": read(r.PYR + "studies.json"),
        }
        diseases = {x["id"] for k in ("diseases", "catalog") for x in read(r.PYR + k + ".json")}
        diseases.update(cat["dis"])
        diseases.update(x["key"] for x in read(r.PYR + "subtypes.json"))
        for section in ("disease", "subtype"):
            diseases.update(read(r.PYR + "aliases.json")["ids"][section])
        self.assertEqual(set(self.maps["diseases"]), diseases)
        for module, rows in expected.items():
            self.assertEqual(set(self.maps[module]), {x["id"] for x in rows})
        for module, mapping in self.maps.items():
            for old, mid in mapping.items():
                if mid is None:
                    self.assertTrue(any(issue.get("old") == old for issue in self.issues), (module, old))
                else:
                    self.assertIn(mid, self.objects)
        for mid, obj in self.objects.items():
            self.assertRegex(mid, "^(co|dis|tgt|trl):[a-z0-9_.]+$")
            for stmt in obj["stmts"]:
                self.assertTrue((ROOT / stmt["src"]["path"]).is_file())
                self.assertTrue(stmt["src"]["quote"])
                if stmt["status"] == "verified":
                    self.assertTrue(stmt["src"]["date"])
                if stmt["p"] == "is_a":
                    self.assertIn(stmt["v"], self.objects)

    def test_anchors_have_evidence(self):
        for module in ("dashboard", "catalyst_companies"):
            for old, mid in self.maps[module].items():
                self.assertTrue(any(s["p"] == "anchor" for s in self.objects[mid]["stmts"]), old)
        for mid, kind, value in [
                ("co:lly", "cik", "0000059478"), ("co:jnj", "cik", "0000200406"),
                ("co:innovent", "hkex_stock_id", "202911")]:
            self.assertTrue(any(s["v"] == dict(kind=kind, value=value) and s["status"] == "verified"
                                for s in self.objects[mid]["stmts"]))
        self.assertTrue(any(a["text"] == "9926.HK" and a["status"] == "pending"
                            for a in self.objects["co:akeso"]["names"]))

    def test_do_not_merge_parent_or_company_groups(self):
        companies, tickers = self.maps["pyramid_companies"], self.maps["catalyst_companies"]
        self.assertEqual(companies["lilly"], "co:lly")
        self.assertEqual(companies["az"], tickers["AZN"])
        self.assertEqual(companies["summit"], "co:smmt")
        self.assertEqual(companies["roche"], tickers["ROG"])
        self.assertNotEqual(companies["taiho"], tickers["4578.T"])
        self.assertIsNone(companies["illumina_mgi"])
        for mid in ("co:mrk", "co:merckkgaa"):
            names = [n for n in self.objects[mid]["names"] if n["text"] in ("Merck", "默克")]
            self.assertTrue(names)
            self.assertTrue(all(n.get("ambiguous") and n["status"] == "pending" for n in names))

    def test_cninfo_snapshot_matches_listing_and_cached_name(self):
        seen = set()
        for company in read(r.REGISTRY)["companies"]:
            if company["source"] != "cninfo":
                continue
            obj = self.objects["co:" + company["id"]]
            for stmt in obj["stmts"]:
                if stmt["p"] != "anchor" or stmt["status"] != "verified":
                    continue
                hit = json.loads(stmt["src"]["quote"])
                self.assertEqual(stmt["src"]["url"], r.CNINFO_URL)
                self.assertEqual(hit["zwjc"], company["name_zh"])
                self.assertEqual(stmt["v"], {"kind": "cninfo_org_id", "value": hit["orgId"]})
                self.assertTrue(any(li.get("cninfo_org_id") == hit["orgId"] and
                                    li["code"] == hit["code"] for li in company["listings"]))
                seen.add(hit["code"])
        self.assertEqual(seen, set(r.CNINFO))
        altered = dict(r.CNINFO["600276"], orgId="not-the-same-company")
        with patch.dict(r.CNINFO, {"600276": altered}):
            objects, _, issues = r.collect(ROOT)
        self.assertEqual(objects["co:hengrui"]["status"], "pending")
        self.assertTrue(any(q["kind"] == "cninfo_conflict" for q in issues))

    def test_conflicting_links_and_duplicate_cik_do_not_merge(self):
        def modified(root, path):
            data = read(path)
            if path == r.LINKS:
                data["companies"]["lilly"] = "jnj"
            if path == "state/jnj/state.json":
                data["cik"] = "0000059478"
            return data
        with patch.object(r, "_read", modified):
            objects, maps, issues = r.collect(ROOT)
        self.assertIsNone(maps["pyramid_companies"]["lilly"])
        for mid in ("co:jnj", "co:lly"):
            self.assertEqual(objects[mid]["status"], "pending")
        self.assertIn("anchor_conflict", [q["kind"] for q in issues])
        self.assertIn("company_conflict", [q["kind"] for q in issues])

    def test_trial_match_only_by_registry_number(self):
        cat, studies = self.maps["catalyst_trials"], self.maps["studies"]
        self.assertEqual(cat["keynote_189"], "trl:nct02578680")
        self.assertEqual(cat["keynote_189"], studies["keynote189"])
        self.assertEqual(cat["keynote_676_a"], cat["keynote_676_b"])
        self.assertIsNone(cat["keynote_054_keynote_716"])
        self.assertNotEqual(cat["flaura"], studies["flaura"])
        self.assertTrue(any(q.get("key") == "flaura" for q in self.issues))

    def test_legacy_diseases_subtypes_and_target_aliases(self):
        diseases = self.maps["diseases"]
        self.assertEqual(diseases["t2d_obesity:glp1r"], diseases["t2d:glp1r"])
        self.assertNotEqual(diseases["t2d:glp1r"], "tgt:glp1r")
        self.assertIn("NSCLC", [n["text"] for n in self.objects["dis:nsclc"]["names"]])
        self.assertTrue(any(n["text"] == "GLP-1" and n["status"] == "pending"
                            for n in self.objects["tgt:glp1r"]["names"]))

    def test_company_search_redirects_and_ambiguity(self):
        catalog = SimpleNamespace(objects=self.objects, maps=self.maps)
        lex = names.build(ROOT, ROOT / r.SEEDS, catalog=catalog)
        self.assertIs(lex.get("co:t-rog"), lex.get("co:p-roche"))
        self.assertEqual(lex.get("co:roche")["links"], {"cat": "ROG", "pyr": "roche"})
        # Summit 等 16 家已在 dashboard_links.json 登记，直接是同一个实体，不再经过 co:p-summit 跳转
        self.assertEqual(lex.get("co:smmt")["links"],
                         {"dash": "smmt", "cat": "SMMT", "pyr": "summit"})
        self.assertEqual(lex.get("co:p-illumina_mgi")["links"], {"pyr": "illumina_mgi"})
        self.assertNotIn("pyr", lex.get("co:ilmn")["links"])
        self.assertIsNot(lex.get("co:t-4578.t"), lex.get("co:p-taiho"))
        ix = names.Index(lex)
        for query in ("Merck", "默克"):
            exact = {x["eid"] for x in ix.search(query) if x["how"] == "完全一致"}
            self.assertEqual(exact, {"co:mrk", "co:merckkgaa"})
        self.assertEqual(ix.search("德国默克")[0]["eid"], "co:merckkgaa")
        self.assertEqual(ix.search("默沙东")[0]["eid"], "co:mrk")
        self.assertNotIn("伦敦", lex.key_table())

    def test_cli_search_uses_same_crosswalk_without_catalog(self):
        lex = names.build(ROOT)
        self.assertEqual(lex.get("co:smmt")["links"]["pyr"], "summit")
        self.assertEqual(lex.key_table()["merck"], {"co:mrk", "co:merckkgaa"})
