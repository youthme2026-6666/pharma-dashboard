"""港股（hkex）、A 股（cninfo）适配器与共用的 cn_pdf：用冻结的报表页文字检验拆行、对照、核对、期间推算。不访问网络、不需要 pypdf。

固定样本（agent/tests/fixtures/cn/，只存报表所在几页的文字，不存整份 PDF）：
- 恒瑞医药 2026 年半年度报告、2026 年第三季度报告（巨潮，A 股统一格式）
- 信达生物 2025 年度业绩公告、2026 年中期业绩公告（披露易，港股格式）
- 迈瑞医疗 2026 年第三季度报告（深市格式：空格子不写“—”，靠 layout 文字定列）
恒瑞、信达四份报告的关键数字（下面的 HENGRUI_*、INNOVENT_*）是 2026-11-22 对照报表原文逐项人工核对过的；GPT 的回答用假的。
"""
import copy
import datetime as dt
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from agent.adapters import cn_pdf as P  # noqa: E402
from agent.adapters import cninfo, hkex  # noqa: E402
from agent.adapters.base import Context  # noqa: E402
from agent.core import registry as RG  # noqa: E402
from agent.core.store import UnifiedStore  # noqa: E402

FIX = os.path.join(ROOT, "agent", "tests", "fixtures", "cn")
CFG = json.load(open(os.path.join(ROOT, "agent", "config.json"), encoding="utf-8"))

# ---------------- 人工核对过的数（百万元；费用记正数）
HENGRUI_H1 = {  # 恒瑞医药 2026 年半年度报告：合并利润表 2026/2025 年半年度、合并资产负债表 2026-06-30/2025-12-31、合并现金流量表
    "income": {"cur": {"revenue": 15455.58372811, "cost_of_sales": 2113.34302935, "rnd": 3492.91160738, "sga": 5598.40412312,
                       "operating_income": 5087.74248921, "pretax_income": 4952.41746784, "income_tax": 487.13504796,
                       "net_income": 4465.28241988, "net_income_parent": 4465.4394281, "eps_diluted": 0.68},
               "prior": {"revenue": 15761.1936289, "cost_of_sales": 2114.96216918, "rnd": 3227.9334821, "sga": 5674.40778783,
                         "operating_income": 5158.89266521, "pretax_income": 5050.93420895, "income_tax": 596.26355174,
                         "net_income": 4454.67065721, "net_income_parent": 4450.10638446, "eps_diluted": 0.70}},
    "balance": {"cur": {"cash": 38734.32427837, "short_term_investments": 107.45916228, "receivables": 4920.29920976,
                        "inventories": 2993.97104937, "total_current_assets": 49607.55738005, "total_assets": 70773.12199889,
                        "total_current_liabilities": 4247.21556144, "total_liabilities": 5783.38158183, "total_equity": 64989.74041706,
                        "equity_parent": 64466.43020571, "total_debt": 0.0},
                "prior": {"cash": 40955.48246779, "total_current_assets": 51490.37245704, "total_assets": 69867.31577374,
                          "total_current_liabilities": 6369.237286, "total_liabilities": 8070.49235949, "total_equity": 61796.82341425,
                          "equity_parent": 61272.06864141}},
    "cashflow": {"cur": {"cfo": 1987.00387234, "capex": 1577.50532286}, "prior": {"cfo": 4300.4532514, "capex": 1267.56494742}},
}
HENGRUI_Q3 = {  # 恒瑞医药 2026 年第三季度报告：前三季度（1-9 月）与 2026-09-30
    "income": {"cur": {"revenue": 24408.76272419, "cost_of_sales": 3225.79322564, "rnd": 5422.96935997, "sga": 8525.69248084,
                       "operating_income": 7993.8937494, "pretax_income": 7728.62994488, "income_tax": 805.47588682,
                       "net_income": 6923.15405806, "net_income_parent": 6923.40421625, "eps_diluted": 1.05},
               "prior": {"revenue": 23188.08192877, "cost_of_sales": 3195.44118334, "net_income": 5760.23515202,
                         "net_income_parent": 5751.16953765, "eps_diluted": 0.89}},
    "balance": {"cur": {"total_assets": 76719.52431357, "total_liabilities": 9382.21625499, "total_equity": 67337.30805858,
                        "equity_parent": 66814.4105424, "cash": 43446.7695428, "total_debt": 354.10691072},
                "prior": {"total_assets": 69867.31577374, "total_equity": 61796.82341425}},
    "cashflow": {"cur": {"cfo": 7843.65012941, "capex": 2670.61643006}, "prior": {"cfo": 9110.43029027}},
}
INNOVENT_FY25 = {  # 信达生物 2025 年度业绩公告（RMB'000）
    "income": {"cur": {"revenue": 13041.523, "cost_of_sales": 1756.019, "gross_profit": 11285.504, "rnd": 2624.214, "sga": 6639.891,
                       "pretax_income": 838.924, "income_tax": 25.359, "net_income": 813.565, "eps_diluted": 0.47},
               "prior": {"revenue": 9421.888, "cost_of_sales": 1510.21, "gross_profit": 7911.678, "rnd": 2681.074, "sga": 5084.938,
                         "pretax_income": -78.621, "income_tax": 16.01, "net_income": -94.631, "eps_diluted": -0.06}},
    "balance": {"cur": {"total_assets": 37347.839, "total_liabilities": 17991.596, "total_equity": 19356.243,
                        "total_current_assets": 22013.335, "total_current_liabilities": 8386.565, "cash": 17344.705,
                        "receivables": 1713.832, "inventories": 1301.745, "total_debt": 2778.771, "short_term_investments": 886.741},
                "prior": {"total_assets": 21602.602, "total_liabilities": 8484.873, "total_equity": 13117.729, "total_debt": 2817.454}},
}
INNOVENT_H1_26 = {  # 信达生物 2026 年中期业绩公告
    "income": {"cur": {"revenue": 8617.801, "cost_of_sales": 1296.044, "rnd": 1683.708, "sga": 3729.869, "pretax_income": 1611.663,
                       "income_tax": 358.521, "net_income": 1253.142, "eps_diluted": 0.70},
               "prior": {"revenue": 5953.094, "net_income": 834.321, "income_tax": 62.796, "eps_diluted": 0.49}},
    "balance": {"cur": {"total_assets": 41616.652, "total_liabilities": 20870.812, "total_equity": 20745.84, "cash": 17380.396},
                "prior": {"total_assets": 37347.839, "total_liabilities": 17991.596, "total_equity": 19356.243}},
}

# 信达报表行 → 统一科目：一个认真的人（或 GPT）会怎么对。同一科目列几种写法（两份公告的行名略有不同），取存在的那几行
INNOVENT_MAP = {
    "income": {"revenue": [("Revenue from contracts with customers", None)], "cost_of_sales": [("Cost of sales", None)],
               "gross_profit": [("Gross profit", None)], "rnd": [("R&D expenses", None), ("Research and development expenses", None)],
               "sga": [("Administrative and other expenses", None), ("Selling and marketing expenses", None)],
               "pretax_income": [("Profit before tax", None), ("Profit (loss) before tax", None)],
               "income_tax": [("Income tax expense", None), ("Income tax (expense) credit", None)],
               "net_income": [("Profit for the period", None), ("Profit (loss) for the year", None)],
               "eps_diluted": [("– Diluted (RMB Yuan)", None)]},
    "balance": {"cash": [("Bank balances and cash", None)], "short_term_investments": [("Other financial assets", "^Current assets")],
                "receivables": [("Trade receivables", None)], "inventories": [("Inventories", None)],
                "total_current_assets": [("[小计] Current assets", None)],
                "total_assets": [("[小计] Non-current assets", None), ("[小计] Current assets", None)],
                "total_current_liabilities": [("[小计] Current liabilities", None)],
                "total_debt": [("Borrowings", None)],
                "total_liabilities": [("[小计] Current liabilities", None), ("[小计] Non-current liabilities", None)],
                "total_equity": [("Total equity", None)]},
}


def load_fixture(name):
    with open(os.path.join(FIX, name + ".json"), encoding="utf-8") as f:
        d = json.load(f)
    pages = [""] * d["total_pages"]
    for n, t in d["pages"].items():
        pages[int(n) - 1] = t
    layout = {int(n): t for n, t in d.get("layout", {}).items()}
    return d, pages, layout


def parse(name):
    d, pages, layout = load_fixture(name)
    return d, P.parse_document(pages, layout=lambda nums: {n: layout[n] for n in nums if n in layout})


def ids_for(lines, spec):
    """按行名（和小节）找行号；spec：[(行名, 小节正则或 None)]。同名的行都算。"""
    out = []
    for label, sect in spec:
        for i, l in enumerate(lines):
            if l["label"] == label and (sect is None or re.search(sect, l["section"])) and i not in out:
                out.append(i)
    return out


def answer_from(statements, spec, unit="RMB'000", eps_unit="yuan", tweak=None):
    """按 spec 生成一份 GPT 回答（只有行号），tweak 可以改坏它。"""
    ans = {"unit": unit, "currency": "CNY", "eps_unit": eps_unit}
    for kind in P.KINDS:
        lines = statements[kind]["lines"] if kind in statements else []
        ans[kind] = {f: ["%s%d" % (P.PREFIX[kind], i) for i in (ids_for(lines, spec.get(kind, {}).get(f, [])) if lines else [])]
                     for f in P.FIELDS[kind]}
    if tweak:
        tweak(ans, statements)
    return ans


class FakeGPT:
    """假的 GPT：按 INNOVENT_MAP 的行名给出行号；answers 里放 tweak 函数时，第 n 次回答按第 n 个改坏。"""
    available = True

    def __init__(self, spec=None, tweaks=()):
        self.spec, self.tweaks = spec or INNOVENT_MAP, list(tweaks)
        self.calls = []
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "web_searches": 0}

    def respond(self, instructions, user_input, **kw):
        payload = json.loads(user_input)
        self.calls.append(payload)
        self.usage["calls"] += 1
        sts = {}
        for k, v in payload["statements"].items():
            lines, sec = [], ""
            for _, a, b, c, d in v["lines"]:
                sec = b or sec                                  # 小节只在变化时给出
                lines.append({"label": a, "section": sec, "cur": c, "prior": d})
            sts[k] = {"lines": lines}
        tweak = self.tweaks.pop(0) if self.tweaks else None
        ans = answer_from(sts, self.spec, tweak=tweak)
        return {"text": json.dumps(ans), "data": ans, "citations": [], "sources": [], "model": "fake", "status": "completed"}


def near(test, got, want, where):
    for kind, cols in want.items():
        for col, fields in cols.items():
            for f, v in fields.items():
                g = got[kind][col].get(f)
                test.assertIsNotNone(g, "%s %s %s %s 没有值" % (where, kind, col, f))
                test.assertAlmostEqual(g, v, places=5, msg="%s %s %s %s" % (where, kind, col, f))


# ---------------------------------------------------------------- 小工具
class TestPreferReports(unittest.TestCase):
    def test_announcement_yields_to_report(self):
        """同期有通过核对的报告：公告里报告也有的表不用；报告没有的表仍用公告的。每日更新和回测用同一套（回测以前没用，误报 6 家港股）。"""
        rep = {"doc": "2025-FY-rep", "kind": "report", "status": "ok", "fiscal_year": 2025, "months": 12,
               "values": {"income": {"cur": {"revenue": 1.0}}, "cashflow": {"cur": {"capex": 2.0}}}}
        ann = {"doc": "2025-FY-ann", "kind": "announcement", "status": "ok", "fiscal_year": 2025, "months": 12,
               "values": {"income": {"cur": {"revenue": 1.1}}, "balance": {"cur": {"cash": 3.0}}}}
        h1 = {"doc": "2025-H1-ann", "kind": "announcement", "status": "ok", "fiscal_year": 2025, "months": 6,
              "values": {"income": {"cur": {"revenue": 0.5}}}}
        got = P.prefer_reports({r["doc"]: r for r in (rep, ann, h1)})
        self.assertEqual(set(got["2025-FY-ann"]["values"]), {"balance"})
        self.assertEqual(got["2025-H1-ann"], h1)                   # 没有同期报告：原样
        self.assertEqual(set(ann["values"]), {"income", "balance"})  # 不改原记录
        rep["values"]["balance"] = {"cur": {"cash": 3.0}}
        self.assertNotIn("2025-FY-ann", P.prefer_reports({r["doc"]: r for r in (rep, ann)}))


class TestParsing(unittest.TestCase):
    def test_values(self):
        cases = {"(1,296,044)": -1296044, "-116,288,242.80": -116288242.8, "—": 0, "–": 0, "RMB(0.46)": -0.46, "8,617,801": 8617801,
                 "0.73": 0.73, "(6)": -6, "−250,158.19": -250158.19}
        for tok, v in cases.items():
            self.assertAlmostEqual(P.parse_value(tok), v, places=6, msg=tok)
        for tok in ("七、61", "RMB'000", "(1,234", "abc", ""):
            self.assertIsNone(P.parse_value(tok), tok)

    def test_split_and_labels(self):
        self.assertEqual(P.split_line("Revenue from contracts with customers 4 8,617,801 5,953,094")[1][-2:],
                         [(8617801.0, "8,617,801"), (5953094.0, "5,953,094")])
        label, vals = P.split_line("Basic RMB(0.46) yuan RMB(0.64) yuan")
        self.assertEqual((label, [v for v, _ in vals]), ("Basic", [-0.46, -0.64]))
        self.assertEqual(P._clean_label("货币资金 七、1"), "货币资金")
        self.assertEqual(P._clean_label("经营活动产生的现金流量净额 79(1)"), "经营活动产生的现金流量净额")
        self.assertEqual(P._clean_label("七、70"), "")
        self.assertEqual(P._clean_label("Impairment losses on financial assets 3.1(b)"), "Impairment losses on financial assets")
        self.assertEqual(P.cas_core('1.归属于母公司股东的净利润（净亏损以“-”号填 列）'), "归属于母公司股东的净利润")
        self.assertEqual(P.cas_core('资产处置收益（损失以“－”'), "资产处置收益")
        self.assertTrue(P._joinable("购建固定资产、无形资产和其他长期资", "产支付的现金"))
        self.assertFalse(P._joinable("客户存款和同业存放款项净增加额", "收到的税费返还"))   # 上一行是完整科目（深市空行）
        self.assertTrue(P._joinable("Exchange differences arising on translation", "of foreign operations"))
        self.assertFalse(P._joinable("Current assets", "Inventories"))
        # 晶泰的中英对照年报：英文一行、中文一行、剩下的中文和数字一行
        self.assertTrue(P._joinable("Financial assets at fair value through profit or loss", "按公允價值計入損益的"))
        self.assertTrue(P._joinable("Financial assets at fair value through profit or loss 按公允價值計入損益的", "金融資產"))
        self.assertIsNone(P.guard_problem("short_term_investments", {"label": "Financial assets at fair value through profit or loss 按公允價值計入損益的 金融資產",
                                                                      "section": "Current assets 流動資產"}))
        self.assertIsNone(P.guard_problem("inventories", {"label": "存貨", "section": ""}))

    def test_titles(self):
        T = P.title_kind
        self.assertEqual(T("合并资产负债表")[0], "balance")
        self.assertEqual(T("2、合并年初到报告期末利润表")[0], "income")
        self.assertEqual(T("合并本报告期利润表")[0], "other")
        self.assertEqual(T("母公司现金流量表")[0], "other")
        self.assertEqual(T("公司资产负债表")[0], "other")
        self.assertEqual(T("合并资产负债表（续）")[0], "balance")
        self.assertEqual(T("CONDENSED CONSOLIDATED STATEMENT OF PROFIT OR LOSS AND OTHER", "COMPREHENSIVE INCOME"), ("income", 2))
        self.assertEqual(T("INTERIM CONDENSED CONSOLIDATED STATEMENT OF FINANCIAL", "POSITION")[0], "balance")
        self.assertEqual(T("CONDENSED CONSOLIDATED BALANCE SHEET")[0], "balance")
        self.assertEqual(T("CONSOLIDATED STATEMENT OF COMPREHENSIVE INCOME")[0], "oci")
        self.assertIsNone(T("consolidated statement of profit or loss and other comprehensive income for the year ended")[0])  # 正文折行
        self.assertIsNone(T("Consolidated Statement of Financial Position 120")[0])                                         # 目录
        self.assertIsNone(T("合并资产负债表中归属于母公司股东的其他综合收益累积余额：")[0])

    def test_units(self):
        self.assertEqual(P.unit_of("单位：元 币种：人民币"), (1e-6, "CNY"))
        self.assertEqual(P.unit_of("2026年6月30日 人民币元"), (1e-6, "CNY"))
        self.assertEqual(P.unit_of("单位：千元"), (1e-3, None))
        self.assertEqual(P.unit_of("NOTES RMB’000 RMB’000"), (1e-3, "CNY"))
        self.assertEqual(P.unit_of("US$'000"), (1e-3, "USD"))
        self.assertEqual(P.unit_of("RMB million"), (1.0, "CNY"))
        self.assertEqual(P.unit_of("For the six months ended 30 June"), (None, None))

    def test_source_titles(self):
        self.assertEqual(cninfo.parse_title("恒瑞医药2026年第三季度报告"), (2026, 9))
        self.assertEqual(cninfo.parse_title("2023年一季度报告"), (2023, 3))
        self.assertEqual(cninfo.parse_title("2026年半年度报告"), (2026, 6))
        self.assertEqual(cninfo.parse_title("<em>2024</em>年年度报告（更新后）"), (2024, 12))
        for t in ("恒瑞医药2025年年度报告摘要", "2025年半年度报告（英文版）", "2024年年度报告（更正前）", "关于2024年年度报告的更正公告"):
            self.assertIsNone(cninfo.parse_title(t), t)
        C = hkex.classify
        self.assertEqual(C({"LONG_TEXT": "Announcements and Notices - [Interim Results]",
                            "TITLE": "INTERIM RESULTS ANNOUNCEMENT\nFOR THE SIX MONTHS ENDED 30 JUNE 2026"}), (2026, 6, "ann"))
        self.assertEqual(C({"LONG_TEXT": "Announcements and Notices - [Final Results &#x2f; Closure of Books]",
                            "TITLE": "ANNUAL RESULTS ANNOUNCEMENT FOR THE YEAR ENDED DECEMBER 31, 2025"}), (2025, 12, "ann"))
        self.assertEqual(C({"LONG_TEXT": "Financial Statements&#x2f;ESG Information - [Annual Report &#x2f; Environmental, Social and Governance Information]",
                            "TITLE": "Annual Report 2025"}), (2025, 12, "rep"))
        self.assertEqual(C({"LONG_TEXT": "Financial Statements&#x2f;ESG Information - [Interim&#x2f;Half-Year Report]", "TITLE": "2026 INTERIM REPORT"}),
                         (2026, 6, "rep"))
        self.assertEqual(C({"LONG_TEXT": "Announcements and Notices - [Quarterly Results]",
                            "TITLE": "UNAUDITED RESULTS FOR THE NINE MONTHS ENDED 30 SEPTEMBER 2026"}), (2026, 9, "ann"))
        for item in ({"LONG_TEXT": "Announcements and Notices - [Interim Results]",
                      "TITLE": "CLARIFICATION ANNOUNCEMENT IN RELATION TO THE INTERIM RESULTS ANNOUNCEMENT FOR THE SIX MONTHS ENDED 30 JUNE 2025"},
                     {"LONG_TEXT": "(Cancelled since Headlines Superseded and Replaced) Announcements and Notices - [Final Results]",
                      "TITLE": "ANNUAL RESULTS ANNOUNCEMENT FOR THE YEAR ENDED 31 DECEMBER 2022"},
                     {"LONG_TEXT": "Announcements and Notices - [Results of AGM]", "TITLE": "POLL RESULTS OF THE ANNUAL GENERAL MEETING"},
                     {"LONG_TEXT": "Financial Statements&#x2f;ESG Information - [Environmental, Social and Governance Information]",
                      "TITLE": "2025 ENVIRONMENTAL, SOCIAL AND GOVERNANCE REPORT"}):
            self.assertIsNone(C(item), item["TITLE"])


# ---------------------------------------------------------------- 固定样本：A 股
class TestHengrui(unittest.TestCase):
    def check(self, name, want, months):
        d, stmts = parse(name)
        self.assertEqual(set(stmts), {"income", "balance", "cashflow"})
        m = P.cas_mapping(stmts)
        scale, cur = P.detect_unit(stmts["balance"])
        self.assertEqual((scale, cur), (1e-6, "CNY"))
        vals, probs, warns = P.evaluate({"period_end_year": d["fiscal_year"]}, stmts, m, {"scale": scale, "currency": cur}, "cas")
        self.assertEqual(probs, [])
        near(self, vals, want, name)
        return stmts, vals

    def test_h1(self):
        stmts, vals = self.check("hengrui_2026h1", HENGRUI_H1, 6)
        self.assertEqual(stmts["balance"]["pages"], [75, 76])        # 母公司报表不算
        self.assertAlmostEqual(vals["income"]["cur"]["gross_profit"], 15455.58372811 - 2113.34302935, places=6)

    def test_q3(self):
        self.check("hengrui_2026q3", HENGRUI_Q3, 9)

    def test_structure_check_catches_bad_line(self):
        d, stmts = parse("hengrui_2026q3")
        inc = stmts["income"]
        i = next(i for i, l in enumerate(inc["lines"]) if P.cas_core(l["label"]) == "研发费用")
        inc["lines"][i]["cur"] = "5,422,969,350.97"          # 读错一位：营业总成本对不上
        vals, probs, _ = P.evaluate({"period_end_year": 2026}, stmts, P.cas_mapping(stmts), {"scale": 1e-6}, "cas")
        self.assertTrue(any("营业总成本" in p for p in probs), probs)

    def test_szse_single_values(self):
        """深市报表空格子不写“—”：只有一个数的行按 layout 文字里的横向位置定列；整张表的结构核对要能通过。"""
        d, stmts = parse("mindray_2026q3")
        self.assertEqual(sum(len(st["bad"]) for st in stmts.values()), 0)
        vals, probs, _ = P.evaluate({"period_end_year": 2026}, stmts, P.cas_mapping(stmts), {"scale": 1e-6}, "cas")
        self.assertEqual(probs, [])
        self.assertAlmostEqual(vals["balance"]["cur"]["cash"], 19359.51017, places=5)
        self.assertAlmostEqual(vals["balance"]["prior"]["cash"], 17690.372308, places=5)


# ---------------------------------------------------------------- 固定样本：港股 + 假的 GPT
class TestInnovent(unittest.TestCase):
    def run_gpt(self, name, gpt):
        d, stmts = parse(name)
        header = "\n".join(st["unit_text"] for st in stmts.values())
        ans = gpt.respond("", json.dumps({"statements": {k: {"header": st["header"], "lines": [[i, l["label"], l["section"], l["cur"], l["prior"]]
                                                                                                 for i, l in enumerate(st["lines"])]}
                                                         for k, st in stmts.items()}}))["data"]
        m, unit, probs = P.verify_mapping(stmts, ans, header)
        if probs:
            return d, stmts, None, probs
        vals, probs, _ = P.evaluate({"period_end_year": d["fiscal_year"]}, stmts, m, unit, "ifrs")
        return d, stmts, vals, probs

    def test_fy2025(self):
        d, stmts, vals, probs = self.run_gpt("innovent_2025fy_ann", FakeGPT())
        self.assertEqual(probs, [])
        self.assertNotIn("cashflow", stmts)                   # 业绩公告没有现金流量表（在年报里）
        near(self, vals, INNOVENT_FY25, "innovent FY2025")
        # 信达没有少数股东：归属于母公司的净利润、权益就是合计数
        self.assertEqual(vals["income"]["cur"]["net_income_parent"], vals["income"]["cur"]["net_income"])
        self.assertEqual(vals["balance"]["prior"]["equity_parent"], vals["balance"]["prior"]["total_equity"])

    def test_h1_2026(self):
        d, stmts, vals, probs = self.run_gpt("innovent_2026h1_ann", FakeGPT())
        self.assertEqual(probs, [])
        near(self, vals, INNOVENT_H1_26, "innovent 2026H1")

    def test_wrong_answers_rejected(self):
        def wrong_rnd(ans, sts):          # 研发费用对到了销售费用那一行
            ans["income"]["rnd"] = ids_for(sts["income"]["lines"], [("Selling and marketing expenses", None)])

        def wrong_revenue(ans, sts):      # 营收对到了其他收入
            ans["income"]["revenue"] = ids_for(sts["income"]["lines"], [("Other income", None)])

        def bad_ids(ans, sts):
            ans["income"]["net_income"] = [999]

        def bad_unit(ans, sts):           # 单位不在表头原文里
            ans["unit"] = "RMB million"

        def other_table(ans, sts):        # 用了别的表的行号
            ans["balance"]["cash"] = ["C3"]

        def half_assets(ans, sts):        # 总资产只给了流动资产小计：资产 ≠ 负债 + 权益
            ans["balance"]["total_assets"] = ids_for(sts["balance"]["lines"], [("[小计] Current assets", None)])

        def wrong_cost(ans, sts):         # 营业成本对到了研发费用（行名不符合）
            ans["income"]["cost_of_sales"] = ids_for(sts["income"]["lines"], [("R&D expenses", None)])

        for tweak, key in ((wrong_rnd, "rnd"), (wrong_revenue, "revenue"), (bad_ids, "不存在"), (bad_unit, "单位"), (other_table, "本表行号"),
                           (half_assets, "资产 ≠ 负债 + 权益"), (wrong_cost, "cost_of_sales")):
            d, stmts, vals, probs = self.run_gpt("innovent_2026h1_ann", FakeGPT(tweaks=[tweak]))
            self.assertTrue(probs and any(key in p for p in probs), (tweak.__name__, probs))

    def test_no_minority_interests(self):
        """信达没有少数股东：GPT 把“归属于母公司的权益”对到权益合计行也不算错（程序按合计数记），对到 Reserves 才算错。"""
        def to_total(ans, sts):
            ans["balance"]["equity_parent"] = ["B%d" % i for i in ids_for(sts["balance"]["lines"], [("Total equity", None)])]
        d, stmts, vals, probs = self.run_gpt("innovent_2026h1_ann", FakeGPT(tweaks=[to_total]))
        self.assertEqual(probs, [])
        self.assertAlmostEqual(vals["balance"]["cur"]["equity_parent"], 20745.84, places=6)

    def test_guard_comprehensive_attribution(self):
        line = {"label": "Owners of the Company", "section": "Total comprehensive income for the period attributable to:"}
        self.assertIn("综合收益", P.guard_problem("net_income_parent", line))
        self.assertIsNone(P.guard_problem("net_income_parent", dict(line, section="Profit for the period attributable to:")))
        self.assertIsNotNone(P.guard_problem("total_debt", {"label": "Lease liabilities", "section": "Current liabilities"}))
        self.assertIsNone(P.guard_problem("cash", {"label": "Bank balances and cash", "section": "Current assets"}))
        self.assertIsNotNone(P.guard_problem("cash", {"label": "Restricted cash", "section": "Current assets"}))
        # 药明生物 2023 年报表的小标题是单数 “Non-current Asset”
        self.assertIsNone(P.guard_problem("total_assets", {"label": "[小计] Non-current Asset", "section": "Non-current Asset"}))
        self.assertIsNotNone(P.guard_problem("total_assets", {"label": "Total Assets less Current Liabilities", "section": ""}))
        self.assertIsNone(P.guard_problem("total_liabilities", {"label": "[小计] Current Liabilities", "section": "Current Liabilities"}))


# ---------------------------------------------------------------- 端到端：发现报告 → 处理 → 统一格式的行
class FakeSource:
    """代替 cninfo / hkex 模块：discover 返回固定样本的报告。"""

    def __init__(self, names, style, market):
        self.names, self.STYLE, self.MARKET, self.SOURCE_ZH = names, style, market, "测试来源"

    def make_http(self, ctx):
        return None

    def discover(self, company, ctx, http, state, res):
        docs = []
        for n in self.names:
            d = load_fixture(n)[0]
            docs.append({k: d[k] for k in ("id", "title", "url", "published", "fiscal_year", "months", "kind")})
        return docs


class TestEndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, "state"))
        self.saved = (P.pdf_pages, P.pdf_layout)
        by_url = {}
        for n in ("hengrui_2026h1", "hengrui_2026q3", "innovent_2025fy_ann", "innovent_2026h1_ann"):
            d, pages, layout = load_fixture(n)
            by_url[d["url"]] = (pages, layout)
        P.pdf_pages = lambda http, url: by_url[url][0]
        P.pdf_layout = lambda http, url, nums: {k: v for k, v in by_url[url][1].items() if k in nums}
        self.reg = RG.load(ROOT)

    def tearDown(self):
        P.pdf_pages, P.pdf_layout = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ctx(self, gpt=None):
        return Context(self.tmp, CFG, today=dt.date(2026, 11, 22), gpt=gpt)

    def write(self, co, res):
        st = UnifiedStore(os.path.join(self.tmp, "data", co["id"]))
        for name, rows in res.rows.items():
            st.replace(name, rows)
        self.assertEqual(st.problems(), [])
        return st

    def test_hengrui(self):
        co = RG.get(self.reg, "hengrui")
        src = FakeSource(["hengrui_2026h1", "hengrui_2026q3"], "cas", "A")
        res = P.run_update(co, self.ctx(), src)
        self.assertTrue(res.ok, res.errors)
        st = self.write(co, res)
        inc = {(r["fiscal_year"], r["fiscal_period"]): r for r in st.rows["income"]}
        self.assertEqual(inc[("2026", "H1")]["basis"], "reported")
        q3 = inc[("2026", "Q3")]
        self.assertEqual((q3["basis"], q3["months"], q3["period_start"], q3["period_end"]), ("derived", "3", "2026-07-01", "2026-09-30"))
        self.assertAlmostEqual(float(q3["revenue"]), 24408.76272419 - 15455.58372811, places=5)
        self.assertAlmostEqual(float(q3["net_income"]), 6923.15405806 - 4465.28241988, places=5)
        self.assertEqual(q3["eps_diluted"], "")                    # 每股收益不推算
        self.assertIn(" − ", q3["source"])
        self.assertEqual(inc[("2025", "H1")]["source"], "http://static.cninfo.com.cn/finalpage/2026-08-20/1225483600.PDF（上年同期比较数）")
        bal = {r["period_end"]: r for r in st.rows["balance"]}
        self.assertEqual(sorted(bal), ["2025-12-31", "2026-06-30", "2026-09-30"])
        self.assertEqual(bal["2026-06-30"]["fiscal_period"], "Q2")
        self.assertAlmostEqual(float(bal["2026-06-30"]["cash_and_sti"]), 38734.32427837 + 107.45916228, places=5)
        cf = {(r["fiscal_year"], r["fiscal_period"]): r for r in st.rows["cashflow"]}
        self.assertAlmostEqual(float(cf[("2026", "H1")]["fcf"]), 1987.00387234 - 1577.50532286, places=5)
        recs = P.load_records(self.ctx(), "hengrui")
        self.assertEqual(sorted(recs), ["2026-9M", "2026-H1"])
        self.assertEqual(recs["2026-H1"]["mapping_source"], "A 股统一格式对照表")
        # 第二次运行：没有新报告，不重新处理，结果相同
        res2 = P.run_update(co, self.ctx(), src)
        self.assertTrue(res2.ok)
        self.assertEqual(res2.rows["income"], res.rows["income"])

    def test_offline_backfill_is_blank_only_and_idempotent(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from pathlib import Path
        from agent.adapters import cn_backfill
        root = Path(self.tmp)
        for rel in ("agent/config.json", "companies/registry.json"):
            (root / rel).parent.mkdir(exist_ok=True)
            shutil.copyfile(Path(ROOT) / rel, root / rel)
        co = RG.get(self.reg, "hengrui")
        src = FakeSource(["hengrui_2026h1"], "cas", "A")
        st = self.write(co, P.run_update(co, self.ctx(), src))
        row = st.rows["income"][0]
        original = row["rnd"]
        self.assertTrue(original)
        row["rnd"] = ""
        # 存档重放没有此拆分，仍须完整保留已经导出的非空 segments 文件。
        st.upsert("segments", [dict(row, axis="product", member="Test", value=row["revenue"])])
        st.save()
        snap = lambda: {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        before = snap()
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(cn_backfill.main(["--company", co["id"]], root=self.tmp), 0)
            self.assertEqual(before, snap())
            self.assertEqual(cn_backfill.main(["--all", "--apply"], root=self.tmp), 0)
            after = snap()
            self.assertEqual(before[root / "data/hengrui/segments.csv"], after[root / "data/hengrui/segments.csv"])
            self.assertEqual(UnifiedStore(st.dir).rows["income"][0]["rnd"], original)
            self.assertEqual(cn_backfill.main(["--all", "--apply"], root=self.tmp), 0)
            self.assertEqual(after, snap())
            row["rnd"] = "100"
            st.save()
            changed = snap()
            self.assertEqual(cn_backfill.main(["--all", "--apply"], root=self.tmp), 1)
            self.assertEqual(changed, snap())

    def test_innovent_with_gpt(self):
        co = RG.get(self.reg, "innovent")
        src = FakeSource(["innovent_2025fy_ann", "innovent_2026h1_ann"], "ifrs", "HK")
        res = P.run_update(co, self.ctx(), src)                     # GPT 停用：排队等 Claude 回答，暂缓，不算错
        self.assertTrue(res.ok)
        self.assertTrue(any("排队" in w for w in res.warnings), res.warnings)
        self.assertEqual(res.rows, {})
        from agent.core import llmq
        asks = llmq.list_asks(self.tmp)
        self.assertEqual(sorted(a[1] for a in asks), ["mapping-2025-FY-ann-1", "mapping-2026-H1-ann-1"])
        class Broke(FakeGPT):                                       # OpenAI 额度用完：暂缓，不算程序异常
            def respond(self, *a, **kw):
                from agent.pipeline.gpt import GPTError
                raise GPTError("OpenAI 账户额度用完")
        res = P.run_update(co, self.ctx(Broke()), src)
        self.assertTrue(res.ok, res.errors)
        self.assertTrue(any("额度用完" in w for w in res.warnings), res.warnings)
        # Claude 会话回答其中一份（这里用假 GPT 的回答代替），下次运行没有 GPT 也能核对后写入
        k = "mapping-2026-H1-ann-1"
        with open(os.path.join(self.tmp, "state", "innovent", "llm", k + ".ask.json"), encoding="utf-8") as f:
            q = json.load(f)
        ansf = os.path.join(self.tmp, "ans.json")
        with open(ansf, "w", encoding="utf-8") as f:
            json.dump(FakeGPT().respond(q["instructions"], q["input"])["data"], f)
        self.assertEqual(llmq.main(["--root", self.tmp, "answer", "innovent", k, ansf, "--by", "Claude"]), 0)
        res = P.run_update(co, self.ctx(), src)
        self.assertTrue(res.ok, res.errors)
        recs = P.load_records(self.ctx(), "innovent")
        self.assertEqual(recs["2026-H1-ann"]["status"], "ok")
        self.assertIn("Claude 对照", recs["2026-H1-ann"]["mapping_source"])
        self.assertEqual([a[1] for a in llmq.list_asks(self.tmp)], ["mapping-2025-FY-ann-1"])   # 用完的删掉，另一份还在排队
        gpt = FakeGPT()
        res = P.run_update(co, self.ctx(gpt), src)
        self.assertTrue(res.ok, res.errors)
        self.assertEqual(len(gpt.calls), 1)                       # 剩下那份问 GPT（两份公告版式不同）
        self.assertNotIn("cashflow", gpt.calls[0]["statements"])
        st = self.write(co, res)
        inc = {(r["fiscal_year"], r["fiscal_period"]): r for r in st.rows["income"]}
        self.assertEqual(sorted(inc), [("2024", "FY"), ("2025", "FY"), ("2025", "H1"), ("2025", "H2"), ("2026", "H1")])
        h2 = inc[("2025", "H2")]
        self.assertEqual(h2["basis"], "derived")
        self.assertAlmostEqual(float(h2["revenue"]), 13041.523 - 5953.094, places=6)
        self.assertAlmostEqual(float(h2["net_income"]), 813.565 - 834.321, places=6)
        self.assertEqual(inc[("2026", "H1")]["operating_income"], "")    # 报表没印营业利润：留空
        bal = {r["period_end"]: r for r in st.rows["balance"]}
        self.assertEqual({k: v["fiscal_period"] for k, v in bal.items()}, {"2024-12-31": "FY", "2025-12-31": "FY", "2026-06-30": "H1"})
        self.assertAlmostEqual(float(bal["2025-12-31"]["total_assets"]), 37347.839, places=6)
        # 再运行一次：版式相同的报告不再问 GPT
        gpt2 = FakeGPT()
        P.run_update(co, self.ctx(gpt2), src)
        self.assertEqual(gpt2.calls, [])
        # 核对规则改了（CHECK_VERSION）：用存下的报表行和原有的对照重新核对，不问 GPT，结果不变
        saved = P.CHECK_VERSION
        try:
            P.CHECK_VERSION = saved + 1
            gpt3 = FakeGPT()
            res3 = P.run_update(co, self.ctx(gpt3), src)
            self.assertEqual(gpt3.calls, [])
            self.assertTrue(res3.ok, res3.errors)
            self.assertEqual(res3.rows["income"], res.rows["income"])
            self.assertTrue(all(r["check_version"] == saved + 1 for r in P.load_records(self.ctx(), "innovent").values()))
        finally:
            P.CHECK_VERSION = saved

    def test_partial_reuse(self):
        """版式和以前某份报告相同的表沿用对照，其余的表才交给 GPT；合并后沿用的对照不能被冲掉。"""
        co = RG.get(self.reg, "innovent")
        src = FakeSource(["innovent_2026h1_ann"], "ifrs", "HK")
        P.run_update(co, self.ctx(FakeGPT()), src)
        recs = P.load_records(self.ctx(), "innovent")
        rec = copy.deepcopy(recs["2026-H1-ann"])
        rec.update(doc="2026-H1-rep", kind="report", url=rec["url"] + "#report", published="2026-09-29")
        for k in ("mapping", "mapping_labels", "signatures", "values", "status", "problems"):
            rec.pop(k, None)                                   # 新拆出来的报告还没有对照
        rec["statements"]["cashflow"] = {"pages": [70], "header": ["RMB'000 RMB'000"], "unit_text": "RMB'000 RMB'000", "eps_cents": False, "bad": [],
                                         "lines": [["Net cash from operating activities", "", "3,588,341", "1,822,170"],
                                                   ["Purchase of property, plant and equipment", "", "(184,553)", "(150,205)"],
                                                   ["Net cash used in investing activities", "", "(1,000,000)", "(500,000)"],
                                                   ["Net cash used in financing activities", "", "(100,000)", "(200,000)"],
                                                   ["Net increase in cash and cash equivalents", "", "2,488,341", "1,122,170"],
                                                   ["Cash and cash equivalents at end of the period", "", "9,999,999", "8,888,888"]]}
        spec = dict(INNOVENT_MAP, cashflow={"cfo": [("Net cash from operating activities", None)],
                                            "capex": [("Purchase of property, plant and equipment", None)]})
        gpt = FakeGPT(spec=spec)
        out = P.finish_record(rec, co, self.ctx(gpt), recs)
        self.assertEqual(out["status"], "ok", out.get("problems"))
        self.assertEqual(list(gpt.calls[0]["statements"]), ["cashflow"])
        self.assertIn("沿用 2026-H1-ann", out["mapping_source"])
        self.assertAlmostEqual(out["values"]["income"]["cur"]["revenue"], 8617.801, places=6)
        self.assertAlmostEqual(out["values"]["cashflow"]["cur"]["capex"], 184.553, places=6)

    def test_quarters_restated_in_annual_report(self):
        """年报说这一年的季度数据与已披露的季报存在重大差异（勾“是”）：第二年季报里的上年同期数与当初季报不同，算有说明。"""
        co = RG.get(self.reg, "hengrui")
        P.run_update(co, self.ctx(), FakeSource(["hengrui_2026q3"], "cas", "A"))
        recs = P.load_records(self.ctx(), "hengrui")
        nxt = copy.deepcopy(recs["2026-9M"])
        nxt.update(doc="2027-9M", title="2027年三季度报告", fiscal_year=2027, published="2027-10-28", restatement_texts=[],
                   period_end="2027-09-30")
        nxt["values"]["income"]["prior"] = dict(recs["2026-9M"]["values"]["income"]["cur"])
        nxt["values"]["income"]["prior"]["revenue"] += 20
        recs["2027-9M"] = nxt
        probs = P.consistency(recs, 12)[0]
        self.assertTrue(any("2026 年 9 个月 revenue" in p for p in probs), probs)
        fy = {"doc": "2026-FY", "title": "2026年年度报告", "kind": "report", "months": 12, "fiscal_year": 2026, "status": "failed",
              "published": "2027-04-28", "restatement_texts": ["上述财务指标或其加总数是否与公司已披露季度报告、半年度报告相关财务指标存在重大 差异 □是 否"]}
        recs["2026-FY"] = fy
        self.assertTrue(P.consistency(recs, 12)[0])                                  # 勾“否”不算
        fy["restatement_texts"] = ["关财务指标存在重大 差异 □是 \uf052否"]
        self.assertTrue(P.consistency(recs, 12)[0])
        fy["restatement_texts"] = ["关财务指标存在重大 差异 \uf052是 □否 本报告期内,公司以现金增资持有重庆宸安生物制药有限公司 51%股权"]   # 从句子中间开始；勾是私有字符
        probs, notes, _ = P.consistency(recs, 12)
        self.assertEqual(probs, [])
        self.assertTrue(any("已重述" in n for n in notes), notes)

    def test_gpt_retry_and_failure(self):
        co = RG.get(self.reg, "innovent")
        src = FakeSource(["innovent_2026h1_ann"], "ifrs", "HK")

        def wrong(ans, sts):
            ans["income"]["rnd"] = ids_for(sts["income"]["lines"], [("Selling and marketing expenses", None)])
        gpt = FakeGPT(tweaks=[wrong])                               # 第一次错、第二次对
        res = P.run_update(co, self.ctx(gpt), src)
        self.assertTrue(res.ok, res.errors)
        self.assertEqual(len(gpt.calls), 2)
        self.assertTrue(gpt.calls[1].get("feedback"))
        rec = P.load_records(self.ctx(), "innovent")["2026-H1-ann"]
        self.assertIn("第 2 次", rec["mapping_source"])
        shutil.rmtree(os.path.join(self.tmp, "state"))
        gpt = FakeGPT(tweaks=[wrong, wrong])                        # 两次都错：这份报告不写入，记为需要处理
        res = P.run_update(co, self.ctx(gpt), src)
        self.assertFalse(res.ok)
        self.assertTrue(any("没通过核对" in e["detail"] for e in res.errors), res.errors)
        self.assertEqual(res.rows, {})

    def test_consistency(self):
        co = RG.get(self.reg, "hengrui")
        P.run_update(co, self.ctx(), FakeSource(["hengrui_2026h1", "hengrui_2026q3"], "cas", "A"))
        recs = P.load_records(self.ctx(), "hengrui")
        self.assertEqual(P.consistency(recs, 12)[0], [])
        bad = copy.deepcopy(recs)
        bad["2026-9M"]["values"]["balance"]["prior"]["total_assets"] += 5          # 上年末总资产和半年报写的不一样
        probs, notes, warns = P.consistency(bad, 12, fresh={"2026-9M"})
        self.assertTrue(probs and "没有重述说明" in probs[0], probs)
        bad["2026-9M"]["restatement_texts"] = ["公司是否需追溯调整或重述以前年度会计数据 □是 否"]   # 固定问句不算说明
        self.assertTrue(P.consistency(bad, 12, fresh={"2026-9M"})[0])
        bad["2026-9M"]["restatement_texts"] = ["注：因会计政策变更，追溯调整上年同期数"]
        probs, notes, warns = P.consistency(bad, 12, fresh={"2026-9M"})
        self.assertEqual(probs, [])
        self.assertTrue(notes and warns)
        bad["2026-9M"]["values"]["balance"]["prior"]["receivables"] = 1.0         # 非核心科目对不上只列出来
        bad["2026-9M"]["restatement_texts"] = []
        bad["2026-9M"]["values"]["balance"]["prior"]["total_assets"] -= 5
        probs, notes, warns = P.consistency(bad, 12)
        self.assertEqual(probs, [])
        self.assertTrue(any("receivables" in n for n in notes))

    def test_restatement_phrases(self):
        self.assertTrue(P.RESTATE.search("注:因会计政策变更,追溯调整上年同期营业成本以及毛利率。"))
        self.assertTrue(P.RESTATE.search("(1). 重要会计政策变更 √适用 □不适用"))
        self.assertTrue(P.RESTATE.search("2025 (restated)"))
        self.assertFalse(P.RESTATE.search("公司是否需追溯调整或重述以前年度会计数据 □是 否"))
        self.assertFalse(P.RESTATE.search("本期发生同一控制下企业合并的，被合并方在合并前实现的净利润为：0 元"))
        self.assertTrue(P.RESTATE.search("Certain comparative figures have been reclassified to conform to the current period presentation."))
        self.assertFalse(P.RESTATE.search("the Company adopted the fourteenth amended and restated memorandum and articles"))
        self.assertFalse(P.RESTATE.search("pipeline represented by IBI363"))


def _st(rows, header=None):
    """简化的报表：rows 为 (行名, 本期, 上期[, 小节])。"""
    return {"header": header or [], "bad": [], "lines": [{"label": r[0], "cur": r[1], "prior": r[2], "section": r[3] if len(r) > 3 else ""}
                                                         for r in rows]}


class TestSupplement(unittest.TestCase):
    """核对通过的原表仍可能少选了行。导出时两列都核对，保留缓存里的原对照。"""

    def record(self, kind, lines, mapping, style="ifrs"):
        st = _st(lines)
        unit = {"scale": 1.0, "currency": "USD"}
        vals, probs, _ = P.evaluate({"period_end_year": 2025}, {kind: st}, {kind: mapping}, unit, style)
        self.assertEqual(probs, [])
        saved = {"header": [], "pages": [1], "lines": [[l[k] for k in ("label", "section", "cur", "prior")] for l in st["lines"]]}
        return {"status": "ok", "style": style, "period_end": "2025-12-31", "unit": unit, "values": vals,
                "statements": {kind: saved}, "mapping": {kind: mapping}, "url": "report.pdf"}

    def test_loss_and_combined_eps(self):
        lines = [("Revenue", "100", "80"), ("Expenses", "(120)", "(90)"), ("Loss from operations", "(20)", "(10)"),
                 ("Finance costs", "(2)", "(2)"), ("Loss before tax", "(22)", "(12)"), ("Loss for the year", "(22)", "(12)"),
                 ("Loss per share – Basic and diluted (USD)", "(4.40)", "(2.40)")]
        r = self.record("income", lines, {"revenue": [0], "pretax_income": [4], "net_income": [5]})
        v = P._supplement(r)["values"]["income"]
        self.assertEqual((v["cur"]["operating_income"], v["prior"]["eps_diluted"]), (-20, -2.4))
        self.assertIsNone(r["values"]["income"]["cur"]["operating_income"])
        r["statements"]["income"]["lines"][6][0] = "Basic loss per share (USD)"
        self.assertIsNone(P._supplement(r)["values"]["income"]["prior"]["eps_diluted"])
        r["statements"]["income"]["lines"][2][3] = "(100)"
        self.assertIsNone(P._supplement(r)["values"]["income"]["cur"]["operating_income"])

    def test_profit_loss_caption_with_opposite_signs(self):
        lines = [("Revenue", "120", "80"), ("Expenses", "(100)", "(90)"),
                 ("Profit/(loss) from operations", "20", "(10)"), ("Finance costs", "(2)", "(2)"),
                 ("Profit/(loss) before taxation", "18", "(12)"), ("Net profit", "18", "(12)")]
        r = self.record("income", lines, {"revenue": [0], "pretax_income": [4], "net_income": [5]})
        values = P._supplement(r)["values"]["income"]
        self.assertEqual((values["cur"]["operating_income"], values["prior"]["operating_income"]), (20, -10))
        r["statements"]["income"]["lines"][2][0] = "Profit from discontinued operations"
        self.assertIsNone(P._supplement(r)["values"]["income"]["cur"]["operating_income"])

    def test_segment_profit_reconciles_to_consolidated(self):
        lines = [("Revenue", "100", "80"), ("Expenses", "(90)", "(75)"), ("Financial income", "2", "1"),
                 ("Financial expenses", "(4)", "(2)"), ("Profit before tax", "8", "4"), ("Net profit", "8", "4"),
                 ("Total segment operating profit", "10", "5"), ("Basic and diluted earnings per share", "0.25", "0.12")]
        r = self.record("income", lines, {"revenue": [0], "pretax_income": [4], "net_income": [5]})
        r["url"] = "release.htm"
        v = P._supplement(r)["values"]["income"]["cur"]
        self.assertEqual((v["operating_income"], v["eps_diluted"]), (10, 0.25))
        r["statements"]["income"]["lines"][6][3] = "15"
        self.assertIsNone(P._supplement(r)["values"]["income"]["cur"]["operating_income"])

    def test_current_assets_require_both_subtotals(self):
        lines = [("[小计] Non-current assets", "40", "30"), ("Cash", "30", "25", "Current assets"),
                 ("Inventories", "10", "5"), ("[小计] Other receivables", "40", "30"),
                 ("Total assets", "80", "60"), ("Total liabilities", "60", "40"), ("Total equity", "20", "20")]
        r = self.record("balance", lines, {"total_assets": [4], "total_liabilities": [5], "total_equity": [6]})
        self.assertEqual(P._supplement(r)["values"]["balance"]["cur"]["total_current_assets"], 40)
        for i in (0, 1, 3):
            bad = copy.deepcopy(r)
            bad["statements"]["balance"]["lines"][i][3] = "99"
            self.assertIsNone(P._supplement(bad)["values"]["balance"]["cur"]["total_current_assets"])

    def test_truncated_capex_needs_only_outflow(self):
        lines = [("经营活动产生的现金流量净额", "100", "90"), ("投资活动现金流入小计", "5", "3"),
                 ("购建固定资产、无形资产和其他长", "70", "60"), ("投资活动现金流出小计", "70", "60")]
        r = self.record("cashflow", lines, {"cfo": [0]}, "cas")
        self.assertEqual(P._supplement(r)["values"]["cashflow"]["cur"]["capex"], 70)
        r["statements"]["cashflow"]["lines"][3][3] = "70"
        self.assertIsNone(P._supplement(r)["values"]["cashflow"]["cur"]["capex"])

    def test_discontinued_uses_signed_printed_line(self):
        lines = [("Revenue", "100", "80"), ("Profit before tax", "100", "80"), ("Income tax expense", "(15)", "(10)"),
                 ("Profit for the year from discontinued operations", "25", "(20)"), ("Net profit", "110", "50")]
        r = self.record("income", lines, {"revenue": [0], "pretax_income": [1], "income_tax": [2], "net_income": [4]})
        v = P._supplement(r)["values"]["income"]
        self.assertEqual((v["cur"]["income_tax"], v["prior"]["after_tax_items"]), (15, -20))
        self.assertEqual(P._unified("income", v["cur"])["after_tax_items"], 25)
        r["statements"]["income"]["lines"][3][0] = "Other income"
        self.assertIsNone(P._supplement(r)["values"]["income"]["cur"]["income_tax"])


class TestBatch2Layouts(unittest.TestCase):
    """第二批中国公司的版式（2026-12-06，样本取自三生制药、翰森制药、科伦博泰、映恩生物、荣昌生物、中国生物制药、智飞生物、联影医疗的报告原文）。"""

    def test_paren_numbers_with_spaces(self):
        self.assertEqual(P.fix_paren_numbers("信用减值损失 (512,345.67 ) ( 1,234.00 )"), "信用减值损失 (512,345.67) (1,234.00)")
        self.assertEqual(P.fix_paren_numbers("其中:营业成本 七(61) (1)"), "其中:营业成本 七(61) (1)")
        label, vals = P.split_line(P.fix_paren_numbers("信用减值损失 (512,345.67 ) (1,234.00 )"))
        self.assertEqual((label, vals), ("信用减值损失", [(-512345.67, "(512,345.67)"), (-1234.0, "(1,234.00)")]))

    def test_split_decimal(self):
        line = P.fix_paren_numbers("经营活动产生的现金流量净额 64 4,476,981,262. 22 3,414,217,063.59")
        self.assertEqual(line, "经营活动产生的现金流量净额 64 4,476,981,262.22 3,414,217,063.59")
        self.assertEqual(P.cas_core(P.split_line(line)[0]), "经营活动产生的现金流量净额")

    def test_split_last_digit(self):
        self.assertEqual(P.fix_paren_numbers("归属于母公司所有者权益合计 17,993,261,369.1 3 17,483,275,310.26"),
                         "归属于母公司所有者权益合计 17,993,261,369.13 17,483,275,310.26")
        self.assertEqual(P.fix_paren_numbers("Finance expenses (27.4) 3"), "Finance expenses (27.4) 3")    # 没有两位小数的数：不动

    def test_split_thousands_group(self):
        # 科伦博泰 2026 中期业绩公告：流动负债小计“869,520”断成“869,5 20”，程序把“869,5”当成了行名，整张资产负债表对不上
        self.assertEqual(P.split_line(P.fix_paren_numbers("869,5 20 1,004,494")), ("", [(869520.0, "869,520"), (1004494.0, "1,004,494")]))
        self.assertEqual(P.fix_paren_numbers("Net current assets 4,642,5 66 4,144,141"), "Net current assets 4,642,566 4,144,141")
        self.assertEqual(P.fix_paren_numbers("Lease liabilities 34,053 44,401"), "Lease liabilities 34,053 44,401")   # 完整的数：不动
        self.assertEqual(P.fix_paren_numbers("Other 1,2 3"), "Other 1,2 3")                                       # 补不满三位：不动
        self.assertEqual(P.fix_paren_numbers("Note 12 1,234 5,678"), "Note 12 1,234 5,678")

    def test_ligatures(self):
        self.assertEqual(P.fix_ligatures("Consolidated Statement of Profi t or Loss"), "Consolidated Statement of Profit or Loss")
        self.assertEqual(P.fix_ligatures("Gross Pro/f_it 589,400 568,205"), "Gross Profit 589,400 568,205")
        self.assertEqual(P.fix_ligatures("Interim Condensed Consolidated Statement of Profi  t or Loss"),
                         "Interim Condensed Consolidated Statement of Profit or Loss")
        self.assertEqual(P.fix_ligatures("the fi nancial statements"), "the financial statements")
        self.assertEqual(P.fix_ligatures("Staff costs (1,234) (1,000)"), "Staff costs (1,234) (1,000)")

    def test_split_and_sentence_case_titles(self):
        for line, nxt, kind in (("Interim Condensed Consolidated Statement", "of Profit or Loss", "income"),
                                ("Interim Condensed Consolidated", "Balance Sheet", "balance"),
                                ("Consolidated statement of profit or loss", "for the six months ended June 30, 2025", "income"),
                                ("Consolidated statement of financial position", "at June 30, 2025 – unaudited", "balance")):
            self.assertEqual(P.title_kind(line, nxt)[0], kind, line)
        self.assertEqual(P.title_kind("consolidated statement of profit or loss, which has been prepared", "x")[0], None)

    def test_bare_notes_header_does_not_end_statement(self):
        pages = [[], ["INTERIM CONDENSED CONSOLIDATED STATEMENT OF FINANCIAL POSITION", "30 June 2024", "Notes", "30 June", "2024",
                      "31 December", "2023", "RMB'000 RMB'000", "NON-CURRENT ASSETS", "Property, plant and equipment 2,784,189 2,833,055",
                      "Total non-current assets 3,260,658 3,299,310", "Inventories 740,650 741,560", "Total current assets 2,493,879 2,228,933"],
                 ["INTERIM CONDENSED CONSOLIDATED STATEMENT OF FINANCIAL POSITION (continued)", "30 June 2024",
                  "NET CURRENT ASSETS 845,451 1,091,392", "Total equity 2,664,610 3,437,269", "Notes to the financial statements"]]
        blocks = P.find_blocks(pages)
        self.assertEqual([(k, sorted({p for p, _ in ls})) for k, ls in blocks], [("balance", [2, 3])])
        # 续页的表头里也有单独一行的 Notes（翰森制药、微创医疗）
        pages[2] = pages[2][:2] + ["Notes", "30 June", "2024"] + pages[2][2:]
        blocks = P.find_blocks(pages)
        self.assertEqual([(k, sorted({p for p, _ in ls})) for k, ls in blocks], [("balance", [2, 3])])
        self.assertIn("Total equity 2,664,610 3,437,269", [l for _, l in blocks[0][1]])

    def test_garbled_labels(self):
        st = _st([("Payments for purchase of intangible assets", "(10,091)", "(3,759)"), ("˹ಛ", "(67,648)", "(58,108)"),
                  ("", "2,700,000,000", ""), ("[小计] Investing activities", "(77,739)", "(61,867)"), ("購買無形資產", "(1)", "(2)")])
        self.assertEqual(P.unreadable_lines(st), ["˹ಛ"])

    def test_current_only_items(self):
        """短期投资等只取流动资产里的行：非流动资产里的定期存款、金融资产去掉；认不出流动资产这一节时不动。"""
        st = _st([("Term deposits", "1,108,000", "806,252", "Non-current assets"),
                  ("Other financial assets", "7,037,974", "6,291,367", "Non-current assets"),
                  ("Other financial assets", "2,622,589", "886,741", "Current assets"),
                  ("Cash and cash equivalents", "8,000,000", "7,000,000", "Current assets"),
                  ("[小计] Current assets", "25,005,509", "22,013,335", "Current assets")])
        m = {"short_term_investments": [0, 1, 2], "cash": [3], "total_current_assets": [4]}
        self.assertEqual(P.current_only(st, m)["short_term_investments"], [2])
        self.assertEqual(P.current_only(st, m)["cash"], [3])
        for l in st["lines"]:
            l["section"] = ""
        self.assertEqual(P.current_only(st, m)["short_term_investments"], [0, 1, 2])

    def test_three_columns_per_year(self):
        """微创医疗 2025 年度：每年“持续经营 / 终止经营 / 合计”三列，取合计列，每行核对 持续 + 终止 = 合计。"""
        text = """CONSOLIDATED STATEMENT OF PROFIT OR LOSS
for the year ended 31 December 2025
(Expressed in United States dollars)
2025 2024
Continuing
operations
Discontinued
operation
(note 15(a)) Total
Continuing
operations
Discontinued
operation
(note 15(a)) Total
Note US$'000 US$'000 US$'000 US$'000 US$'000 US$'000
Revenue 4 994,909 110,472 1,105,381 924,369 106,694 1,031,063
Cost of sales (441,398) (29,399) (470,797) (428,048) (28,923) (456,971)
Gross profit 553,511 81,073 634,584 496,321 77,771 574,092
Research and development costs (135,499) (11,005) (146,504) (202,958) (13,557) (216,515)
Distribution costs (294,601) (23,514) (318,115) (285,540) (18,614) (304,154)
Expected credit loss on trade and other
receivables and financial guarantee issued (5,235) – (5,235) (2,250) – (2,250)
Profit/(loss) before taxation 6 (232,490) 308,913 76,423 (267,036) 42,251 (224,785)
Income tax 7(a) (23,223) (14,773) (37,996) (36,104) (7,570) (43,674)
Profit/(loss) for the year (255,713) 294,140 38,427 (303,140) 34,681 (268,459)
Diluted (in cents) (12.84) 14.36 1.52 (13.14) 0.99 (12.15)"""
        lines = [(3, l) for l in text.splitlines()]
        self.assertTrue(P._three_per_year(lines))
        st = P.parse_block(lines)
        got = {l["label"]: (l["cur"], l["prior"]) for l in st["lines"]}
        self.assertEqual(got["Revenue"], ("1,105,381", "1,031,063"))
        self.assertEqual(got["Profit/(loss) for the year"], ("38,427", "(268,459)"))
        self.assertEqual(got["Expected credit loss on trade and other receivables and financial guarantee issued"], ("(5,235)", "(2,250)"))
        self.assertEqual(got["Diluted (in cents)"], ("1.52", "(12.15)"))
        self.assertEqual(st["bad"], [])
        bad = text.replace("1,105,381", "1,105,391")                   # 合计对不上的行不取
        st = P.parse_block([(3, l) for l in bad.splitlines()])
        self.assertNotIn("Revenue", {l["label"] for l in st["lines"]})
        self.assertFalse(P._three_per_year([(3, "2025 2024"), (3, "Revenue 994,909 924,369")]))

    def test_common_control_restatement(self):
        text = ("（二）合并利润表 … 本期发生同一控制下企业合并的,被合并方在合并前实现的净利润为:-38,120,551.07 元,"
                "上期被合并方实现的净利润为: -56,621,233. 12 元。")
        self.assertEqual(P.restatement_hint({"restatement_texts": [text]}),
                         "同一控制下企业合并，上期被合并方实现的净利润为:-56,621,233.12元")
        for t in ("本期发生同一控制下企业合并的,被合并方在合并前实现的净利润为:0.00 元,上期被合并方实现的净利润为:0.00 元。",
                  "本期发生同一控制下企业合并的,被合并方在合并前实现的净利润为: 元,上期被合并方实现的净利润为: 元。"):
            self.assertEqual(P.restatement_hint({"restatement_texts": [t]}), "")
        self.assertTrue(P.restatement_texts([text]))

    def test_last_subtotal_in_section(self):
        st = _st([("Cash and cash equivalents", "682,508", "712,995", "Current assets"), ("[小计] Current assets", "1,869,501", "1,734,173", "Current assets"),
                  ("Assets classified as held-for-sale", "3,290", "3,100", "Current assets"),
                  ("[小计 2，含上一行“Assets classified as held-for-sale”] Current assets", "1,872,791", "1,737,273", "Current assets"),
                  ("Trade and other payables", "434,260", "638,997", "Current liabilities"), ("[小计] Current liabilities", "1,322,597", "1,179,013", "Current liabilities")])
        self.assertEqual(P._last_subtotal(st, 1), 3)
        self.assertEqual(P._last_subtotal(st, 5), 5)
        self.assertEqual(P._last_subtotal(st, 0), 0)

    def test_total_assets_from_subtotals(self):
        st = _st([("Total non-current assets", "3,260,658", "3,299,310"), ("Total current assets", "2,493,879", "2,228,933"),
                  ("NET CURRENT ASSETS", "845,451", "1,091,392"), ("TOTAL ASSETS LESS CURRENT LIABILITIES", "4,106,109", "4,390,702"),
                  ("Total equity", "2,664,610", "3,437,269")])
        self.assertEqual(P._assets_from_subtotals(st), [0, 1])
        m, unit, probs = P.verify_mapping({"balance": st}, {"balance": {"total_assets": ["B3"], "total_equity": ["B4"]}, "unit": "RMB'000"},
                                          "RMB'000")
        self.assertEqual(m["balance"]["total_assets"], [0, 1])
        self.assertFalse([x for x in probs if "total_assets" in x], probs)

    def test_no_nci_same_row_for_total_and_parent(self):
        st = _st([("Total assets", "10", "9"), ("Share capital", "1", "1"), ("Total equity", "5", "4")])
        m, unit, probs = P.verify_mapping({"balance": st}, {"balance": {"total_equity": ["B2"], "equity_parent": ["B2"]}, "unit": "RMB'000"},
                                          "RMB'000")
        self.assertEqual((m["balance"].get("total_equity"), m["balance"].get("equity_parent")), ([2], None))
        self.assertFalse([x for x in probs if "同时对到" in x], probs)

    def test_including_line_and_discontinued(self):
        st = _st([("REVENUE", "17,574,778", "15,874,403"), ("Cost of sales", "(3,081,084)", "(2,844,780)"), ("Gross profit", "14,493,694", "13,029,623"),
                  ("Other expenses", "(3,541,776)", "(2,711,923)"), ("Including: Research and development costs", "(3,187,558)", "(2,578,342)"),
                  ("PROFIT BEFORE TAX", "10,951,918", "10,317,700"), ("Income tax expense", "(981,324)", "(614,093)"),
                  ("Profit for the period from discontinued operations", "–", "1,606,765"), ("PROFIT FOR THE PERIOD", "9,970,594", "11,310,372")])
        m = {"revenue": [0], "pretax_income": [5], "income_tax": [6], "net_income": [8]}
        self.assertEqual(P.ifrs_income_checks(st, m, 0, 0.001, "本期"), [])
        vals = {name: {"revenue": 17574.778 if col == 0 else 15874.403, "pretax_income": [10951.918, 10317.7][col],
                       "net_income": [9970.594, 11310.372][col]} for col, name in ((0, "cur"), (1, "prior"))}
        probs = P.check_income(st, m, vals, 0.001, "ifrs")
        self.assertFalse([x for x in probs if "净利润" in x], probs)
        self.assertIsNone(vals["prior"]["income_tax"])            # 上期有终止经营：所得税留空
        self.assertAlmostEqual(vals["cur"]["income_tax"], 981.324)

    def test_cas_unlabeled_add_line(self):
        st = _st([("一、营业总收入", "2,374,498,616.11", "11,395,682,504.71"), ("二、营业总成本", "2,434,178,574.47", "9,323,352,619.26"),
                  ("加:其他收益", "13,012,999.37", "6,155,388.63"), ("", "-1,928,650.82", ""),
                  ("信用减值损失(损失以\"-\"号填列)", "-252,152,677.35", "-340,794,403.21"),
                  ("资产减值损失(损失以\"-\"号填列)", "-38,336,112.34", "-1,028,496.41"),
                  ("资产处置收益(损失以\"-\"号填列)", "6,354,306.43", "—"),
                  ("三、营业利润(亏损以\"-\"号填列)", "-332,730,093.07", "1,736,662,374.46")])
        self.assertEqual(P.cas_income_checks(st, {}, 0, 1e-6, "本期"), [])
        st["lines"][3]["cur"] = "-1,000,000.00"                  # 补上也对不上：照样报错
        self.assertTrue(P.cas_income_checks(st, {}, 0, 1e-6, "本期"))

    def test_cas_core_slash_loss(self):
        self.assertEqual(P.cas_core("公允价值变动收益/(损失)"), "公允价值变动收益")
        self.assertEqual(P.cas_core("汇兑收益/(损失)"), "汇兑收益")

    def test_note_reference_without_separator(self):
        self.assertEqual(P._clean_label("其中:营业成本 七(61)"), "其中:营业成本")
        self.assertEqual(P._clean_label('"-"号填列) 七(70)'), '"-"号填列)')
        self.assertEqual(P._clean_label("货币资金 七、1"), "货币资金")

    def test_total_line_among_several(self):
        st = _st([("Profit attributable to shareholders", "1,490", "1,802"),
                  ("Diluted earnings per share from continuing operations", "0.365", "0.369"),
                  ("Diluted earnings per share from discontinued operations", "–", "0.075"),
                  ("Total diluted earnings per share", "0.365", "0.444")])
        self.assertEqual(P._total_of(st, [1, 2, 3]), [3])
        st["lines"][3]["prior"] = "0.500"                           # 合计不等于其余之和：不替 GPT 选
        self.assertIsNone(P._total_of(st, [1, 2, 3]))

    def test_failed_announcement_superseded_by_report(self):
        """同一期间的完整报告已通过：公告没读出来只提醒；没有报告覆盖的公告没读出来照样算需要处理。"""
        from agent.adapters.base import Result
        rec = lambda doc, kind, status, fy, months: {"doc": doc, "title": doc, "url": "u/" + doc, "published": "2024-08-%02d" % (len(doc)),  # noqa: E731
                                                     "kind": kind, "status": status, "fiscal_year": fy, "months": months,
                                                     "problems": ["资产负债表没有对到 total_equity"]}
        records = {"a": rec("2024-H1-ann", "announcement", "failed", 2024, 6), "r": rec("2024-H1-rep", "report", "ok", 2024, 6),
                   "b": rec("2023-H1-ann", "announcement", "failed", 2023, 6)}
        saved, seen = (P.consistency, P.build_rows), []
        P.consistency = lambda recs, *a, **k: (seen.append(sorted(recs)), ([], [], []))[1]
        P.build_rows = lambda *a, **k: {"income": [], "balance": [], "cashflow": [], "segments": []}
        try:
            res = P.finish({"id": "x"}, None, records, Result("x"), [], FakeSource([], "ifrs", "HK"))
        finally:
            P.consistency, P.build_rows = saved
        self.assertEqual([e["name"] for e in res.errors], ["2023-H1-ann 核对"])
        self.assertEqual(seen, [["b", "r"]])                     # 被同期报告取代的公告不参与比对和取数
        self.assertTrue(any(w.startswith("2024-H1-ann：没读出来") for w in res.warnings))

    def test_announcement_keeps_statements_report_lacks(self):
        """报告通过、但没有资产负债表（科伦博泰中报）：公告里的资产负债表照样参与比对和取数，公告的利润表不用；
        公告没通过、而报告缺公告里有的表：不算被覆盖，照样需要处理。"""
        from agent.adapters.base import Result
        rec = lambda doc, kind, status, fy, months, kinds: {  # noqa: E731
            "doc": doc, "title": doc, "url": "u/" + doc, "published": "2026-0%d-01" % (len(doc) % 9 + 1), "kind": kind, "status": status,
            "fiscal_year": fy, "months": months, "problems": ["net_income 行名不符合"],
            "statements": {k: {} for k in kinds}, "values": {k: {"cur": {}, "prior": {}} for k in kinds} if status == "ok" else {}}
        records = {"a": rec("2025-H1-ann", "announcement", "ok", 2025, 6, ["income", "balance"]),
                   "r": rec("2025-H1-rep", "report", "ok", 2025, 6, ["income", "cashflow"]),
                   "b": rec("2026-H1-ann", "announcement", "failed", 2026, 6, ["income", "balance", "cashflow"]),
                   "s": rec("2026-H1-rep", "report", "ok", 2026, 6, ["income", "cashflow"])}
        saved, seen = (P.consistency, P.build_rows), []
        P.consistency = lambda recs, *a, **k: (seen.append({d: sorted(r.get("values") or {}) for d, r in recs.items()}), ([], [], []))[1]
        P.build_rows = lambda *a, **k: {"income": [], "balance": [], "cashflow": [], "segments": []}
        try:
            res = P.finish({"id": "x"}, None, records, Result("x"), [], FakeSource([], "ifrs", "HK"))
        finally:
            P.consistency, P.build_rows = saved
        self.assertEqual(seen[0]["a"], ["balance"])
        self.assertEqual(seen[0]["r"], ["cashflow", "income"])
        self.assertEqual([e["name"] for e in res.errors], ["2026-H1-ann 核对"])
        records["s"]["values"]["balance"] = {"cur": {}, "prior": {}}          # 报告也有资产负债表了：公告整份被取代，没通过只提醒
        P.consistency = lambda recs, *a, **k: (seen.append({d: sorted(r.get("values") or {}) for d, r in recs.items()}), ([], [], []))[1]
        P.build_rows = lambda *a, **k: {"income": [], "balance": [], "cashflow": [], "segments": []}
        try:
            res = P.finish({"id": "x"}, None, records, Result("x"), [], FakeSource([], "ifrs", "HK"))
        finally:
            P.consistency, P.build_rows = saved
        self.assertEqual(res.errors, [])

    def test_failed_report_covered_by_announcement(self):
        """完整报告读不出来、同一期间的业绩公告已通过：只提醒，用公告的数；没有公告覆盖的报告没读出来照样算需要处理。"""
        from agent.adapters.base import Result
        rec = lambda doc, kind, status, fy, months: {"doc": doc, "title": doc, "url": "u/" + doc, "published": "2026-0%d-01" % (len(doc) % 9 + 1),  # noqa: E731
                                                     "kind": kind, "status": status, "fiscal_year": fy, "months": months,
                                                     "problems": ["capex 对到的行“˹ಛ”行名不符合"]}
        records = {"a": rec("2025-FY-ann", "announcement", "ok", 2025, 12), "r": rec("2025-FY-rep", "report", "failed", 2025, 12),
                   "q": rec("2024-FY-rep", "report", "failed", 2024, 12)}
        saved, seen = (P.consistency, P.build_rows), []
        P.consistency = lambda recs, *a, **k: (seen.append(sorted(recs)), ([], [], []))[1]
        P.build_rows = lambda *a, **k: {"income": [], "balance": [], "cashflow": [], "segments": []}
        try:
            res = P.finish({"id": "x"}, None, records, Result("x"), [], FakeSource([], "ifrs", "HK"))
        finally:
            P.consistency, P.build_rows = saved
        self.assertEqual([e["name"] for e in res.errors], ["2024-FY-rep 核对"])
        self.assertEqual(seen, [["a", "q", "r"]])               # 公告没有被（没通过的）报告取代，照常参与比对和取数
        self.assertTrue(any(w.startswith("2025-FY-rep：没读出来，同一期间的业绩公告已通过核对") for w in res.warnings))

    def test_restatement_wordings(self):
        for t in ("Last period's financial information is restated to exclude discontinued operations",
                  "2024 2023 Change RMB'Billion % (Restated (Note 1) ) Revenue 15.87 14.28",
                  "Continuing operations (comparatives are restated)", "% (Unaudited) (Unaudited and restated) Profit"):
            self.assertTrue(P.RESTATE.search(t), t)
        self.assertFalse(P.RESTATE.search("we could be required to restate our financial statements"))

    def test_eps_label_states_main_unit(self):
        st = _st([("Revenue", "1,851,735", "1,941,257"), ("Basic and diluted loss per share (in RMB)", "(39.8)", "(131.3)", "Loss per share")])
        self.assertTrue(P._eps_in_main_unit(st, [1]))
        st["lines"][1]["label"] = "Basic and diluted loss per share"
        self.assertFalse(P._eps_in_main_unit(st, [1]))

    def test_minor_fields_can_be_dropped(self):
        buy = "buybacks 对到的行“Shares acquired by ESOP trust”行名不符合（…）"
        rnd = "rnd 对到的行“Selling and marketing expenses”行名不符合（…）"
        self.assertEqual(P._droppable([buy]), {"buybacks"})
        self.assertEqual(P._droppable([buy, rnd]), set())          # 研发对错了：整份不通过
        self.assertEqual(P._droppable([buy, "资产负债表：资产 ≠ 负债 + 权益（期末）"]), set())

    def test_liabilities_in_brackets(self):
        st = _st([("TOTAL ASSETS", "62,869", "61,118"), ("Total current liabilities", "(22,429)", "(21,391)"),
                  ("TOTAL LIABILITIES", "(45,447)", "(45,162)"), ("TOTAL EQUITY", "17,422", "15,956")])
        vals = {"cur": {"total_assets": 62869.0, "total_current_liabilities": -22429.0, "total_liabilities": -45447.0, "total_equity": 17422.0},
                "prior": {"total_assets": 61118.0, "total_current_liabilities": -21391.0, "total_liabilities": -45162.0, "total_equity": 15956.0}}
        m = {"total_assets": [0], "total_current_liabilities": [1], "total_liabilities": [2], "total_equity": [3]}
        self.assertFalse([p for p in P.check_balance(st, m, vals, 1.0, "ifrs") if "负债" in p])
        self.assertEqual(vals["cur"]["total_liabilities"], 45447.0)

    def test_eps_restated_for_share_count_only(self):
        base = {"income": {"net_income_parent": 100.0, "eps_diluted": 1.27}}
        same = {"income": {"net_income_parent": 100.0, "eps_diluted": 0.85}}
        diff = {"income": {"net_income_parent": 90.0, "eps_diluted": 0.85}}
        def recs(later):
            return {"a": {"doc": "a", "status": "ok", "published": "2023-04-20", "title": "2023年一季度报告", "fiscal_year": 2023, "months": 3,
                          "period_end": "2023-03-31", "values": {"income": {"cur": base["income"], "prior": {}}}, "step": {"income": 1e-6}},
                    "b": {"doc": "b", "status": "ok", "published": "2024-04-20", "title": "2024年一季度报告", "fiscal_year": 2024, "months": 3,
                          "period_end": "2024-03-31", "values": {"income": {"cur": {}, "prior": later["income"]}}, "step": {"income": 1e-6}}}
        probs, notes, _ = P.consistency(recs(same), 12)
        self.assertEqual(probs, [])
        self.assertTrue(any("送转股" in n for n in notes))
        probs, _, _ = P.consistency(recs(diff), 12)
        self.assertTrue(probs)
        r = recs(diff)
        r["a"]["title"] = "2023年一季度报告(更正后)"
        probs, notes, _ = P.consistency(r, 12)
        self.assertEqual(probs, [])
        self.assertTrue(any("更正" in n for n in notes))


class TestRegistry(unittest.TestCase):
    def test_batch1_cn(self):
        reg = RG.load(ROOT)
        self.assertEqual(RG.problems(reg), [])
        from agent import adapters
        self.assertIs(adapters.get("hkex"), hkex)
        self.assertIs(adapters.get("cninfo"), cninfo)
        for cid in ("innovent", "akeso", "wuxibio", "xtalpi"):
            self.assertTrue(hkex.hk_listing(RG.get(reg, cid)).get("hkex_stock_id"), cid)
        for cid in ("hengrui", "mindray", "wuxiapptec"):
            self.assertTrue(cninfo.a_listing(RG.get(reg, cid)), cid)


if __name__ == "__main__":
    unittest.main()
