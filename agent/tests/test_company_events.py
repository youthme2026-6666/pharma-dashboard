"""Coverage and identity checks for the event module on every published company."""
import json
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from agent.core.company_events import CompanyEvents, ProductLinks, _period, _pipeline, _sec_events, _catalysts, _covered, ProductLinks
from agent.core.pagedata import company_page
from master.catalog import Catalog


ROOT = Path(__file__).resolve().parents[2]
# page/calcs.js 的 EVENT_CATS：细类 → 页面上的七类
_CATS = re.search(r"const EVENT_CATS = \[(.*?)\n\];", (ROOT / "page/calcs.js").read_text(encoding="utf8"), re.S).group(1)
CAT_OF = {fine: m.group(1) for m in re.finditer(r"\['([^']+)', '[^']+', \[([^\]]*)\]\]", _CATS)
          for fine in re.findall(r"'([^']+)'", m.group(2))}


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
                    self.assertIn(CAT_OF.get(e["type"], "公司事项"), types)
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


class SecEventTests(unittest.TestCase):
    """证券申报合成事件（company_events._sec_events）：同一次发行合成一行，标题不写表格编号。"""

    @staticmethod
    def f(date, form, acc, what="", name="d424b5.htm"):
        return {"date": date, "form": form, "what": what, "url": "https://www.sec.gov/Archives/edgar/data/1/%s/%s" % (acc, name)}

    def test_one_offering_one_row(self):
        rows = [self.f("2025-06-30", "424B5", "a1"), self.f("2025-06-30", "8-K", "a2", "1.01 重大协议；2.03 新增债务", "8k.htm"),
                self.f("2025-07-01", "424B5", "a3"), self.f("2025-07-01", "424B5", "a4", name="dexfilingfees.htm"),
                self.f("2025-09-01", "8-K", "a5", "2.05 裁员 / 重组", "8k.htm"), self.f("2025-03-05", "S-3ASR", "a6", name="s3.htm"),
                self.f("2025-03-05", "S-3ASR", "a7", name="s3.htm")]
        out = {e["date"]: e for e in _sec_events(rows)}
        self.assertEqual(len(out), 3)
        offer = out["2025-07-01"]
        self.assertEqual(offer["type"], "融资")
        self.assertTrue(offer["url"].endswith("a3/d424b5.htm"))           # 定价后那份，不是费用附件
        self.assertIn("共 4 份", offer["basis"])
        self.assertEqual(out["2025-09-01"]["type"], "重大事项")
        self.assertEqual(out["2025-09-01"]["title"], "裁员或重组")
        self.assertIn("同日共 2 份", out["2025-03-05"]["basis"])
        for e in out.values():
            self.assertNotRegex(e["title"], r"424B|8-K|S-3")


class CatalystEventTests(unittest.TestCase):
    """临床催化剂已揭晓的事件（company_events._catalysts）：只取权益方、读出和监管事件，日期只到月的写成月。"""

    def test_past_readouts_and_decisions_only(self):
        doc = {"tickers": [{"id": "AAA", "dash": "aaa"}, {"id": "BBB", "dash": "bbb"}],
               "events": [
                   {"id": "t.x.readout", "kind": "readout", "title": "X-1 读出", "s": "2025-03-01", "e": "2025-03-31", "p": "M", "past": True,
                    "status": "done", "res": "pos", "rt": "PFS 10 对 6 个月", "dn": "某药", "mid": "sub:x",
                    "src": [{"u": "https://example.org/a"}], "ex": [{"t": "AAA", "k": "own"}, {"t": "BBB", "k": "comp"}]},
                   {"id": "d.x", "kind": "decision", "title": "", "tn": "X-1", "s": "2025-06-02", "e": "2025-06-02", "p": "D", "past": True,
                    "status": "done", "res": "crl", "src": [{"u": "https://example.org/b"}], "ex": [{"t": "AAA", "k": "own"}]},
                   {"id": "e.x", "kind": "earnings", "title": "财报", "s": "2025-07-01", "p": "D", "past": True, "status": "done",
                    "src": [{"u": "https://example.org/c"}], "ex": [{"t": "AAA", "k": "own"}]},
                   {"id": "f.x", "kind": "readout", "title": "未来", "s": "2027-01-01", "p": "Q", "past": None, "status": "upcoming",
                    "src": [{"u": "https://example.org/d"}], "ex": [{"t": "AAA", "k": "own"}]}]}
        out = _catalysts(doc)
        self.assertEqual(set(out), {"aaa"})
        read, crl = sorted(out["aaa"], key=lambda e: e["date"])
        self.assertEqual((read["type"], read["date"], read["date_text"], read["mid"]), ("临床", "2025-03-31", "2025-03", "sub:x"))
        self.assertIn("结果阳性", read["title"])
        self.assertEqual(crl["type"], "申报")                    # 没批的监管决定不算获批
        self.assertTrue(crl["title"].startswith("X-1"))


class CoveredTests(unittest.TestCase):
    """补充来源（催化剂 cat-、交易所公告 ann-）和已有事件记了同一件事时只留一条。"""

    def test_same_event_kept_once(self):
        own = {"id": "primary-1", "type": "获批", "date": "2026-06-09", "product": "泰它西普"}
        ann = {"id": "ann-1", "type": "获批", "date": "2026-06-10", "product": "注射用泰它西普"}
        cat = {"id": "cat-1", "type": "获批", "date": "2026-06-30", "date_text": "2026-06", "product": "泰它西普"}
        other = {"id": "ann-2", "type": "获批", "date": "2026-06-10", "product": "另一个药"}
        rows = [own, ann, cat, other]
        self.assertEqual([r["id"] for r in rows if not _covered(r, rows)], ["primary-1", "ann-2"])
        far = dict(ann, id="ann-3", date="2026-07-20")
        self.assertFalse(_covered(far, [own, far]))


class ScanTests(unittest.TestCase):
    """交易所公告标题里没取到药名时，按这家公司已核对产品的名字找。"""

    class Cat:
        def __init__(self):
            self.maps = {"dashboard": {"co": "co:x"}}
            self.sales = {"co/Ivo": {"product": "prd:ivo", "sub": "sub:ivo"}, "co/Other": {"product": "prd:o", "sub": "sub:o"}}
            self.aliases = {"sub:ivo": [{"text": "ivonescimab", "owner": "sub:ivo"}, {"text": "AK112", "owner": "sub:ivo"},
                                        {"text": "依达方", "owner": "prd:ivo"}],
                            "sub:o": [{"text": "卡度尼利", "owner": "sub:o"}],
                            "sub:pem": [{"text": "帕博利珠", "owner": "sub:pem"}]}

        def names_for(self, sub, product=None):
            return [a for a in self.aliases.get(sub, []) if not product or a["owner"] in (sub, product)]

    def test_scan(self):
        links = ProductLinks(self.Cat(), "co", {"Ivo": "依达方", "Other": "开坦尼"})
        self.assertEqual(links.scan("依达方第三个适应症上市申请获得批准")["product"], "依达方")
        self.assertEqual(links.scan("依达方第三个适应症上市申请获得批准")["product_id"], "prd:ivo")
        self.assertEqual(links.scan("AK112-306研究达到主要终点")["sub_id"], "sub:ivo")
        self.assertEqual(links.scan("XAK1120研究"), {})                       # 研发代号前后连着字母数字的不算
        self.assertEqual(links.scan("依达方对比卡度尼利"), {})                  # 两个药：不挂
        self.assertEqual(links.scan("帕博利珠单抗获批"), {})                    # 别家公司的药
