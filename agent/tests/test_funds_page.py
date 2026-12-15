"""公司页的现金流量、现金与资金、股价与估值三块：数据集换算和“没有数据整块删掉”的规则。"""
import os
import tempfile
import unittest

from agent.core import funds as FD
from agent.funding import universe as U


class FundsPage(unittest.TestCase):
    def test_drops(self):
        self.assertEqual(FD.drops({}), {"fd-avg": None, "funds": None, "fund-dt": None, "fund-dd": None,
                                        "market": None, "mk-dt": None, "mk-dd": None, "cashflow": None})
        # 只有半年报的公司：说明里的平均口径换成“最近两个半年”，不写“近四季”
        rows = {"funding": [{"mcap": 10.0, "half": True}], "cash_flow": [{"quarter": "2026H1"}]}
        self.assertEqual(FD.drops(rows)["fd-avg"], "按最近两个半年平均")
        rows = {"funding": [{"mcap": 10.0}], "cash_flow": [{"quarter": "2026Q3"}]}
        self.assertEqual(FD.drops(rows), {"fd-self": None, "miss-mk": None, "miss-cf": None})
        rows = {"funding": [{"mcap": None}], "cash_flow": []}
        self.assertEqual(FD.drops(rows), {"fd-self": None, "market": None, "mk-dt": None, "mk-dd": None, "cashflow": None})
        # 经营现金流为正（自给）：不出月消耗、跑道、分级三张卡
        rows = {"funding": [{"mcap": 1.0, "self_funded": True}], "cash_flow": [{"quarter": "2026Q3"}]}
        self.assertEqual(FD.drops(rows), {"fd-burn": None, "fd-runway": None, "fd-tier": None, "miss-mk": None, "miss-cf": None})

    def test_arrange(self):
        body = ('<section class="ly-kpis" id="kpis"><div></div></section>\n\n<article class="ly-card" id="trend"></article>\n'
                '  <article class="ly-card" id="funds" data-co="funds"><p>x</p></article>\n<article class="ly-card" id="market"></article>')
        moved = FD.arrange(body, {"funding": [{"self_funded": False}]})
        self.assertLess(moved.index('id="funds"'), moved.index('id="trend"'))       # 还在消耗现金：资金挪到核心指标后面
        self.assertEqual(moved.count('id="funds"'), 1)
        self.assertEqual(FD.arrange(body, {"funding": [{"self_funded": True}]}), body)
        self.assertEqual(FD.arrange(body, {}), body)

    def test_rows(self):
        f = {"id": "X", "source_kind": "SEC 10-Q / 10-K", "risk": "留意", "risk_why": "w", "dilution_1y": 3.0, "flags": ["a", "b"],
             "metrics": {"asof": "2026-09-30", "currency": "USD", "liquidity": 600.0, "debt": 100.0, "burn_q": 20.0, "burn_4q": 25.0,
                         "series": [{"end": "2026-09-30", "fp": "2026Q3", "liq": 600.0, "cfo": -60.0, "equity_in": 50.0, "debt_in": 0.0}]},
             "runway": {"q": {"months": 30.0, "end": "2029-03-30", "left": 27.0}, "4q": {"months": 24.0, "end": "2028-09-30", "left": 21.7}},
             "guidance": [{"text": "t", "url": "u", "form": "10-Q", "date": "2026-11-01", "until": {"e": "2028-12-31", "kind": "y", "label": "2028 年内"}}],
             "market_data": {"mcap": 1000.0, "ccy": "USD", "weekly": [["2026-12-04", 10.0]]}}
        out = FD.funding_rows(f, {"asof": "2026-12-09", "thresholds": {"tight": 12, "watch": 24}})
        r = out["funding"][0]
        self.assertEqual(r["net_cash"], 500.0)
        self.assertEqual((r["tier_tight"], r["tier_watch"]), (12, 24))
        self.assertEqual(r["guide_end"], "2028-12-31")
        self.assertEqual(r["flags"], "a | b")
        self.assertEqual(out["price_weekly"], [{"date": "2026-12-04", "close": 10.0}])
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "cashflow.csv"), "w", encoding="utf-8") as fh:
                fh.write("fiscal_year,fiscal_period,period_start,period_end,months,currency,unit,basis,source,cfo,capex,fcf,dividends_paid,buybacks\n"
                         "2026,Q3,2026-07-01,2026-09-30,3,USD,millions,derived,s,-60,2,-62,,\n"
                         "2026,FY,2026-01-01,2026-12-31,12,USD,millions,reported,s,-200,8,-208,,\n")
            cf = FD.cash_flow_rows(d, f["metrics"]["series"])
        self.assertEqual(len(cf), 2)
        self.assertEqual((cf[1]["quarter"], cf[1]["cumulative"], cf[1]["cfo"], cf[1]["equity_in"]), ("2026FY", 1, -200, None))
        self.assertEqual((cf[0]["quarter"], cf[0]["cfo"], cf[0]["equity_in"]), ("2026Q3", -60.0, 50.0))

    def test_universe_from_registry(self):
        co = {"id": "wuxiapptec", "name_zh": "药明康德", "name_en": "WuXi AppTec", "categories": ["supply_chain"], "source": "cninfo",
              "listings": [{"exchange": "SSE", "code": "603259"}, {"exchange": "HKEX", "code": "02359"}]}
        e = U._entry(co)
        self.assertEqual((e["id"], e["quote"], e["dash"]), ("603259.SH", "sh603259", "wuxiapptec"))
        self.assertNotIn("sec_ticker", e)
        e = U._entry({"id": "microport", "name_zh": "微创", "name_en": "MicroPort", "categories": ["devices"], "source": "hkex",
                      "listings": [{"exchange": "HKEX", "code": "00853"}]})
        self.assertEqual((e["id"], e["quote"]), ("0853.HK", "hk00853"))
        e = U._entry({"id": "jnj", "name_zh": "强生", "name_en": "J&J", "categories": ["big_pharma_us"], "source": "sec",
                      "listings": [{"exchange": "NYSE", "code": "JNJ"}]})
        self.assertEqual((e["id"], e["sec_ticker"], e["quote"]), ("JNJ", "JNJ", "jnj.us"))
        ids = [c["id"] for c in U.load()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_match(self):
        common = {"by_id": {"SMMT": {"id": "SMMT", "dash": None}, "JNJ": {"id": "JNJ", "dash": "jnj"}, "0853.HK": {"id": "0853.HK", "dash": None}}}
        smmt = {"id": "smmt", "listings": [{"exchange": "NASDAQ", "code": "SMMT"}]}
        self.assertEqual(FD.match(smmt, {}, common)["id"], "SMMT")
        mp = {"id": "microport", "listings": [{"exchange": "HKEX", "code": "00853"}]}
        self.assertEqual(FD.match(mp, {}, common)["id"], "0853.HK")
        other = {"id": "jnj2", "listings": [{"exchange": "NYSE", "code": "JNJ"}]}
        self.assertIsNone(FD.match(other, {}, common))          # 已经登记给别的看板 id 的不借用

