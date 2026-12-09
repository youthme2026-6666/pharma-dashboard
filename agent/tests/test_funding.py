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


if __name__ == "__main__":
    unittest.main()
