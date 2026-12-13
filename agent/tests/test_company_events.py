"""Coverage and identity checks for the event module on every published company."""
import json
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from agent.core.company_events import CompanyEvents, ProductLinks, _period, _pipeline
from agent.core.pagedata import company_page
from master.catalog import Catalog


ROOT = Path(__file__).resolve().parents[2]


class CompanyEventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT).add_sales(ROOT / "data")
        cls.feed = CompanyEvents(ROOT, cls.catalog)
        cls.companies = json.loads((ROOT / "companies/registry.json").read_text(encoding="utf8"))["companies"]

    def events(self, co):
        src = ROOT / "data" / co["id"]
        if co["source"] == "lilly_deep":
            return json.loads((src / "events.json").read_text(encoding="utf8"))
        return self.feed.for_company(co, src, company_page(src, co, {}))

    def test_every_company_has_primary_sources_and_working_categories(self):
        doc = (ROOT / "page/index.html").read_text(encoding="utf8")
        types = set(re.findall(r'data-param="et" data-value="([^"]+)"', doc))
        for co in self.companies:
            if co["status"] != "active":
                continue
            with self.subTest(company=co["id"]):
                events = self.events(co)
                self.assertTrue(any(e["type"] != "财报披露" for e in events))
                self.assertEqual(len(events), len({e["id"] for e in events}))
                for e in events:
                    self.assertIn(e["type"], types)
                    self.assertTrue(e["title"].strip())
                    self.assertTrue(urlsplit(e["url"]).hostname)
                    self.assertIn(urlsplit(e["url"]).scheme, ("http", "https"))
                    self.assertRegex(e["quarter"], r"^\d{4}(?:Q[1-4]|H[12])$")

    def test_azn_decision_and_later_disclosure_have_distinct_dates(self):
        co = next(row for row in self.companies if row["id"] == "azn")
        events = self.events(co)
        product = [e for e in events if e["product"] == "Tagrisso"]
        decision = next(e for e in product if e["date"] == "2024-09-25" and e["basis"] == "决定日")
        self.assertEqual(urlsplit(decision["url"]).hostname, "www.fda.gov")
        self.assertIn("AZD9291", decision["aliases"])
        self.assertIn("奥希替尼", decision["aliases"])
        self.assertEqual(decision["product_id"], "prd:tagrisso")
        self.assertEqual(decision.get("product_period", decision["quarter"]), "2024Q3")
        self.assertTrue(any(e["date"] == "2024-11-12" and e["basis"] == "管线披露" for e in product))
        self.assertTrue({"获批", "临床", "管线", "申报", "并购", "产能"}.issubset({e["type"] for e in events}))

    def test_ambiguous_ingredient_does_not_choose_a_brand(self):
        names = {"Mounjaro": "Mounjaro", "Zepbound": "Zepbound"}
        links = ProductLinks(self.catalog, "lly", names)
        self.assertNotIn("product", links.resolve("tirzepatide"))
        self.assertEqual(links.resolve("Mounjaro")["product"], "Mounjaro")
        self.assertEqual(links.resolve("Zepbound")["product"], "Zepbound")
        link = ProductLinks(self.catalog, "azn", {"Tagrisso": "Tagrisso"})
        for label in ("AZD-9291", "奥希替尼", "osimertinib", "泰瑞沙"):
            self.assertEqual(link.resolve(label)["product"], "Tagrisso")
        self.assertNotIn("product", link.resolve("osimertinib + chemotherapy"))

    def test_dates_and_non_events(self):
        profile = {"fiscal_year_end_month": 1}
        self.assertEqual(_period("2025-12-01", [], profile), "2026Q4")
        self.assertEqual(_period("2026-02-01", [], profile), "2027Q1")
        self.assertEqual(_period("2026-02-01", [("2025-11-01", "2026-02-02", "2026Q4")], profile), "2026Q4")
        self.assertEqual(_period("2025-01-01", [], {"half": True}), "2025H1")
        for kind in ("unlisted", "back", "down"):
            self.assertIsNone(_pipeline(dict(kind=kind, quote="x", src="https://example.org", asset="ABC")))
        self.assertIsNone(_pipeline(dict(kind="event", event="approval", asset="ABC")))
