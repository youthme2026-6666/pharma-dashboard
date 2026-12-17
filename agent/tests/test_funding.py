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

class PriceHistory(unittest.TestCase):
    """日线接口整批出错时（2026-12-16 晚 85 家 HTTP 501）：再试一次，还不行就沿用上次够新的日线，不拿空的覆盖。"""

    def setUp(self):
        self._q, self._h = C.tencent_quote, C.tencent_history
        C.tencent_quote = lambda sym: ["200", "Lilly", "LLY.N"] + ["0"] * 50

    def tearDown(self):
        C.tencent_quote, C.tencent_history = self._q, self._h

    def test_retry_then_ok(self):
        calls = []

        def hist(sym):
            calls.append(sym)
            if len(calls) <= 5:          # 第一轮 5 个代码写法全出错
                raise RuntimeError("HTTP Error 501: Not Implemented")
            return [["2026-12-16", 1331.11]]
        C.tencent_history = hist
        slept = []
        out = C.prices({"quote": "lly.us"}, sleep=slept.append)
        self.assertEqual(out["history"], [["2026-12-16", 1331.11]])
        self.assertNotIn("history_error", out)
        self.assertNotIn("history_kept", out)
        self.assertEqual(slept, [3])

    def test_keep_recent_old_history(self):
        def hist(sym):
            raise RuntimeError("HTTP Error 501: Not Implemented")
        C.tencent_history = hist
        old = {"fetched": dt.date.today().isoformat(), "history": [[(dt.date.today() - dt.timedelta(days=1)).isoformat(), 10.0]],
               "history_symbol": "usLLY.N"}
        out = C.prices({"quote": "lly.us"}, old, sleep=lambda s: None)
        self.assertEqual(out["history"], old["history"])
        self.assertEqual(out["history_kept"]["fetched"], old["fetched"])
        self.assertIn("501", out["history_error"])

    def test_old_history_too_old_not_kept(self):
        old = {"fetched": "2026-12-01", "history": [["2026-12-01", 10.0]]}
        out = C.keep_history({"history_error": "x"}, old, today=dt.date(2026, 12, 16))
        self.assertNotIn("history", out)

    def test_suspended_stock_history_kept(self):
        # 停牌股的日线停在几个月前，只要是近几天取的就沿用，停牌判断（build.STALE_DAYS）才不会丢
        old = {"fetched": "2026-12-16", "history": [["2026-09-01", 20.0]]}
        out = C.keep_history({"history_error": "x"}, old, today=dt.date(2026, 12, 17))
        self.assertEqual(out["history"], [["2026-09-01", 20.0]])

    def test_kept_twice_keeps_first_fetch_date(self):
        old = {"fetched": "2026-12-16", "history": [["2026-12-15", 10.0]], "history_kept": {"fetched": "2026-12-15", "last": "2026-12-15"}}
        out = C.keep_history({}, old, today=dt.date(2026, 12, 17))
        self.assertEqual(out["history_kept"]["fetched"], "2026-12-15")

    def test_one_day_stub_is_not_history(self):
        # 正确的写法 501，别的后缀只回当天一条：不算取到，沿用上次的
        def hist(sym):
            if sym == "usLLY.N":
                raise RuntimeError("HTTP Error 501: Not Implemented")
            return [["2026-12-16", 1331.11]] if sym == "usLLY.AM" else []
        C.tencent_history = hist
        old = {"fetched": dt.date.today().isoformat(), "history": [["2026-12-%02d" % d, 10.0] for d in range(1, 26)], "history_symbol": "usLLY.N"}
        out = C.prices({"quote": "lly.us"}, old, sleep=lambda s: None)
        self.assertEqual(len(out["history"]), 25)
        self.assertIn("history_kept", out)
        out = C.prices({"quote": "lly.us"}, None, sleep=lambda s: None)
        self.assertEqual(out["history"], [["2026-12-16", 1331.11]])    # 没有可沿用的，就用这一条

    def test_short_history_ok_when_nothing_failed(self):
        # 刚上市的股票日线本来就短；没有写法出错时照收
        C.tencent_history = lambda sym: [["2026-12-15", 9.0], ["2026-12-16", 9.5]] if sym == "hk09999" else []
        out = C.prices({"quote": "hk09999"}, sleep=lambda s: self.fail("不该等"))
        self.assertEqual(len(out["history"]), 2)

    def test_no_data_is_not_retried(self):
        calls = []
        C.tencent_history = lambda sym: calls.append(sym) or []
        out = C.prices({"quote": "hk00013"}, sleep=lambda s: self.fail("不该等"))
        self.assertNotIn("history", out)
        self.assertEqual(calls, ["hk00013"])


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


class CustomEquity(unittest.TestCase):
    """增发所得用公司自定义科目（companyfacts 里没有）：到申报正文的内联 XBRL 里找。"""
    CTX = ('<xbrli:context id="ytd"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier></xbrli:entity>'
           '<xbrli:period><xbrli:startDate>2026-01-01</xbrli:startDate><xbrli:endDate>2026-09-30</xbrli:endDate></xbrli:period></xbrli:context>'
           '<xbrli:context id="dim"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier><xbrli:segment>'
           '<xbrldi:explicitMember dimension="a">b</xbrldi:explicitMember></xbrli:segment></xbrli:entity>'
           '<xbrli:period><xbrli:startDate>2026-01-01</xbrli:startDate><xbrli:endDate>2026-09-30</xbrli:endDate></xbrli:period></xbrli:context>')

    def num(self, name, ctx, text, scale="3", extra=""):
        return '<ix:nonFraction name="%s" contextRef="%s" unitRef="usd" scale="%s"%s>%s</ix:nonFraction>' % (name, ctx, scale, extra, text)

    def test_reads_custom_offering_tags_only(self):
        html = self.CTX + "".join([
            self.num("dyn:ProceedsFromIssuanceOfCommonStockAndPreFundedWarrantsNetOfIssuanceCosts", "ytd", "756,012"),
            self.num("dyn:SaleOfStockProceedsNetOfCosts", "ytd", "756,012"),                 # 附注里同一笔钱换个名字：只算一次
            self.num("dyn:ProceedsFromExerciseOfStockOptions", "ytd", "1,234"),              # 期权行权不算股权融资
            self.num("us-gaap:ProceedsFromIssuanceOfCommonStock", "ytd", "9,999"),           # 标准科目 companyfacts 已有
            self.num("dyn:ProceedsFromAtTheMarketOffering", "dim", "99,000"),                # 带维度的不算
            self.num("dyn:ProceedsFromAtTheMarketOffering", "ytd", "50.5", scale="6"),
            self.num("dyn:ProceedsFromSaleOfMarketableSecurities", "ytd", "5,000"),          # 投资活动
            self.num("dyn:ProceedsFromNetIssuanceOfCommonStockUnderEquityBasedCompensationPlans", "ytd", "2,000"),  # 员工股权激励
        ])
        self.assertEqual(C.ix_custom_equity(html, "2026-01-01", "2026-09-30"),
                         [("ProceedsFromIssuanceOfCommonStockAndPreFundedWarrantsNetOfIssuanceCosts", 756.012),
                          ("ProceedsFromAtTheMarketOffering", 50.5)])
        self.assertEqual(C.ix_custom_equity(html, "2026-07-01", "2026-09-30"), [])
        # 补不上时记下正文里看到的 Proceeds 科目（含标准科目、带维度的），给维护者核对
        seen = dict(C.ix_proceeds_seen(html, "2026-01-01", "2026-09-30"))
        self.assertEqual(seen["dyn:ProceedsFromAtTheMarketOffering（带维度）"], 99.0)
        self.assertEqual(seen["us-gaap:ProceedsFromIssuanceOfCommonStock"], 9.999)

    def test_fill_only_within_gap(self):
        def vals():
            return {"9M": {"_accn": "a", "_start": "2026-01-01", "_end": "2026-09-30", "cff": 900.0, "debt_in": 100.0,
                           "equity_in": 0.0, "_eq_tags": []}}
        notes = []
        v = vals()
        C.fill_custom_equity(v, lambda *a: {"hits": [("ProceedsFromOffering", 790.0)], "seen": []}, notes, "2026")
        self.assertEqual(v["9M"]["equity_in"], 790.0)
        self.assertEqual(v["9M"]["_eq_tags"], ["ProceedsFromOffering（申报正文）"])
        # 比缺口（800）多出 5% 以上：只取最大的一个科目，还多就不补，留下说明
        v = vals()
        C.fill_custom_equity(v, lambda *a: [("A", 700.0), ("B", 300.0)], notes, "2026")
        self.assertEqual(v["9M"]["equity_in"], 700.0)
        v = vals()
        C.fill_custom_equity(v, lambda *a: [("A", 1200.0)], notes, "2026")
        self.assertEqual(v["9M"]["equity_in"], 0.0)
        self.assertIn("没有补", notes[-1])
        v = vals()
        C.fill_custom_equity(v, lambda *a: {"hits": [], "seen": [("us-gaap:ProceedsFromIssuanceOfCommonStock（带维度）", 170.0)]}, notes, "2026")
        self.assertEqual(v["9M"]["equity_in"], 0.0)
        self.assertEqual(v["9M"]["_eq_seen"], [("us-gaap:ProceedsFromIssuanceOfCommonStock（带维度）", 170.0)])
        # 没有缺口的期间不去读申报
        v = vals()
        v["9M"]["equity_in"] = 795.0
        C.fill_custom_equity(v, lambda *a: self.fail("不该读申报"), [], "2026")


class DimensionEquity(unittest.TestCase):
    """标准股权科目只按维度分项列时（companyfacts 里没有合计），同一科目、同一维度的各成员相加。"""
    def ctx(self, cid, members):
        dims = "".join('<xbrldi:explicitMember dimension="%s">%s</xbrldi:explicitMember>' % m for m in members)
        seg = "<xbrli:segment>%s</xbrli:segment>" % dims if members else ""
        return ('<xbrli:context id="%s"><xbrli:entity><xbrli:identifier scheme="x">1</xbrli:identifier>%s</xbrli:entity>'
                '<xbrli:period><xbrli:startDate>2026-01-01</xbrli:startDate><xbrli:endDate>2026-06-30</xbrli:endDate></xbrli:period></xbrli:context>'
                % (cid, seg))

    def test_sum_members_of_one_axis(self):
        axis = "us-gaap:SubsidiarySaleOfStockAxis"
        html = (self.ctx("atm", [(axis, "mlys:AtTheMarketMember")]) + self.ctx("pub", [(axis, "mlys:PublicOfferingMember")]) +
                self.ctx("two", [(axis, "mlys:PublicOfferingMember"), ("us-gaap:ClassOfStockAxis", "us-gaap:CommonStockMember")]) +
                self.ctx("cls", [("us-gaap:ClassOfStockAxis", "us-gaap:CommonStockMember")]))
        num = lambda c, v: '<ix:nonFraction name="us-gaap:ProceedsFromIssuanceOfCommonStock" contextRef="%s" scale="6">%s</ix:nonFraction>' % (c, v)  # noqa: E731
        html += num("atm", "20.2") + num("pub", "150") + num("two", "999") + num("cls", "170.2")
        self.assertEqual(C.ix_dimension_equity(html, "2026-01-01", "2026-06-30"),
                         [("ProceedsFromIssuanceOfCommonStock / SubsidiarySaleOfStockAxis", 170.2),
                          ("ProceedsFromIssuanceOfCommonStock / ClassOfStockAxis", 170.2)])

    def test_fill_takes_one_dimension_within_gap(self):
        v = {"H1": {"_accn": "a", "_start": "2026-01-01", "_end": "2026-06-30", "cff": 280.0, "debt_in": 97.5,
                    "equity_in": 0.0, "employee_in": 8.0, "_eq_tags": []}}
        got = {"hits": [], "dims": [("ProceedsFromIssuanceOfCommonStock / SubsidiarySaleOfStockAxis", 170.2),
                                    ("ProceedsFromIssuanceOfCommonStock / ClassOfStockAxis", 170.2)]}
        C.fill_custom_equity(v, lambda *a: got, [], "2026")
        self.assertEqual(v["H1"]["equity_in"], 170.2)          # 两个维度是同一笔钱，只取一个
        # 扣掉员工行权后缺口不到 25 百万：不去读申报
        v = {"H1": {"_accn": "a", "_start": "2026-01-01", "_end": "2026-06-30", "cff": 120.0, "debt_in": 0.0,
                    "equity_in": 0.0, "employee_in": 110.0, "_eq_tags": []}}
        C.fill_custom_equity(v, lambda *a: self.fail("不该读申报"), [], "2026")


class SharedBalanceTags(unittest.TestCase):
    """短期投资、债务的备选科目：看板的资产负债表和资金层用同一套。"""
    def test_same_lists(self):
        from agent.adapters import sec_facts as F
        self.assertIs(C.STI_EXTRA, F.STI_ALT)
        self.assertIs(C.DEBT_SETS, F.DEBT_ALT_SETS)

    def test_alt_debt(self):
        from agent.adapters import sec_facts as F
        have = {"LongTermDebt": 586.9, "ShortTermBorrowings": 10.0}
        pick = lambda tags: (have[tags[0]], tags[0]) if tags[0] in have else None  # noqa: E731
        self.assertEqual(F.alt_debt(pick), (596.9, ["LongTermDebt", "ShortTermBorrowings"]))
        have = {"SecuredDebtCurrent": 8.0, "SecuredLongTermDebt": 90.273}
        self.assertEqual(F.alt_debt(pick), (98.273, ["SecuredDebtCurrent", "SecuredLongTermDebt"]))
        self.assertEqual(F.alt_debt(lambda tags: None), (None, []))
        have = {"DebtSecuritiesCurrent": 523.399}
        self.assertEqual(F.alt_sti(pick), (523.399, "DebtSecuritiesCurrent"))

    def test_alt_debt_needs_long_term_part(self):
        from agent.adapters import sec_facts as F
        pick = lambda have: (lambda tags: (have[tags[0]], "x") if tags[0] in have else None)  # noqa: E731
        # Ionis 2026：一年内到期的可转债还清（0），长期部分记在别的科目：不能说没有债务
        self.assertEqual(F.alt_debt(pick({"ConvertibleDebtCurrent": 0.0})), (None, []))
        # 德康 2025：一年内到期的记在 ConvertibleNotesPayableCurrent，2028 年到期的记在 ConvertibleLongTermNotesPayable
        self.assertEqual(F.alt_debt(pick({"ConvertibleNotesPayableCurrent": 1205.3, "ConvertibleLongTermNotesPayable": 1240.1})),
                         (2445.4, ["ConvertibleNotesPayableCurrent", "ConvertibleLongTermNotesPayable"]))
        # 只有长期部分照样算
        self.assertEqual(F.alt_debt(pick({"ConvertibleDebtNoncurrent": 575.0})), (575.0, ["ConvertibleDebtNoncurrent"]))

    def test_page_never_shows_tag_names(self):
        for tag in set(C.STI_EXTRA) | {t for g in C.DEBT_SETS for t in g}:
            self.assertNotEqual(B.tag_zh(tag), "其他科目", tag)
        self.assertEqual(B.tag_zh("SomethingNew"), "其他科目")


class HalfYearWording(unittest.TestCase):
    def test_risk_reason_uses_half_years(self):
        today = dt.date(2026, 12, 15)
        rw = {"q": {"left": 30.0}, "4q": {"left": 40.0}}
        self.assertEqual(B.risk({}, rw, None, [], today)[1], "按近四季平均，从今天起 24 个月以上")
        self.assertEqual(B.risk({}, rw, None, [], today, half=True)[1], "按近两个半年平均，从今天起 24 个月以上")
        rw = {"q": {"self_funded": True}, "4q": {"self_funded": True}}
        self.assertEqual(B.risk({}, rw, None, [], today, half=True)[1], "近半年和近两个半年经营现金流都为正")


class DebtNow(unittest.TestCase):
    """资金卡的有息负债：取不到时，一年内有过债务的写“不知道”，不写 0。"""
    def row(self, end, total=None, alt=None, tags=()):
        return {"period_end": end, "total_debt": total, "debt_alt": alt, "debt_alt_tags": list(tags)}

    def test_unknown_when_debt_disappears(self):
        bal = [self.row("2025-12-31", total=1760.119), self.row("2026-03-31"), self.row("2026-06-30")]
        d, note = B.debt_now(bal)
        self.assertIsNone(d)
        self.assertIn("2025-12-31 有息负债 17.6 亿", note)

    def test_zero_when_never_had_debt(self):
        self.assertEqual(B.debt_now([self.row("2025-12-31"), self.row("2026-06-30")]), (0.0, None))
        # 一年多以前的债务不算
        self.assertEqual(B.debt_now([self.row("2024-12-31", total=50.0), self.row("2026-06-30")]), (0.0, None))

    def test_dashboard_debt_blank_is_unknown(self):
        # 看板报表（港股、A 股、外国发行人）：诺华半年报不单列有息负债，不能当成 0
        bal = [{"period_end": "2025-12-31", "total_debt": "28729"}, {"period_end": "2026-06-30", "total_debt": ""}]
        d, note = B.dash_debt(bal)
        self.assertIsNone(d)
        self.assertIn("2025-12-31 有息负债 287.3 亿", note)
        self.assertEqual(B.dash_debt([{"period_end": "2023-12-31", "total_debt": "50"}, {"period_end": "2026-06-30", "total_debt": ""}]), (0.0, None))
        self.assertEqual(B.dash_debt([{"period_end": "2026-06-30", "total_debt": "120"}]), (120.0, None))

    def test_alt_value_with_note(self):
        d, note = B.debt_now([self.row("2026-06-30", alt=98.273, tags=["SecuredDebtCurrent", "SecuredLongTermDebt"])])
        self.assertEqual(d, 98.273)
        self.assertTrue(note.startswith("债务取自"))
        self.assertEqual(B.debt_now([self.row("2026-06-30", total=0.0)]), (0.0, None))


class UnknownDebtMarket(unittest.TestCase):
    """债务不知道时：企业价值和企业价值 / 营收都不算，不报错。"""
    def test_ev_none(self):
        qf = [""] * 50
        qf[3], qf[30], qf[45] = "6.1", "20260903161000", "116.48"
        price = {"source": "腾讯行情", "symbol": "hk00853", "history": [["2026-09-03", 6.1]], "quote_fields": qf}
        m = {"currency": "HKD", "debt": None, "liquidity": 100.0, "revenue_4q": 50.0}
        mk = B.market(price, {}, m, {"market": "hk", "quote": "hk00853"})
        self.assertIn("mcap", mk)
        self.assertIsNone(mk.get("ev"))
        self.assertIsNone(mk.get("ev_to_rev"))
        m["debt"] = 0.0
        mk = B.market(price, {}, m, {"market": "hk", "quote": "hk00853"})
        self.assertIsNotNone(mk.get("ev"))
        self.assertIsNotNone(mk.get("ev_to_rev"))
