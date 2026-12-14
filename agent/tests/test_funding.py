"""资金层：原话解析、跑道、看板报表读法（不联网）。"""
import datetime as dt
import unittest

from agent.funding import build as B
from agent.funding import collect as C


class Guidance(unittest.TestCase):
    def test_into_year(self):
        g = B.parse_guidance("we believe our cash will be sufficient to fund our operations into 2028.", "2026-11-05")
        self.assertEqual((g["s"], g["e"]), ("2028-01-01", "2028-12-31"))

    def test_half_and_quarter(self):
        g = B.parse_guidance("sufficient to fund operating expenses into the second half of 2027", "2026-11-05")
        self.assertEqual((g["s"], g["e"]), ("2027-07-01", "2027-12-31"))
        g = B.parse_guidance("enough to fund our plans through the first quarter of 2029", "2026-11-05")
        self.assertEqual((g["s"], g["e"]), ("2029-01-01", "2029-03-31"))

    def test_through_year_end(self):
        g = B.parse_guidance("sufficient to fund our operating plan through 2027", "2026-11-05")
        self.assertEqual(g["e"], "2027-12-31")

    def test_month_day(self):
        g = B.parse_guidance("sufficient to fund our operations through at least December 31, 2027, which is", "2026-11-05")
        self.assertEqual(g["e"], "2027-12-31")

    def test_twelve_months(self):
        g = B.parse_guidance("sufficient to fund operations for at least the next 12 months", "2026-11-05")
        self.assertEqual(g["kind"], "12m")

    def test_doubt(self):
        bad = "These conditions raise substantial doubt about our ability to continue as a going concern."
        ok = "Management's plans alleviate the substantial doubt about the Company's ability to continue."
        boiler = ("In accordance with ASU 2014-15, the Company has evaluated whether there are conditions and events that raise "
                  "substantial doubt about the Company's ability to continue as a going concern within one year")
        self.assertEqual(B.doubt_flag([bad, ok, boiler]), [bad])


class Text(unittest.TestCase):
    def test_sentences(self):
        t = C.plain_text("<p>Hello.</p><p>We believe that our existing cash will be <b>sufficient to fund</b> our operations into 2028. Next.</p>")
        s = C.sentences_with(t, C.RUNWAY_RE)
        self.assertEqual(len(s), 1)
        self.assertIn("into 2028", s[0])


class Runway(unittest.TestCase):
    def test_runway_and_risk(self):
        m = {"asof": "2026-09-30", "liquidity": 600.0, "burn_q": 50.0, "burn_4q": 40.0}
        rw = B.runway(m, dt.date(2026, 12, 9))
        self.assertAlmostEqual(rw["q"]["months"], 12.0)
        self.assertAlmostEqual(rw["4q"]["months"], 15.0)
        tag, _ = B.risk(m, rw, [], [], dt.date(2026, 12, 9))
        self.assertEqual(tag, "留意")       # 近四季：15 个月从 9 月底算，到今天还剩 12.7 个月
        self.assertIsNone(B.speedup(rw))
        guide = [{"until": {"e": "2029-06-30"}}]
        tag, _ = B.risk(m, rw, [], guide, dt.date(2026, 12, 9))
        self.assertEqual(tag, "宽")

    def test_self_funded(self):
        m = {"asof": "2026-09-30", "liquidity": 600.0, "burn_q": 0.0, "burn_4q": 0.0}
        rw = B.runway(m, dt.date(2026, 12, 9))
        self.assertTrue(rw["q"]["self_funded"])
        self.assertEqual(B.risk(m, rw, [], [], dt.date(2026, 12, 9))[0], "自给")


class Dash(unittest.TestCase):
    def test_half_yearly_company(self):
        m = B.dash_metrics("akeso")
        self.assertIsNotNone(m)
        self.assertTrue(m["liquidity"] > 0)
        self.assertIn("burn_q", m)

    def test_fx(self):
        fx = {"usdcny": {"rate": 7.0}, "usdhkd": {"rate": 7.8}}
        self.assertAlmostEqual(B.to_report_ccy("HKD", "CNY", fx), 7.0 / 7.8)
        self.assertEqual(B.to_report_ccy("USD", "USD", fx), 1.0)




class Quarters(unittest.TestCase):
    def test_fill_from_financing(self):
        cf = [{"period_end": "2024-12-31", "cfo": -48.7, "months": 3}]
        fin = [{"end": "2024-12-31", "fp": "Q4", "cfo": -48.0}, {"end": "2026-09-30", "fp": "Q3", "cfo": -120.0, "accn": ["a", "b"]}]
        q = B._quarters_cfo(cf, fin)
        self.assertEqual([r["period_end"] for r in q], ["2024-12-31", "2026-09-30"])
        self.assertEqual(q[0]["cfo"], -48.7)          # 构建器有的季度用构建器的
        self.assertEqual(q[1]["cfo"], -120.0)

    def test_floor_guidance_not_used(self):
        import datetime as dt
        g = [{"until": {"s": "2027-11-01", "e": "2027-11-30", "kind": "12m", "label": "x"}}]
        rw = {"4q": {"months": 9, "left": 8}, "q": {"months": 20, "left": 19}}
        self.assertEqual(B.risk({}, rw, [], g, dt.date(2026, 12, 9))[0], "紧")


class Post(unittest.TestCase):
    def test_after_quarter(self):
        s = ["Subsequent to the quarter ended September 30, 2026, the Company received gross proceeds of $2.0 billion from AstraZeneca.",
             "In October 2026, we received gross proceeds of $2.0 billion in connection with the closing of the AstraZeneca Equity Investment.",
             "We may receive up to $500.0 million in milestone payments upon achievement of certain regulatory events.",
             "In March 2026, we received net proceeds of $150.0 million from our public offering."]
        p = B.parse_post(s, dt.date(2026, 9, 30))
        self.assertEqual(p["amount"], 2000.0)
        self.assertTrue(p["gross"])

    def test_dated_and_old(self):
        s = ["On October 5, 2026, the Company completed the closing and received proceeds of $75.5 million.",
             "On June 2, 2026, the Company completed an offering and received net proceeds of $90.0 million."]
        self.assertEqual(B.parse_post(s, dt.date(2026, 9, 30))["amount"], 75.5)
        self.assertIsNone(B.parse_post(s[1:], dt.date(2026, 9, 30)))
        self.assertEqual(B.parse_post(["In October 2026, we received gross proceeds of $2.0 billion in connection with the closing."],
                                      dt.date(2026, 9, 30))["amount"], 2000.0)

    def test_not_money_in(self):
        bad = ["Subsequent Events Sale of Priority Review Vouchers In October 2026, the Company entered into agreements to sell the PRVs "
               "received upon FDA approval of X and Y for $ 210 million and $ 203 million, respectively.",
               "In the event that OrbiMed has not received aggregate Revenue Interest Payments of at least $ 150.0 million on or prior to "
               "March 31, 2028, the Company must make a one-time payment."]
        self.assertIsNone(B.parse_post(bad, dt.date(2026, 9, 30)))
        ok = ["The private placement closed on October 27, 2026, and the Company received gross proceeds of approximately $ 250.0 million."]
        self.assertEqual(B.parse_post(ok, dt.date(2026, 9, 30))["amount"], 250.0)

    def test_signed_dedupe(self):
        s = ["In October 2026, the Company entered into agreements to sell the PRVs for $ 210 million and $ 203 million, respectively.",
             "In October 2026, we entered into a definitive agreement to sell the PRV for a sales price of $210 million."]
        self.assertEqual(len(B.parse_signed(s, dt.date(2026, 9, 30))), 1)


class EquityCheck(unittest.TestCase):
    def test_equity_bigger_than_financing(self):
        sec = {"balance": [{"period_end": "2026-03-31", "cash": 100.0, "short_term_investments": 0.0, "total_debt": None}],
               "cashflow": [{"period_end": "2026-03-31", "months": 3, "cfo": -50.0, "fiscal_year": "2026", "fiscal_period": "Q1"}],
               "financing": [{"end": "2026-03-31", "fy": 2026, "fp": "Q1", "cff": 609.4, "equity_in": 2400.0, "debt_in": 0.0},
                             {"end": "2025-12-31", "fy": 2025, "fp": "Q4", "cff": 300.0, "equity_in": 290.0, "debt_in": 0.0}]}
        m = B.sec_metrics(sec)
        self.assertEqual(m["equity_in_4q"], 2690.0)          # 数照用，只提示
        self.assertIn("2026 Q1", m["equity_note"])
        sec["financing"][0]["cff"] = -1361.0                 # 回购、分红多的季度融资现金流为负：不提示
        self.assertIsNone(B.sec_metrics(sec)["equity_note"])


class ProgramSizeEquity(unittest.TestCase):
    """Praxis：ProceedsFromIssuanceOrSaleOfEquity 在一季、半年、九个月都是 24 亿（像发行额度），改用分项科目。"""

    def test_swap_to_parts(self):
        from agent.adapters import sec_facts as F

        def fact(start, end, val, accn, form="10-Q", filed="2026-05-07"):
            return {"start": start, "end": end, "val": val * 1e6, "accn": accn, "fy": 2026, "fp": "Q1", "form": form, "filed": filed}
        per = [("2026-01-01", "2026-03-31", "q1"), ("2026-01-01", "2026-06-30", "q2"), ("2026-01-01", "2026-09-30", "q3")]
        tags = {
            "NetCashProvidedByUsedInOperatingActivities": [fact(a, b, -80 * (i + 1), c) for i, (a, b, c) in enumerate(per)],
            "NetCashProvidedByUsedInFinancingActivities": [fact(a, b, v, c) for (a, b, c), v in zip(per, (609.4, 614.0, 615.0))],
            "ProceedsFromIssuanceOrSaleOfEquity": [fact(a, b, 2400, c) for a, b, c in per],
            "ProceedsFromIssuanceOfCommonStock": [fact(a, b, v, c) for (a, b, c), v in zip(per, (600.0, 600.0, 600.0))],
        }
        f = F.Facts({"cik": 1, "entityName": "X", "facts": {"us-gaap": {t: {"label": "", "units": {"USD": v}} for t, v in tags.items()}}})
        rows, _, notes = C.cash_flow_extra(f, [(2026, "2026-01-01", None)])
        q1 = next(r for r in rows if r["fp"] == "Q1")
        self.assertEqual(q1["equity_in"], 600.0)
        self.assertTrue(notes)
        tags["ProceedsFromIssuanceOrSaleOfEquity"] = [fact(a, b, v, c) for (a, b, c), v in zip(per, (522.0, 522.0, 522.0))]   # 不是整亿：照用
        f = F.Facts({"cik": 1, "entityName": "X", "facts": {"us-gaap": {t: {"label": "", "units": {"USD": v}} for t, v in tags.items()}}})
        rows, _, notes = C.cash_flow_extra(f, [(2026, "2026-01-01", None)])
        self.assertEqual(next(r for r in rows if r["fp"] == "Q1")["equity_in"], 522.0)
        self.assertFalse(notes)

class EquityNotRecognized(unittest.TestCase):
    """股权融资所得认不出时不能当成 0（Praxis 用自定义科目申报增发；Intellia 年初至今前后科目不一致）。"""

    def facts(self, tags):
        from agent.adapters import sec_facts as F
        return F.Facts({"cik": 1, "entityName": "X", "facts": {"us-gaap": {t: {"label": "", "units": {"USD": v}} for t, v in tags.items()}}})

    def fact(self, start, end, val, accn, form="10-Q"):
        return {"start": start, "end": end, "val": val * 1e6, "accn": accn, "fy": 2026, "fp": "Q1", "form": form, "filed": end}

    def test_cumulative_total_uses_financing_cash_flow(self):
        per = [("2025-01-01", "2025-09-30", "a", "10-Q"), ("2025-01-01", "2025-12-31", "b", "10-K"),
               ("2026-01-01", "2026-03-31", "c", "10-Q")]
        f = self.facts({
            "NetCashProvidedByUsedInOperatingActivities": [self.fact(s, e, -200, a, fm) for s, e, a, fm in per],
            "NetCashProvidedByUsedInFinancingActivities": [self.fact(s, e, v, a, fm) for (s, e, a, fm), v in zip(per, (89.7, 702.2, 609.4))],
            "ProceedsFromIssuanceOrSaleOfEquity": [self.fact(s, e, v, a, fm) for (s, e, a, fm), v in zip(per[1:], (1800, 2400))],
        })
        rows, _, notes = C.cash_flow_extra(f, [(2025, "2025-01-01", "2025-12-31"), (2026, "2026-01-01", None)])
        q4 = next(r for r in rows if r["fy"] == 2025 and r["fp"] == "Q4")
        q1 = next(r for r in rows if r["fy"] == 2026 and r["fp"] == "Q1")
        self.assertAlmostEqual(q4["equity_in"], 612.5)          # 全年和九个月都按融资现金流：同一口径相减
        self.assertEqual(q1["equity_in"], 609.4)
        self.assertTrue(q1.get("equity_proxy"))
        self.assertTrue(any("融资活动现金流净额" in n for n in notes))

    def test_mixed_tags_across_ytd(self):
        per = [("2024-01-01", "2024-09-30", "a", "10-Q"), ("2024-01-01", "2024-12-31", "b", "10-K")]
        f = self.facts({
            "NetCashProvidedByUsedInOperatingActivities": [self.fact(s, e, -300, a, fm) for s, e, a, fm in per],
            "NetCashProvidedByUsedInFinancingActivities": [self.fact(s, e, v, a, fm) for (s, e, a, fm), v in zip(per, (180.0, 182.0))],
            "ProceedsFromIssuanceOfCommonStock": [self.fact("2024-01-01", "2024-12-31", 177, "b", "10-K")],
        })
        rows, _, _ = C.cash_flow_extra(f, [(2024, "2024-01-01", "2024-12-31")])
        q4 = next(r for r in rows if r["fp"] == "Q4")
        self.assertIsNone(q4["equity_in"])                      # 全年 177 − 九个月“没有科目” ≠ 第四季度增发
        f = self.facts({
            "NetCashProvidedByUsedInOperatingActivities": [self.fact(s, e, -300, a, fm) for s, e, a, fm in per],
            "NetCashProvidedByUsedInFinancingActivities": [self.fact(s, e, v, a, fm) for (s, e, a, fm), v in zip(per, (2.0, 179.0))],
            "ProceedsFromIssuanceOfCommonStock": [self.fact("2024-01-01", "2024-12-31", 177, "b", "10-K")],
        })
        rows, _, _ = C.cash_flow_extra(f, [(2024, "2024-01-01", "2024-12-31")])
        self.assertEqual(next(r for r in rows if r["fp"] == "Q4")["equity_in"], 177.0)   # 第四季度真增发：现金流说得通

    def test_unexplained_financing_inflow_flag(self):
        sec = {"balance": [{"period_end": "2026-09-30", "cash": 300, "short_term_investments": 0}],
               "cashflow": [{"fiscal_year": "2026", "fiscal_period": q, "period_end": e, "months": 3, "cfo": -50}
                            for q, e in (("Q4", "2025-12-31"), ("Q1", "2026-03-31"), ("Q2", "2026-06-30"), ("Q3", "2026-09-30"))],
               "financing": [{"fy": 2026, "fp": q, "end": e, "cff": c, "equity_in": 0.0, "debt_in": 0.0, "cfo": -50}
                             for q, e, c in (("Q4", "2025-12-31", 1), ("Q1", "2026-03-31", 400), ("Q2", "2026-06-30", 2), ("Q3", "2026-09-30", 1))]}
        m = B.sec_metrics(sec)
        self.assertTrue(any("没认出" in g for g in m["equity_gaps"]))
        sec["financing"][1]["equity_in"] = None
        m = B.sec_metrics(sec)
        self.assertIsNone(m["equity_in_4q"])
        self.assertTrue(any("认不出" in g for g in m["equity_gaps"]))


class StaleQuote(unittest.TestCase):
    """停牌（微创医疗）和退市后报价串号（Arcellx）。"""

    def price(self, quote, date):
        qf = [""] * 50
        qf[3], qf[30], qf[45] = str(quote), date.replace("-", "") + "161000", "116.48"
        hist = [["2026-08-27", 6.3], ["2026-08-28", 6.24], ["2026-08-31", 6.075]]
        return {"source": "腾讯行情", "symbol": "hk00853", "history": hist, "quote_fields": qf}

    def test_suspended(self):
        co = {"market": "hk", "quote": "hk00853"}
        mk = B.market(self.price(6.075, "2026-12-09"), {}, None, co)
        self.assertEqual((mk["price"], mk["price_date"]), (6.075, "2026-08-31"))
        self.assertEqual(mk["mcap"], 11648.0)
        self.assertIn("停牌", B.stale_flag(mk)[0])

    def test_quote_not_this_company(self):
        co = {"market": "hk", "quote": "hk00853"}
        mk = B.market(self.price(0.069, "2026-11-30"), {}, None, co)
        self.assertNotIn("mcap", mk)
        self.assertIn("不算市值", B.stale_flag(mk)[0])

    def test_fresh(self):
        co = {"market": "hk", "quote": "hk00853"}
        mk = B.market(self.price(6.1, "2026-09-03"), {}, None, co)
        self.assertNotIn("stale", mk)
        self.assertEqual(mk["price_date"], "2026-09-03")
        self.assertEqual(B.stale_flag(mk), [])

if __name__ == "__main__":
    unittest.main()


class _Facts:
    """只够 balance_extra 用的假 XBRL：每个科目一个值（百万），同一份申报。"""
    def __init__(self, vals):
        self.vals = dict(vals, Assets=vals.get("Assets", 1.0))

    def pick(self, tags, key, how, accn=None):
        for t in [tags] if isinstance(tags, str) else tags:
            if t in self.vals:
                return (self.vals[t] * 1e6, t, "A1")
        return None


class DebtTags(unittest.TestCase):
    """2026-12-14：几种以前对不上的债务科目（对不上时债务被当成 0，净现金和企业价值都会算错）。"""
    def debt(self, vals):
        out = C.balance_extra(_Facts(vals), ["2026-09-30"])["2026-09-30"]
        return out["debt_alt"], out["debt_alt_tags"]

    def test_convertible_long_term_notes(self):          # 德康医疗、Moderna、Viking
        self.assertEqual(self.debt({"ConvertibleLongTermNotesPayable": 1243.7}), (1243.7, ["ConvertibleLongTermNotesPayable"]))

    def test_long_term_notes(self):                      # Illumina
        self.assertEqual(self.debt({"LongTermNotesPayable": 1789.0})[0], 1789.0)

    def test_short_term_added_when_no_current_part(self):   # 强生：借款及应付票据只记在 ShortTermBorrowings
        self.assertEqual(self.debt({"LongTermDebtNoncurrent": 35799.0, "ShortTermBorrowings": 8852.0}),
                         (44651.0, ["LongTermDebtNoncurrent", "ShortTermBorrowings"]))

    def test_short_term_not_added_twice(self):           # 百时美施贵宝：已有一年内到期部分，不再加短期借款
        self.assertEqual(self.debt({"LongTermDebtCurrent": 768.0, "LongTermDebtNoncurrent": 41849.0, "ShortTermBorrowings": 1028.0})[0], 42617.0)

    def test_short_term_only(self):                      # 再鼎：只有短期借款
        self.assertEqual(self.debt({"ShortTermBorrowings": 252.365}), (252.365, ["ShortTermBorrowings"]))
