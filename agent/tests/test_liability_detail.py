"""分项要能逐期回到原表。所有测试离线。"""
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agent.core import asset_detail as assets, liability_detail as detail
from agent.core.pagedata import balance_rows


class LiabilityTests(unittest.TestCase):
    def setUp(self):
        self.acc = "0000000123-25-000012"
        self.row = dict(period_end="2025-06-30", currency="USD", unit="millions", source="SEC 10-Q "+self.acc,
                        total_assets="400", total_current_assets="100", total_current_liabilities="130",
                        total_liabilities="290", total_debt="101", fiscal_year="2025", fiscal_period="Q2")
        self.tags = dict(Assets=400, AssetsCurrent=100, LiabilitiesCurrent=130, LongTermDebtCurrent=7,
                         ShortTermBorrowings=4, LongTermDebtNoncurrent=90, AccountsPayableCurrent=70)

    def facts(self, taxonomy="us-gaap"):
        return {taxonomy: {k: {"units": {"USD": [{"val": v*1000000, "accn": self.acc, "end": self.row["period_end"]}]}}
                           for k, v in self.tags.items()}}

    def test_sec_split_reconciles_and_rejects_stale_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            data, state = Path(tmp)/"data"/"example", Path(tmp)/"state"/"example"
            data.mkdir(parents=True)
            state.mkdir(parents=True)
            (state/"state.json").write_text('{"cik":"0000000123"}')
            with (data/"balance.csv").open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=self.row)
                writer.writeheader()
                writer.writerow(self.row)
            with patch.dict("os.environ", SEC_USER_AGENT="test test@example.invalid"), patch.object(
                    assets.SEC, "json", return_value=dict(cik=123, facts=self.facts())):
                assets.refresh(Path(tmp))
            rows = balance_rows([self.row])
            assets.enrich(data, rows)
            self.assertEqual([rows[0][k] for k in (detail.SHORT, detail.PAY, "other_current_liabilities",
                                                   detail.LONG, "other_noncurrent_liabilities")], [11, 70, 49, 90, 70])
            cache = state/"asset_detail.json"
            saved = json.loads(cache.read_text())
            saved["liabilities"][self.row["period_end"]]["identity"][-1] = "102"
            cache.write_text(json.dumps(saved))
            rows = balance_rows([self.row])
            assets.enrich(data, rows)
            self.assertIsNone(rows[0][detail.SHORT])
            self.assertEqual(rows[0]["other_current_liabilities"], 130)

    def test_date_currency_accession_ambiguity_and_controls(self):
        get = lambda facts, **r: detail.sec_components(facts, dict(self.row, **r), self.acc)
        self.assertEqual(get(self.facts(), currency="EUR"), {})
        self.assertEqual(get(self.facts(), total_assets="401"), {})
        self.assertEqual(get(self.facts(), period_end="2025-03-31"), {})
        self.assertEqual(get(self.facts(), total_debt="99"), {detail.PAY: 70})
        self.assertEqual(detail.sec_components(self.facts(), self.row, "different"), {})
        facts = self.facts()
        items = facts["us-gaap"]["AccountsPayableCurrent"]["units"]["USD"]
        items.append(dict(items[0], val=69500000))
        self.assertNotIn(detail.PAY, get(facts))
        self.tags["AccountsPayableCurrent"] = 123
        self.assertFalse(get(self.facts()))

    def test_ifrs_never_confuses_trade_and_other_with_trade(self):
        self.tags = dict(Assets=400, CurrentLiabilities=130, CurrentBorrowings=3,
                         NoncurrentBorrowings=98, TradeAndOtherCurrentPayables=11)
        self.assertEqual(detail.sec_components(self.facts("ifrs-full"), self.row, self.acc),
                         {detail.SHORT: 3, detail.LONG: 98})

    def test_azn_full_financing_and_report_lines(self):
        path = assets.ROOT / "data" / "azn"
        rows = balance_rows(assets._csv(path/"balance.csv"), "h")
        info = assets.enrich(path, rows)
        reports = assets._csv(Path(assets.__file__).parent / "asset_sources" / "azn_liabilities.csv")
        for report in reports:
            date = report["period_end"]
            parts = info[date]["liabilities"]
            self.assertEqual(parts["url"], report["url"])
            r = next(r for r in rows if r["period_end"] == date)
            self.assertEqual(sum(parts["lines"].values()), r["total_liabilities"])
            self.assertEqual(r[detail.SHORT] + r[detail.LONG], r["total_debt"])
            self.assertEqual(r[detail.PAY], parts["lines"]["trade_other_payables"])
            self.assertEqual(detail.azn(dict(r, currency="USD", unit="millions"), dict(report, long_leases="999999")),
                             ({}, {}))

    def test_distinct_subitems(self):
        for cid in ("cspc", "akeso", "3sbio"):
            folder = assets.ROOT / "data" / cid
            reports = assets.enrich(folder, assets._csv(folder/"balance.csv"))
            for date, record in reports.items():
                names = [i["zh"] for i in record["items"]]
                self.assertEqual(len(names), len(set(names)), (cid, date))
