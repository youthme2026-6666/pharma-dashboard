"""时间线索：时间说法、动作、药名三样都要在原文里；过去时、套话、别的药不能混进来。不联网。"""
import datetime as dt
import unittest

from agent.timing import build as B, china, grammar as G

F = dt.date(2026, 11, 2)
AL = {"pov": ["povetacicept"], "suz": ["suzetrigine", "JOURNAVX"], "inax": ["inaxaplin"], "vx993": ["VX-993"]}


def st(text, filed=F, trials=("AMPLITUDE", "RAINIER"), al=None):
    return G.statements(text, filed, al or AL, trials)


class Windows(unittest.TestCase):
    def one(self, s, want, fye=12, filed=F):
        self.assertEqual([w[2] for w in G.windows(s, filed, fye)], want, s)

    def test_absolute(self):
        self.one("a PDUFA target action date of January 21, 2027", ["2027-01-21"])
        self.one("on 21 January 2027", ["2027-01-21"])
        self.one("the first quarter of 2027", ["2027-Q1"])
        self.one("1H27 and 2Q 2027", ["2027-H1", "2027-Q2"])
        self.one("mid-2027", ["mid-2027"])
        self.one("in the first or second quarter of 2027", ["2027-01-01~2027-06-30"])
        self.one("mid-January 2027", ["2027-01-11~2027-01-20"])
        self.one("January 12-15, 2027", ["2027-01-12~2027-01-15"])
        self.one("late 2026 or early 2027", ["2026-10-01~2027-03-31"])

    def test_relative_to_filing_date(self):
        self.one("the first quarter of next year", ["2027-Q1"])
        self.one("by the end of the year", ["2026-11-02~2026-12-31"])
        self.one("in the coming weeks", ["2026-11-02~2026-12-28"])

    def test_fiscal_year(self):
        self.one("the first half of fiscal 2027", ["2026-10-01~2027-03-31"], fye=9)      # 财年 9 月结束，按结束那年叫
        self.one("FY2026 Q4", ["2027-01-01~2027-03-31"], fye=-3)
        self.one("FY2026", ["2026-04-01~2027-03-31"], fye=-3)                            # 日本公司按开始那年叫

    def test_every_window_can_be_read_by_catalyst(self):
        import importlib.util
        import os
        p = os.path.join(china.ROOT, "catalyst", "cat.py")
        spec = importlib.util.spec_from_file_location("cat_for_timing", p)
        cat = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cat)
        for s in ("2027-01-21", "2027-Q1", "2027-H1", "mid-2027", "2027-03", "2027", "2027-01-11~2027-01-20"):
            a, b = G.bounds(s)
            self.assertEqual(cat.parse_win(s)[:2], (a, b), s)


class Statements(unittest.TestCase):
    def test_pdufa_after_extension_uses_drug_from_previous_sentence(self):
        r = st("The BLA for povetacicept in IgAN is under review.\nFollowing an extension, the new PDUFA date is February 28, 2027.")
        self.assertEqual([(x["drug"], x["kind"], x["win"], x["reg"], x["hard"]) for x in r], [("pov", "decision", "2027-02-28", "us", True)])

    def test_two_actions_two_dates_in_one_sentence(self):
        r = st("Vertex remains on track to complete enrollment in both Phase 3 studies of suzetrigine by the end of 2026 and to share results in mid-2027.")
        self.assertEqual({(x["kind"], x["win"]) for x in r}, {("enroll", "2026-11-02~2026-12-31"), ("readout", "mid-2027")})

    def test_heading_gives_the_drug_and_trial_is_kept(self):
        r = st("Inaxaplin (APOL1-Mediated Kidney Disease)\nThe company expects to share interim analysis results from the AMPLITUDE study in early 2027.")
        self.assertEqual([(x["drug"], x["kind"], x["trial"], x["carry"]) for x in r], [("inax", "readout", "AMPLITUDE", 1)])

    def test_past_and_boilerplate_are_ignored(self):
        for s in ("In October 2026, the company reported results from the Phase 3 study of suzetrigine.",
                  "The patent covering suzetrigine will expire in 2035.",
                  "Forward-looking statements include the timing of data for suzetrigine expected in 2027 and could differ materially.",
                  "We expect to repay the credit facility in 2027 and suzetrigine results of operations."):
            self.assertEqual([x for x in st(s) if x["kind"] != "outcome"], [], s)

    def test_window_already_over_is_dropped(self):
        self.assertEqual(st("Topline data for suzetrigine are expected in the first half of 2026."), [])

    def test_nearest_drug_wins(self):
        r = st("Following approval of JOURNAVX, Vertex expects to report topline data for VX-993 in mid-2027.")
        self.assertEqual([(x["drug"], x["win"]) for x in r], [("vx993", "mid-2027")])

    def test_unregistered_drug_does_not_take_the_previous_drugs_place(self):
        # 上一句讲的是 povetacicept，这一句点名了一个没登记的代号 → 不能安到 povetacicept 头上
        self.assertEqual(st("povetacicept is advancing.\nWe expect to present initial data for IM-1021 in 2027."), [])
        # 写死了目标日的留下来给人看
        r = st("povetacicept is advancing.\nThe FDA assigned a PDUFA target action date of January 4, 2027 for IBTROZI®.")
        self.assertEqual([(x["drug"], x["name"], x["win"]) for x in r], [("?", "IBTROZI", "2027-01-04")])
        # 对照药、括号里的别名不算
        r = st("Topline data for povetacicept versus OTEZLA® are expected in the first quarter of 2027.")
        self.assertEqual([(x["drug"], x["win"]) for x in r], [("pov", "2027-Q1")])

    def test_no_longer_expected_is_not_guidance(self):
        self.assertEqual(st("We no longer expect to present results for suzetrigine in 2027."), [])

    def test_hard_date_must_look_like_a_goal_date(self):
        r = st("Cash will last into late 2028, well past the PDUFA date for povetacicept.")
        self.assertFalse(any(x["hard"] for x in r))

    def test_approved_ahead_of_the_goal_date_is_not_pending(self):
        r = st("In October 2026, the FDA approved a supplemental application for suzetrigine, four months ahead of the January 4, 2027, target action date.")
        self.assertEqual([(x["kind"], x.get("what")) for x in r], [("outcome", "approved")])

    def test_no_advisory_committee_planned(self):
        r = st("Suzetrigine was accepted with Priority Review (PDUFA May 8, 2027), with no advisory committee planned.")
        self.assertEqual([(x["kind"], x["win"]) for x in r], [("decision", "2027-05-08")])

    def test_two_results_in_one_sentence(self):
        r = st("We plan to share additional data for suzetrigine from the Phase 1 trial in the fourth quarter of 2026 and initial results from the Phase 2 trial in the first quarter of 2027.")
        self.assertEqual({x["win"] for x in r if x["kind"] == "readout"}, {"2026-Q4", "2027-Q1"})

    def test_readout_result_is_flagged_with_its_trial(self):
        r = st("In October 2026, Vertex announced positive topline results from the Phase 3 RAINIER study of povetacicept, which met its primary endpoint.")
        self.assertEqual([(x["what"], x["trial"]) for x in r if x["kind"] == "outcome"], [("readout", "RAINIER")])
        self.assertEqual([x for x in st("Povetacicept met the primary endpoint of a Phase 2 study in 2023.") if x["kind"] == "outcome"], [])

    def test_unknown_trial_name_is_kept(self):
        r = st("Povetacicept is being evaluated in the Phase III BEYOND study in adults with IgAN, with readout anticipated in the first half of 2027.")
        self.assertEqual([(x["trial"], x["win"], x["prose"]) for x in r], [("BEYOND", "2027-H1", True)])

    def test_slide_text_is_marked(self):
        r = st("Povetacicept PDUFA February 28, 2027 • VX-993 topline mid-2027 • Suzetrigine DPN data 2H 2027 • enrollment ends 1Q 2027")
        self.assertTrue(r and not any(x["prose"] for x in r))

    def test_outcome_is_flagged_but_not_hypothetical(self):
        r = st("In October 2026, Vertex received a Complete Response Letter from the FDA for povetacicept.")
        self.assertEqual([(x["kind"], x["what"]) for x in r], [("outcome", "crl")])
        self.assertEqual(st("In January 2025, the FDA approved JOURNAVX."), [])          # 老批准，不是新结果
        self.assertEqual(st("JOURNAVX is the first FDA-approved oral NaV1.8 inhibitor."), [])
        self.assertEqual(st("If the FDA issues a complete response letter for povetacicept, our business may suffer."), [])


class Groups(unittest.TestCase):
    def row(self, win, filed, **k):
        r = {"drug": "pov", "kind": "decision", "reg": "us", "trial": None, "win": win, "said": win, "filed": filed, "form": "8-K", "u": "https://x/" + filed + win, "carry": 0, "hard": False, "hedge": False}
        r.update(k)
        return r

    def test_newest_batch_most_specific_and_history(self):
        rows = [self.row("2026-11-30", "2026-08-03", hard=True), self.row("2027-02-28", "2026-11-02", hard=True), self.row("2027-Q1", "2026-11-02")]
        (k, best, hist, n), = B.groups(rows, dt.date(2026, 12, 23))
        self.assertEqual(best["win"], "2027-02-28")
        self.assertEqual([h["win"] for h in hist], ["2027-Q1", "2026-11-30"])


    def test_different_indications_are_different_groups(self):
        rows = [self.row("2027-Q1", "2026-11-02", kind="readout", reg=None, quote="data in IgAN are expected"), self.row("2027-H2", "2026-11-02", kind="readout", reg=None, quote="data in gMG are expected")]
        self.assertEqual(sorted(b["win"] for _, b, _, _ in B.groups(rows, dt.date(2026, 12, 23))), ["2027-H2", "2027-Q1"])

    def test_old_promise_about_to_run_out_is_dropped(self):
        rows = [self.row("2026", "2026-03-01", kind="readout", reg=None)]
        self.assertEqual(B.groups(rows, dt.date(2026, 12, 23)), [])

    def test_component_of_a_combo_is_not_an_alias_of_the_combo(self):
        from agent.timing import names as N
        d = N.drug_names()
        self.assertNotIn("lenacapavir", [n.lower() for n in d["a_gilead_bictegravir_lenacapavir"]["names"]])


class China(unittest.TestCase):
    def test_pairs_and_window(self):
        def r(d, k, **x):
            return dict({"co": "c", "n": "某单抗", "d": d, "k": k, "pri": False, "ind": False, "t": "", "u": "u"}, **x)
        rs = [r("2025-01-01", "acc"), r("2026-01-01", "apr"), r("2026-02-01", "acc", ind=True)]
        ps, used = china.pairs(rs)
        self.assertEqual([(p["days"], p["kind"]) for p in ps], [(365, "new")])
        m = {"new": None, "pri": None, "ext": {"n": 5, "p20": 200, "p50": 280, "p80": 400}}
        out = china.pending(rs, used, m, dt.date(2026, 12, 23))
        self.assertEqual([(x["acc"], x["kind"], x["s"], x["e"], x["late"]) for x in out], [("2026-02-01", "ext", "2026-12-23", "2027-03-08", False)])

    def test_real_announcements_give_a_usable_model(self):
        rs = china.rows()
        ps, _ = china.pairs(rs)
        m = china.model(ps)
        self.assertGreaterEqual(m["new"]["n"], 20)
        self.assertLess(m["ext"]["p50"], m["new"]["p50"])


if __name__ == "__main__":
    unittest.main()
