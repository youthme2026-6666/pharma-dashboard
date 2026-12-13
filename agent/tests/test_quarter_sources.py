"""Regression checks for period selection, original revenue and IR supplements."""
import csv
import datetime as dt
import json
from pathlib import Path
import unittest

from agent.adapters import sec_release
from agent.core.product_sources import merge_segments, supplement

ROOT = Path(__file__).resolve().parents[2]


class Periods(unittest.TestCase):
    def test_quarter_without_ytd(self):
        def parse(month, text):
            info = dict(kind="income", cols=[(year, 3, dt.date(year, month, 1), text) for year in (2026, 2025)],
                        rows=[("Total revenues", ["10", "9"])], unit_text="USD million")
            return sec_release.statement_pages([info], 'USD')[1]
        self.assertIsNone(parse(12, "Three months ended December 31"))
        self.assertIsNone(parse(3, "Q4 2026"))
        self.assertEqual(parse(3, "Q1 2026")["months"], 3)

    def test_revenue_map(self):
        from agent.adapters import cn_pdf as pdf
        src = ROOT / "state/bntx/reports/2023-H1.json"
        record = json.loads(src.read_text(encoding='utf8'))
        record["mapping"]["income"]["revenue"] = [0]
        pdf.finish_record(record, {"id": "bntx", "currency": "EUR"}, None, {})
        self.assertEqual(record["mapping"]["income"]["revenue"], [2])
        self.assertEqual(record["values"]["income"]["prior"]["revenue"], 9571.1)
        with (ROOT / 'data/bntx/income.csv').open(encoding='utf8') as f:
            sales = {r['fiscal_period']: float(r["revenue"]) for r in csv.DictReader(f) if r['fiscal_year'] == '2022'}
        self.assertEqual([sales['Q%d' % i] for i in range(1, 5)], [6374.6, 3196.5, 3461.2, 4278.3])

    def test_workbooks(self):
        for cid, currency, periods, last, brand, sale in [('nvo','DKK',23,79195,'Ozempic',29706),
                                                         ('sny','EUR',7,15233,'Dupixent',None)]:
            rows, totals, regions = supplement(cid)
            self.assertEqual(len(totals), periods)
            self.assertEqual(totals['2026Q3'], last)
            self.assertEqual({r['currency'] for r in rows}, {currency})
            self.assertTrue(all(r['months']=='3' and r['source'].endswith('.xlsx') for r in rows))
            r = next(r for r in rows if r['member']==brand and r['fiscal_year']+r['fiscal_period']=='2026Q3')
            self.assertEqual(int(r['value']), sale or sum(regions['2026Q3', brand]))
            if cid=='nvo':
                self.assertNotIn(('2026Q1',brand),regions)  # only adjusted sales split by region
                self.assertEqual(totals['2026Q1'],96823)
            else:
                self.assertEqual(sum(v for p,v in totals.items() if p.startswith('2025')),46716)

    def test_prefer_native_period(self):
        for cid in ('azn','nvs','nvo','sny','gsk','arwr','bntx'):
            rows, totals, _ = supplement(cid)
            self.assertEqual(len({(r['fiscal_year'], r['fiscal_period'], r['member']) for r in rows}),len(rows))
            self.assertTrue(totals)
            first = dict(rows[0], source='native')
            merged = merge_segments(cid, [first])
            here = [r for r in merged if (r['fiscal_year'],r['fiscal_period']) == (first['fiscal_year'], first['fiscal_period'])]
            self.assertEqual(here, [first])
            self.assertEqual(merge_segments(cid, merged), merged)

    def test_supplemental_period_mix(self):
        for cid, n_half, n_quarters in [('hengrui', 3, 3), ('unitedimaging', 7, 0), ('hutchmed', 11, 0)]:
            folder = ROOT / 'data' / cid
            with (folder/'segments.csv').open(encoding='utf8') as f:
                rows = merge_segments(folder, csv.DictReader(f))
            self.assertEqual(rows, merge_segments(folder, rows))
            periods = {r['fiscal_year']+r['fiscal_period'] for r in rows if r['axis']=='product'}
            self.assertEqual(sum(p[4]=='H' for p in periods), n_half)
            self.assertEqual(sum(p[4]=='Q' for p in periods), n_quarters)
            for r in rows:
                if r['fiscal_period']=='H2':
                    self.assertEqual(r['basis'], 'derived')
                    self.assertIn(' − ', r['source'])
                if r['member']=='InnovativeOncology' and r['fiscal_period']=='Q3':
                    self.assertEqual(float(r['value']),3600)
