"""时间线索用到事件上：只有更准、更新、对得准的说法才能改时间，其余进待核。不联网。"""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cat  # noqa: E402

T = dt.date(2026, 12, 23)
DRUG = "ivonescimab"


def ev(i="e1", win="2027-Q1", **k):
    a, b, p = cat.parse_win(win) if win else (None, None, "O")
    e = {"id": i, "kind": "decision", "region": "us", "drug": DRUG, "title": "依沃西 FDA 决定", "s": a, "e": b, "p": p, "basis": "third", "grade": "C", "from": "curated", "past": False, "w": 2, "src": [], "hist": []}
    e.update(k)
    return e


def st(win, filed="2026-11-04", **k):
    a, b, _ = cat.parse_win(win)
    g = {"drug": DRUG, "kind": "decision", "reg": "us", "win": win, "said": win, "filed": filed, "form": "10-Q", "u": "https://www.sec.gov/x", "quote": "PDUFA " + win, "s": a.isoformat(), "e": b.isoformat(),
         "hard": True, "prose": True, "alts": []}
    g.update(k)
    return g


def run(events, **tm):
    cx = cat.Ctx()
    cx.today = T
    d = {e["id"]: e for e in events}
    cat.apply_timing(cx, d, dict({"st": [], "cn_model": {}}, **tm))
    return d, cx.tm


class Apply(unittest.TestCase):
    def test_goal_date_narrows_the_window_and_keeps_history(self):
        d, _ = run([ev()], st=[st("2027-03-05")])
        e = d["e1"]
        self.assertEqual((cat.iso(e["s"]), cat.iso(e["e"]), e["basis"], e["grade"]), ("2027-03-05", "2027-03-05", "official", "A"))
        self.assertEqual(len(e["hist"]), 2)
        self.assertEqual(e["src"][0]["u"], "https://www.sec.gov/x")

    def test_older_filing_cannot_undo_a_later_extension(self):
        d, _ = run([ev(win="2027-05-12", basis="company", grade="B", asof="2026-12-22")], st=[st("2027-02-12", filed="2026-11-12")])
        self.assertEqual(cat.iso(d["e1"]["s"]), "2027-05-12")
        self.assertEqual(d["e1"]["hist"][0]["s"], "2027-02-12")           # 但看得出推迟过

    def test_vague_or_slide_text_never_moves_a_window(self):
        for k in ({"vague": True}, {"prose": False}, {"hedge": True}):
            d, tm = run([ev(win="2027-H2")], st=[st("2027-Q1", hard=False, **k)])
            self.assertEqual(cat.iso(d["e1"]["s"]), "2027-07-01", k)
            self.assertTrue(tm["todo"], k)

    def test_already_approved_is_not_listed_as_upcoming(self):
        d, tm = run([], st=[st("2027-01-04", filed="2026-08-06")], outcome=[{"drug": DRUG, "what": "approved", "filed": "2026-11-04", "u": "https://x", "quote": "approved in September", "reg": "us"}])
        self.assertEqual(d, {})
        self.assertEqual([x["t"] for x in tm["todo"]], ["可能已有结果"])

    def test_two_indications_with_two_goal_dates(self):
        d, _ = run([ev("a", "2027-02-18"), ev("b", "2027-06-29")], st=[st("2027-06-29")])
        self.assertEqual((d["a"]["basis"], d["b"]["basis"]), ("third", "official"))

    def test_company_year_does_not_upgrade_a_registry_estimate(self):
        d, _ = run([ev(win="2027-08~2027-11", basis="registry", kind="readout", region=None, tn="ABC-1")], st=[st("2027", kind="readout", reg=None, trial="ABC-1", hard=False)])
        self.assertEqual(d["e1"]["basis"], "registry")

    def test_result_in_a_filing_flags_the_pending_readout(self):
        e = dict(kind="readout", region=None, tn="ABC-1", basis="registry")
        o = [{"drug": DRUG, "what": "readout", "trial": "ABC-1", "filed": "2026-11-04", "u": "https://x", "quote": "ABC-1 met its primary endpoint"}]
        _, tm = run([ev(**e)], outcome=o)
        self.assertEqual([(x["t"], x["kind"]) for x in tm["todo"]], [("可能已有结果", "readout")])
        _, tm = run([ev(**e)], outcome=[dict(o[0], trial="XYZ-9")])               # 别的试验的结果，不提醒
        self.assertEqual(tm["todo"], [])

    def test_china_window_from_acceptance_date(self):
        m = {"new": {"n": 29, "p20": 268, "p50": 486, "p80": 578}}
        d, _ = run([ev(win=None, region="cn", acc="2025-09-02", cnk="new")], cn_model=m)
        self.assertEqual((cat.iso(d["e1"]["s"]), cat.iso(d["e1"]["e"]), d["e1"]["basis"]), ("2026-12-23", "2027-04-03", "rule"))

    def test_eu_opinion_gives_67_days_and_overdue_goes_to_todo(self):
        d, _ = run([ev(region="eu", win=None)], ema=[{"drug": DRUG, "n": "X", "op": "2026-12-10", "due": "2027-02-15"}])
        self.assertEqual(cat.iso(d["e1"]["e"]), "2027-02-15")
        d, tm = run([], ema=[{"drug": DRUG, "n": "X", "op": "2026-09-17", "due": "2026-11-23"}])
        self.assertEqual((d, tm["todo"][0]["t"]), ({}, "可能已有结果"))


if __name__ == "__main__":
    unittest.main()
