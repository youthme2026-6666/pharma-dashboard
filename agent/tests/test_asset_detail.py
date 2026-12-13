"""非流动资产验收，完全离线。"""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent.core import asset_detail as assets
from agent.core.pagedata import balance_rows


class AssetDetailTests(unittest.TestCase):
    def test_original_reports(self):
        # 同时覆盖中英文、百万/千元/元、二重小计和上年末比较列。
        for cid, date, key, value in [
            ("hutchmed", "2026-06-30", "related_parties", 44.021),
            ("azn", "2026-06-30", "goodwill", 21181),
            ("azn", "2021-06-30", "ppe", 8357),
            ("hengrui", "2026-03-31", "ppe", None),
            ("insilico", "2026-06-30", "ppe", 6.945),
            ("microport", "2025-12-31", "ppe", 871.677),
            ("xtalpi", "2026-06-30", "ppe", 263.886),
            ("gsk", "2026-03-31", "ppe", 9340),
            ("nvs", "2026-06-30", "intangibles", 42074),
            ("legn", "2023-09-30", "collaboration_lease", 135.997),
            ("bntx", "2023-09-30", "intangibles", 665.5),
        ]:
            with self.subTest(cid=cid, date=date):
                folder = assets.ROOT / "data" / cid
                rows = assets._csv(folder / "balance.csv")
                chart = next(r for r in rows if r["period_end"] == date)
                report = assets.enrich(folder, [chart])[date]
                self.assertTrue(report["url"].startswith("http"))
                self.assertEqual(report["remainder"], 0)
                self.assertAlmostEqual(sum(i["value"] for i in report["items"]), report["total"], places=5)
                self.assertAlmostEqual(sum(chart[k] or 0 for k in (*assets.GROUPS, assets.OTHER)), report["total"], places=5)
                item = next(i for i in report["items"] if i["key"] == key)
                self.assertTrue(item["tag"] and item["zh"])
                if value is not None:
                    self.assertEqual(item["value"], value)
                if date == "2026-06-30" and cid == "azn":
                    self.assertEqual(len(report["items"]), 10)
                    self.assertEqual(report["total"], 87868)
                    self.assertEqual(chart["goodwill_intangibles"], 58904)
                    self.assertEqual(chart["investments"], 2916)

    def test_azn_all_comparatives(self):
        folder = assets.ROOT / "data" / "azn"
        rows = balance_rows(assets._csv(folder / "balance.csv"), "h")
        details = assets.enrich(folder, rows)
        for ref in assets._csv(Path(assets.__file__).parent / "asset_sources" / "azn.csv"):
            item = details[ref["period_end"]]
            self.assertEqual(item["url"], ref["url"])
            self.assertGreaterEqual(len(item["items"]), 9)
            self.assertEqual(item["remainder"], 0)
        rows[0]["total_assets"] += 5
        self.assertNotIn(rows[0]["period_end"], assets.enrich(folder, rows))

    def test_verified_separate_held_for_sale(self):
        folder = assets.ROOT / "data" / "sny"
        rows = balance_rows(assets._csv(folder / "balance.csv"), "h")
        details = assets.enrich(folder, rows)
        date = "2024-06-30"
        chart = next(r for r in rows if r["period_end"] == date)
        self.assertEqual(chart["total_current_assets"], 30079 + 2)
        self.assertEqual(details[date]["total"], 99674)
        self.assertEqual(details[date]["remainder"], 0)
        self.assertEqual(details[date]["total"] + chart["total_current_assets"], chart["total_assets"])

    def setUp(self):
        self.acc = "0000001234-26-000002"
        self.row = dict(currency="USD", source="SEC 10-Q " + self.acc, period_end="2026-06-30",
                        unit="millions", total_assets="1000", total_current_assets="650")
        self.facts = {"us-gaap": {
            k: {"units": {"USD": [dict(accn=self.acc, end="2026-06-30", val=v*1000000)]}}
            for k, v in {"Assets": 1000, "AssetsCurrent": 650, "Goodwill": 130,
                         "IntangibleAssetsNetExcludingGoodwill": 20, "IntangibleAssetsNetIncludingGoodwill": 150,
                         "PropertyPlantAndEquipmentNet": 120, "OtherAssetsNoncurrent": 80}.items()}}

    def test_matching_and_overlaps(self):
        def get(**updates):
            return assets._sec_items(self.facts, dict(self.row, **updates), "us-gaap")

        self.assertEqual([i["value"] for i in get()], [120, 130, 20])
        for invalid in [dict(total_assets=900), dict(currency="EUR"), dict(period_end="2026-03-31"),
                        dict(total_current_assets=900), dict(source="SEC 10-Q 0000001234-26-000001")]:
            self.assertEqual(get(**invalid), [])
        self.facts["us-gaap"]["Goodwill"]["units"]["USD"][0]["start"] = "2026-01-01"
        self.assertEqual([i["value"] for i in get()], [120, 150])
        self.facts["us-gaap"]["PropertyPlantAndEquipmentNet"]["units"]["USD"][0]["val"] = 240000000
        self.assertEqual(get(), [])

    def test_refresh_cache_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            data, state = Path(tmp, "data", "test"), Path(tmp, "state", "test")
            data.mkdir(parents=True)
            state.mkdir(parents=True)
            (state / "state.json").write_text('{"cik":"0000001234"}')
            with (data / "balance.csv").open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=self.row)
                writer.writeheader()
                writer.writerow(self.row)
            chart = dict(self.row)
            with patch.dict("os.environ", SEC_USER_AGENT="offline-test nobody@example.invalid"), patch.object(
                    assets.SEC, "json", return_value=dict(cik=1234, facts=self.facts)) as fetch:
                assets.refresh(Path(tmp))
                assets.refresh(Path(tmp))
                self.assertEqual(fetch.call_count, 1)
            result = assets.enrich(data, [chart])[chart["period_end"]]
            self.assertEqual(result["remainder"], 80)
            self.assertEqual(chart[assets.OTHER], 80)
            self.assertTrue(all(i["value"] != 80 for i in result["items"]))
            cache = state / "asset_detail.json"
            payload = json.loads(cache.read_text())
            payload["cik"] = "9999999999"
            cache.write_text(json.dumps(payload))
            result = assets.enrich(data, [dict(self.row)])[chart["period_end"]]
            self.assertIsNone(result["remainder"])
            self.assertEqual(result["items"], [])
