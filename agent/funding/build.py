"""资金层指标（不联网）：raw/<id>.json + 财务看板报表 → out/funding.json。

口径（每个数都写明从哪来、怎么算；见 METRICS）
- 可用资金 = 现金及等价物 + 短期投资 + 长期有价证券（不含受限现金）；最新定期报告写明报表日后已到账的融资另外加上（原话随数输出）。
  港股 / A 股只有现金和短期投资（看板没有长期投资这一项）。
- 消耗 = 经营活动现金净流出（经营现金流为负的部分）。两种：近一季（美股单季；港股 / A 股最近半年 ÷ 2）和近四季平均。
- 现金跑道（月）= 可用资金 ÷ 月消耗；跑道终点 = 报表日 + 跑道。经营现金流为正时不算跑道，记“经营现金流为正”。
- 公司指引：10-Q / 10-K 里“现金足够支撑到……”的原话，按原话换成时间窗（into 2028 → 2028 年内；into the second half of 2027 → 2027 下半年）。
- 净现金 = 可用资金 − 有息债务（含可转债；不含出售未来特许权的负债）。
- 融资：近四季股权融资所得（增发、ATM、私募、认股权证）、债务融资所得；申报清单里的发行文件（424B）、储架登记（S-3 等）、8-K 事项。
- 稀释：期末股本比一年前多百分之几。
- 市值 = 腾讯行情总市值（美股另用现价 × 封面股数核对）。企业价值 = 市值 + 债务 − 可用资金（按欧洲央行参考汇率换成报表币种）。
- 经营现金流单季：看板报表构建器的为主，缺的季度按 SEC 原始申报（年初至今累计相减）补。
运行：python -m agent.funding.build
"""
import csv
import datetime as dt
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(HERE, "raw")
OUT = os.path.join(HERE, "out")

METRICS = [
    {"key": "liquidity", "name": "可用资金", "how": "现金及等价物 + 短期投资 + 长期有价证券，不含受限现金；最新 10-Q / 10-K 写明报表日后已到账的融资另加（显示原话）；港股 / A 股只有现金和短期投资",
     "src": "美股：10-Q / 10-K 资产负债表（SEC XBRL）；港股 / A 股：财务看板里已核对的中报、年报"},
    {"key": "burn", "name": "月消耗", "how": "经营活动现金净流出 ÷ 月数。近一季：美股最近一个季度；港股 / A 股最近一个半年。近四季：最近四个季度（或最近两个半年）",
     "src": "现金流量表（年初至今累计，单季 = 相邻两期相减；看板构建器缺的季度按 SEC 原始申报补）"},
    {"key": "runway", "name": "现金跑道", "how": "可用资金 ÷ 月消耗；终点 = 报表日 + 跑道。按近一季和近四季各算一个，经营现金流为正时不算",
     "src": "上面两项"},
    {"key": "guidance", "name": "公司指引", "how": "定期报告里“现金足够支撑到……”的原话，换成时间窗；原话优先于我们算的跑道",
     "src": "最近一份 10-Q / 10-K 正文"},
    {"key": "net_cash", "name": "净现金", "how": "可用资金 − 有息债务（含可转债、定期贷款；不含出售未来特许权的负债）", "src": "资产负债表"},
    {"key": "financing", "name": "近四季融资", "how": "股权融资所得（增发、按市价增发、私募、认股权证）和债务融资所得，取自现金流量表的融资活动。"
     "标准科目取不到、融资活动现金流又对不上时，到申报正文里找公司自定义科目或按维度分项的数（补上的不超过对不上的部分）；"
     "员工期权行权、股权激励计划的所得不算融资",
     "src": "现金流量表；发行文件（424B）、储架登记（S-3 等）的日期取自 SEC 申报清单"},
    {"key": "dilution", "name": "一年稀释", "how": "期末股本 ÷ 一年前期末股本 − 1", "src": "资产负债表股本或封面股数"},
    {"key": "mcap", "name": "市值", "how": "行情里的总市值（美股存托凭证已按 ADS 折算）；美股再用现价 × 10-Q / 10-K 封面流通股数核对", "src": "腾讯行情（免费第三方，C 级）"},
    {"key": "ev", "name": "企业价值", "how": "市值 + 有息债务 − 可用资金，换成报表币种；为负 = 市值低于账上净现金", "src": "上面几项，汇率取欧洲央行参考汇率"},
    {"key": "cash_to_mcap", "name": "现金 / 市值", "how": "可用资金 ÷ 市值（同一币种）", "src": "上面几项"},
]

FORM_KIND = [
    (("424B4", "424B5", "424B7", "424B1", "424B2"), "发行", "发行招股书补充（增发、按市价增发或债券）"),
    (("S-3", "S-3ASR", "F-3", "F-3ASR", "S-1", "F-1"), "储架登记", "发行登记（储架或首次）"),
    (("25", "25-NSE", "15-12B", "15-12G"), "退市", "退市或注销登记"),
    (("SC TO-T", "DEFM14A"), "收购", "收购要约或并购表决"),
]
ITEMS = {"1.01": "重大协议", "2.03": "新增债务", "3.02": "非公开发行股份", "2.05": "裁员 / 重组", "2.06": "资产减值",
         "1.03": "破产", "3.01": "上市地位警告", "5.02": "高管变动", "8.01": "其他事项", "7.01": "公开披露", "2.02": "业绩"}
KEEP_ITEMS = ("1.01", "2.03", "3.02", "2.05", "2.06", "1.03", "3.01")

MONTHS = {"first": (1, 3), "second": (4, 6), "third": (7, 9), "fourth": (10, 12)}
HALVES = {"first": (1, 6), "second": (7, 12)}


# ---------------- 工具 ----------------
def _f(x):
    if x in (None, ""):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _date(s):
    return dt.date.fromisoformat(s[:10])


def add_months(d, m):
    days = int(round(m * 30.4375))
    return d + dt.timedelta(days=days)


def _month_end(y, m):
    return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def r1(x, n=1):
    return None if x is None else round(x, n)


# ---------------- 指引原话 → 时间窗 ----------------
MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
GUIDE_RX = [
    (re.compile(r"\b(into|through|until)\s+(at\s+least\s+)?(January|February|March|April|May|June|July|August|September|October|"
                r"November|December)\s+(\d{1,2},\s+)?(20\d\d)", re.I), "md"),
    (re.compile(r"\b(into|through|until|to)\s+(the\s+)?(first|second|third|fourth)\s+quarter\s+of\s+(20\d\d)", re.I), "q"),
    (re.compile(r"\b(into|through|until|to)\s+(the\s+)?(first|second)\s+half\s+of\s+(20\d\d)", re.I), "h"),
    (re.compile(r"\b(into|through|until|to)\s+(the\s+)?(end\s+of\s+)?(20\d\d)\b", re.I), "y"),
    (re.compile(r"\b(into|through)\s+(Q[1-4])\s+(20\d\d)", re.I), "qq"),
    (re.compile(r"(next\s+(twelve|12)\s+months|at\s+least\s+(the\s+next\s+)?(twelve|12)\s+months)", re.I), "12m"),
]


def parse_guidance(sentence, filed):
    """原话 → {"s","e","label"}。into 2028 = 2028 年内；through 2028 = 到 2028 年底；at least the next 12 months = 申报日后 12 个月。"""
    for rx, kind in GUIDE_RX:
        m = rx.search(sentence)
        if not m:
            continue
        if kind == "md":
            y, mo = int(m.group(5)), MONTH_NAMES.index(m.group(3).lower()) + 1
            day = int(m.group(4).strip(" ,")) if m.group(4) else _month_end(y, mo).day
            e = dt.date(y, mo, day)
            s = e if m.group(1).lower() != "into" else dt.date(y, mo, 1)
            lab = "到 %s" % e.isoformat() if m.group(1).lower() != "into" else "%d 年 %d 月内" % (y, mo)
        elif kind == "q":
            y, (a, b) = int(m.group(4)), MONTHS[m.group(3).lower()]
            s, e, lab = dt.date(y, a, 1), _month_end(y, b), "%d 年第%s季度" % (y, "一二三四"[(a - 1) // 3])
        elif kind == "qq":
            y, q = int(m.group(3)), int(m.group(2)[1])
            s, e, lab = dt.date(y, 3 * q - 2, 1), _month_end(y, 3 * q), "%d 年第%s季度" % (y, "一二三四"[q - 1])
        elif kind == "h":
            y, (a, b) = int(m.group(4)), HALVES[m.group(3).lower()]
            s, e, lab = dt.date(y, a, 1), _month_end(y, b), "%d 年%s半年" % (y, "上" if a == 1 else "下")
        elif kind == "y":
            y = int(m.group(4))
            if m.group(1).lower() in ("through", "until") or m.group(3):
                s, e, lab = dt.date(y, 12, 1), dt.date(y, 12, 31), "到 %d 年底" % y
            else:
                s, e, lab = dt.date(y, 1, 1), dt.date(y, 12, 31), "%d 年内" % y
        else:
            d = _date(filed)
            s = e = add_months(d, 12)
            lab = "申报后至少 12 个月（只是会计上的持续经营下限）"
        return {"s": s.isoformat(), "e": e.isoformat(), "label": lab, "kind": kind}
    return None


def doubt_flag(sentences):
    """“持续经营存疑”：原话明确说“这些情况引起 / 存在重大疑虑”才标；“评估是否存在”的套话、否定句、“已消除”都不算。"""
    hits = []
    for s in sentences or []:
        low = s.lower()
        if re.search(r"\b(no|not)\b[^.]{0,40}substantial\s+doubt|alleviat|whether\s+there\s+(are|is)|evaluat|assess", low):
            continue
        if re.search(r"(conditions|factors|events|these|this)[^.]{0,60}raise[sd]?\s+substantial\s+doubt|there\s+is\s+substantial\s+doubt|"
                     r"substantial\s+doubt\s+exists|has\s+raised\s+substantial\s+doubt", low):
            hits.append(s)
    return hits


# 页面上不出现 XBRL 科目名：资金层另找的债务、短期投资科目按这里的中文名写进说明
TAG_ZH = {
    "LongTermDebt": "长期债务", "LongTermDebtCurrent": "一年内到期的长期债务", "LongTermDebtNoncurrent": "长期债务（非流动部分）",
    "SecuredDebtCurrent": "一年内到期的有担保借款", "SecuredLongTermDebt": "有担保长期借款",
    "ConvertibleNotesPayableCurrent": "一年内到期的可转换票据", "ConvertibleNotesPayable": "可转换票据",
    "ConvertibleLongTermNotesPayable": "长期可转换票据", "ConvertibleDebtCurrent": "一年内到期的可转债", "ConvertibleDebtNoncurrent": "可转债（非流动部分）",
    "DebtCurrent": "短期债务", "NotesPayableCurrent": "一年内到期的应付票据", "NotesPayable": "应付票据",
    "LongTermNotesPayableCurrent": "一年内到期的长期票据", "LongTermNotesPayable": "长期票据", "ShortTermBorrowings": "短期借款",
    "DebtSecuritiesCurrent": "流动债务证券", "AvailableForSaleSecuritiesDebtSecuritiesCurrent": "可供出售债务证券（流动）",
    "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent": "可供出售债务证券（流动）",
    "AvailableForSaleSecuritiesCurrent": "可供出售证券（流动）", "HeldToMaturitySecuritiesCurrent": "持有至到期证券（流动）",
    "DebtSecuritiesHeldToMaturityExcludingAccruedInterestAfterAllowanceForCreditLossCurrent": "持有至到期债务证券（流动）",
    "MarketableSecuritiesCurrent": "有价证券（流动）", "ShortTermInvestments": "短期投资", "OtherShortTermInvestments": "其他短期投资",
    "AvailableForSaleSecurities": "可供出售证券", "MarketableSecurities": "有价证券",
}


def tag_zh(tag):
    """XBRL 科目 → 中文名；没收录的写“其他科目”，不把英文科目名给读者看（单元测试核对 collect 里的科目都收录了）。"""
    return TAG_ZH.get(tag or "", "其他科目")


# ---------------- 一家公司：美股（SEC） ----------------
def _quarters_cfo(cashflow, financing=None, dash_rows=None):
    """单季经营现金流：先用看板报表构建器的；构建器缺的季度（常见于它停在较早年份），用资金层按原始申报相减的补上。
    财务看板 data/<公司>/cashflow.csv 里有的单季优先用它，和现金流量卡是同一个数（Alnylam 2026 年 10-Q 重述了 2025 年各季，
    companyfacts 拼的是原报数；2026Q1、Q2 还拼不出单季，以前资金图少两根柱子，近四季也不是连着的四季）。"""
    q = {r["period_end"]: dict(r) for r in cashflow if str(r.get("months")) == "3" and _f(r.get("cfo")) is not None}
    for f in financing or []:
        if f.get("fp") in ("Q1", "Q2", "Q3", "Q4") and _f(f.get("cfo")) is not None and f["end"] not in q:
            q[f["end"]] = {"period_end": f["end"], "cfo": f["cfo"], "months": 3, "fiscal_year": f.get("fy"), "fiscal_period": f["fp"],
                           "source": "资金层：SEC 原始申报 %s" % " − ".join(f.get("accn") or [])}
    first = min(q) if q else ""
    for r in dash_rows or []:
        if str(r.get("months")) == "3" and _f(r.get("cfo")) is not None and r.get("period_end", "") >= first:
            q[r["period_end"]] = {"period_end": r["period_end"], "cfo": r["cfo"], "months": 3, "fiscal_year": r.get("fiscal_year"),
                                  "fiscal_period": r.get("fiscal_period"), "source": "财务看板：%s" % (r.get("source") or "")}
    return [q[k] for k in sorted(q)]


def _debt_of(r):
    d = _f(r.get("total_debt"))
    return d if d is not None else _f(r.get("debt_alt"))


def yi_text(m):
    """百万 → 亿的文字，和页面同一个取位规则：不到 10 亿两位小数，其余一位。"""
    v = m / 100
    return "{:,.2f}".format(v) if abs(v) < 10 else "{:,.1f}".format(v)


def debt_now(bal):
    """最新一期的有息负债（百万）和说明。标准科目、备选科目都取不到时：一年内有过债务的写 None（页面“—”），
    说明上一期的数，请看原文（Ionis 2026 年长期可转债记在没收的科目里，以前被当成 0）；一年内都没有债务科目的算 0。"""
    b = bal[-1]
    d = _debt_of(b)
    if d is not None:
        note = None
        if _f(b.get("total_debt")) is None and d:
            note = "债务取自%s" % "、".join(tag_zh(t) for t in b.get("debt_alt_tags") or [])
        return d, note
    end = _date(b["period_end"])
    for r in reversed(bal[:-1]):
        if (end - _date(r["period_end"])).days > 400:
            break
        p = _debt_of(r)
        if p:
            return None, "这一期申报里没找到债务科目（%s 有息负债 %s 亿），看原文" % (r["period_end"], yi_text(p))
    return 0.0, None


def sec_metrics(sec, dash=None):
    bal = sorted([r for r in sec.get("balance") or [] if r.get("period_end")], key=lambda r: r["period_end"])
    if not bal:
        return None
    b = bal[-1]
    cash, sti, lti = _f(b.get("cash")), _f(b.get("short_term_investments")), _f(b.get("lti"))
    cs = _f(b.get("cash_and_sti"))
    base = cs if cs is not None else (cash or 0) + (sti or 0)
    sti_note = None
    if sti is None and _f(b.get("sti_alt")):       # 看板的短期投资科目没取到：用资金层另找的科目（同一份申报）
        sti = _f(b["sti_alt"])
        base = (cash or 0) + sti
        sti_note = "短期投资取自%s" % tag_zh(b.get("sti_alt_tag"))
    liq = base + (lti or 0)
    dash_cf = read_csv(os.path.join(ROOT, "data", dash, "cashflow.csv")) if dash and os.path.exists(os.path.join(ROOT, "data", dash, "cashflow.csv")) else []
    q = _quarters_cfo(sec.get("cashflow") or [], sec.get("financing") or [], dash_cf)
    last = q[-1] if q else None
    last4 = q[-4:] if len(q) >= 4 else []
    burn_q = -_f(last["cfo"]) / 3 if last and _f(last["cfo"]) < 0 else (0.0 if last else None)
    cfo4 = sum(_f(r["cfo"]) for r in last4) if last4 else None
    burn_4q = -cfo4 / 12 if cfo4 is not None and cfo4 < 0 else (0.0 if cfo4 is not None else None)
    fin, bad_eq = [], []
    for r in sorted(sec.get("financing") or [], key=lambda r: r["end"]):
        eq, cff = _f(r.get("equity_in")), _f(r.get("cff"))
        if eq is not None and cff is not None and cff > 0 and eq > cff + 100:
            # 净流入的季度里，股权融资所得比整个融资活动现金流还多一亿以上：可能科目标错了单位或期间（Praxis 2026Q1：24 亿 vs 6.1 亿），
            # 也可能同时还了债。数照用，只提示看原文（大药企回购、分红时融资现金流为负，不在这条里）
            bad_eq.append("%s %s：股权融资 %.0f、融资活动现金流 %.0f" % (r.get("fy"), r.get("fp"), eq, cff))
        fin.append(r)
    fin4 = fin[-4:]
    # 有一季的股权融资认不出时不给近四季合计（页面显示“—”，另有提示），免得看起来像没融资
    eq4 = sum(r.get("equity_in") or 0 for r in fin4) if fin4 and all(r.get("equity_in") is not None for r in fin4) else None
    debt4 = sum(r.get("debt_in") or 0 for r in fin4) if fin4 else None
    eq_unknown = [("%s %s" % (r.get("fy"), r.get("fp"))) for r in fin4 if r.get("equity_in") is None]
    eq_proxy = [("%s %s" % (r.get("fy"), r.get("fp"))) for r in fin4 if r.get("equity_proxy")]
    # 还在消耗现金的公司：近四季融资活动现金流净额比认出的股权 + 借款所得还多一截，多出来的是用别的科目（多半是公司自定义科目，
    # companyfacts 里没有）申报的增发或借款。自给的大公司不提示（发债、商业票据多，这一项不是看点）
    cff4 = sum(_f(r.get("cff")) or 0 for r in fin4) if fin4 and all(r.get("cff") is not None for r in fin4) else None
    eq_missing = None
    emp4 = sum(r.get("employee_in") or 0 for r in fin4) if fin4 else 0.0
    if cff4 is not None and not eq_unknown and cfo4 is not None and cfo4 < 0:
        gap = cff4 - (eq4 or 0) - (debt4 or 0) - emp4        # 员工期权行权等不是融资，先扣掉
        if gap > max(50.0, 0.1 * (liq or 0)):
            eq_missing = ("近四季融资活动现金流净额 %.0f 百万，比认出的股权融资 %.0f + 借款 %.0f%s 多 %.0f：有融资流入没认出"
                          "（增发或借款用了别的科目），近四季股权融资可能偏少，看原文" % (
                              cff4, eq4 or 0, debt4 or 0, " + 员工行权 %.0f" % emp4 if emp4 else "", gap))
    rnd4 = sum(r.get("rnd") or 0 for r in fin4) if len(fin4) == 4 and all(r.get("rnd") is not None for r in fin4) else None
    inc = [r for r in sec.get("income") or [] if str(r.get("months")) == "3"]
    inc = sorted(inc, key=lambda r: r["period_end"])[-4:]
    rev4 = sum(_f(r.get("revenue")) or 0 for r in inc) if len(inc) == 4 and inc[-1]["period_end"] == b["period_end"] else None
    # 经营现金流比资产负债表旧一个季度以上：消耗是旧的，跑道不可信
    cfo_stale = bool(last) and (_date(b["period_end"]) - _date(last["period_end"])).days > 100
    # 稀释：资产负债表股本，取一年前（± 45 天）的一期
    sh_now, sh_then = _f(b.get("shares_m")), None
    d0 = _date(b["period_end"])
    for r in bal:
        if r.get("shares_m") and abs((_date(r["period_end"]) - (d0 - dt.timedelta(days=365))).days) <= 45:
            sh_then = _f(r["shares_m"])
    cover = sec.get("cover_shares") or {}
    if sh_now is None and cover.get("shares_m"):
        sh_now = cover["shares_m"]
    series = []
    fin_by_end = {r["end"]: r for r in fin}
    dash_dir = os.path.join(ROOT, "data", dash) if dash else None
    dash_bal = read_csv(os.path.join(dash_dir, "balance.csv")) if dash_dir and os.path.exists(os.path.join(dash_dir, "balance.csv")) else []
    for r in q[-12:]:
        # companyfacts 缺这一期的资产负债表时，用财务看板的（同一份申报，口径一样）
        bb = next((x for x in bal if x["period_end"] == r["period_end"]), None) or next((x for x in dash_bal if x.get("period_end") == r["period_end"]), None)
        f = fin_by_end.get(r["period_end"], {})
        l = None
        if bb:
            c2 = _f(bb.get("cash_and_sti"))
            l = (c2 if c2 is not None else (_f(bb.get("cash")) or 0) + (_f(bb.get("short_term_investments")) or 0)) + (_f(bb.get("lti")) or 0)
            if _f(bb.get("short_term_investments")) is None and _f(bb.get("sti_alt")):
                l += _f(bb["sti_alt"])
        # 这一期末的有息负债：和最新一期同一个取法（debt_now 只看到这一期为止的报表）；用了看板报表的期取看板的有息负债
        idx = next((i for i, x in enumerate(bal) if x["period_end"] == r["period_end"]), None)
        dd = debt_now(bal[:idx + 1])[0] if idx is not None else (_f(bb.get("total_debt")) if bb else None)
        series.append({"end": r["period_end"], "fp": "%s%s" % (r["fiscal_year"], r["fiscal_period"]), "cfo": r1(_f(r["cfo"])),
                       "liq": r1(l), "debt": r1(dd), "equity_in": r1(f.get("equity_in")), "debt_in": r1(f.get("debt_in")), "rnd": r1(f.get("rnd"))})
    debt, debt_note = debt_now(bal)
    return {
        "asof": b["period_end"], "source": b.get("source"), "currency": sec.get("currency", "USD"),
        "cash": r1(cash), "sti": r1(sti), "sti_note": sti_note, "lti": r1(lti), "lti_tag": b.get("lti_tag"), "liquidity": r1(liq),
        "debt": r1(debt), "debt_note": debt_note,
        "burn_q": r1(burn_q), "burn_4q": r1(burn_4q),
        "burn_q_period": last["period_end"] if last else None, "cfo_4q": r1(cfo4),
        "equity_in_4q": r1(eq4), "debt_in_4q": r1(debt4), "rnd_4q": r1(rnd4), "revenue_4q": r1(rev4),
        "shares_m": sh_now, "shares_m_1y": sh_then, "cover_shares": cover or None, "series": series,
        "equity_note": ("股权融资所得比融资活动现金流还多，请看原文核对（%s）" % "；".join(bad_eq[-3:])) if bad_eq else None,
        "equity_gaps": ([("%s 的股权融资所得认不出（年初至今的科目前后不一致，或只有累计数），近四季股权融资不给合计" % "、".join(eq_unknown))]
                        if eq_unknown and cfo4 is not None and cfo4 < 0 else []) +
                       ([("%s 的股权融资按融资活动现金流净额计（申报里没有能用的增发所得科目，这几期没有借款）" % "、".join(eq_proxy))] if eq_proxy else []) +
                       ([eq_missing] if eq_missing else []),
        "fin_tags": sec.get("financing_tags") or [], "cfo_stale": cfo_stale, "cfo_last": last["period_end"] if last else None,
    }


def sec_events(sec):
    out = []
    for f in sec.get("filings") or []:
        kind = None
        for forms, k, desc in FORM_KIND:
            if f["form"] in forms:
                kind = (k, desc)
        items = [i.strip() for i in (f.get("items") or "").split(",") if i.strip()]
        if f["form"] == "8-K":
            keep = [i for i in items if i in KEEP_ITEMS]
            if not keep:
                continue
            kind = ("8-K", "；".join("%s %s" % (i, ITEMS.get(i, "")) for i in keep))
        if not kind:
            continue
        out.append({"date": f["date"], "form": f["form"], "type": kind[0], "what": kind[1], "url": f["url"]})
    return sorted(out, key=lambda e: e["date"], reverse=True)


FUND_CTX = re.compile(r"\bfund\w*\b[^.]{0,160}\b(operat\w*|plans?|requirements?|expenditures?|needs|activities|expenses)", re.I)
NOT_RUNWAY = re.compile(r"tax\s+withholding|vesting", re.I)


MONTH_RX = r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s+(20\d\d)"
AFTER_RX = re.compile(r"subsequent(ly)?\s+to|after\s+(the\s+)?(quarter|period|year|balance\s+sheet\s+date)|since\s+(the\s+)?(quarter|period)\s+end", re.I)
# 要说的是“钱已经到账”：收到款项 / 完成交割并拿到募资；只说“签了协议”的不算（例如出售优先审评券，交割前钱还没到）
DONE_RX = re.compile(r"\b(received|raised)\s+(aggregate\s+|total\s+|approximately\s+)?(gross\s+|net\s+)?(cash\s+)?(proceeds|payments?|consideration|funding)\b|"
                     r"proceeds[^.;]{0,40}\b(were|was)\s+received|\b(closed|completed|consummated)\b[^.;]{0,200}\b(gross|net)\s+proceeds", re.I)
IFFY_RX = re.compile(r"\b(expect|anticipat|may\s+receive|would\s+receive|could\s+receive|eligible|potential|up\s+to|upon\s+achievement|milestone|"
                     r"if\s+|in\s+the\s+event|has\s+not|have\s+not|unless|entered\s+into)", re.I)


def parse_post(sentences, bal_date):
    """最新一份定期报告里“报表日之后已经到账”的钱：句子要说“之后”（或写的日期在报表日之后）、要说已到账 / 已完成、
    不能是“可能 / 最多 / 里程碑”这类还没发生的；同一笔钱常被提好几次，只取金额最大的一句，不相加。"""
    best = None
    for s in sentences or []:
        dates = [dt.date(int(y), MONTH_NAMES.index(mo.lower()) + 1, int(d)) for mo, d, y in re.findall(MONTH_RX, s)]
        months = [_month_end(int(y), MONTH_NAMES.index(mo.lower()) + 1) for mo, y in re.findall(MONTH_RX.split(r"\s+(\d{1,2})")[0] + r"\s+(20\d\d)", s)]
        later = [d for d in dates if d > bal_date] + [d for d in months if d > bal_date]
        if not (AFTER_RX.search(s) or later) or not DONE_RX.search(s) or IFFY_RX.search(s):
            continue
        amts = re.findall(r"\$\s?([\d,]+(?:\.\d+)?)\s*(million|billion)", s, re.I)
        if not amts:
            continue
        v = max(float(a.replace(",", "")) * (1000 if u.lower() == "billion" else 1) for a, u in amts)
        if best is None or v > best["amount"]:
            best = {"amount": r1(v), "text": s, "gross": bool(re.search(r"gross", s, re.I)), "date": (max(later).isoformat() if later else None)}
    return best


SIGNED_RX = re.compile(r"\b(entered\s+into|agreed\s+to\s+sell|signed)\b", re.I)


def parse_signed(sentences, bal_date):
    """报表日之后签了、但没说钱已到账的交易（出售优先审评券、授权、融资协议）：只提示，不计入可用资金。"""
    out, seen = [], set()
    for s in sentences or []:
        dates = [dt.date(int(y), MONTH_NAMES.index(mo.lower()) + 1, int(d)) for mo, d, y in re.findall(MONTH_RX, s)]
        months = [_month_end(int(y), MONTH_NAMES.index(mo.lower()) + 1) for mo, y in re.findall(MONTH_RX.split(r"\s+(\d{1,2})")[0] + r"\s+(20\d\d)", s)]
        later = [d for d in dates + months if d > bal_date]
        amts = {a.replace(",", "") for a, _ in re.findall(r"\$\s?([\d,]+(?:\.\d+)?)\s*(million|billion)", s, re.I)}
        if (AFTER_RX.search(s) or later) and SIGNED_RX.search(s) and not DONE_RX.search(s) and amts and not (amts & seen):
            out.append(s)          # 同一笔交易常被提好几次：金额重复的句子跳过
            seen |= amts
    return out[:2]


def sec_texts(sec):
    """公司指引和“持续经营存疑”：只看最新一份定期报告（10-Q / 10-K）。上一份报告有、最新一份没有的存疑，记为历史。"""
    texts = sorted([t for t in sec.get("texts") or [] if not t.get("error")], key=lambda t: t["date"], reverse=True)
    guide, doubt, past = [], [], []
    if not texts:
        return guide, doubt, past
    latest = texts[0]
    for s in latest.get("runway") or []:
        if NOT_RUNWAY.search(s) or not FUND_CTX.search(s):
            continue
        g = parse_guidance(s, latest["date"])
        guide.append({"text": s, "url": latest["url"], "form": latest["form"], "date": latest["date"], "until": g})
    guide.sort(key=lambda g: (g["until"] is None, (g["until"] or {}).get("kind") == "12m"))
    seen, uniq = set(), []
    for g in guide:
        k = (g["until"] or {}).get("label") or g["text"][:80]
        if k not in seen:
            seen.add(k)
            uniq.append(g)
    guide = uniq
    for s in doubt_flag(latest.get("doubt")):
        doubt.append({"text": s, "url": latest["url"], "form": latest["form"], "date": latest["date"]})
    for t in texts[1:]:
        for s in doubt_flag(t.get("doubt"))[:1]:
            past.append({"text": s, "url": t["url"], "form": t["form"], "date": t["date"]})
    return guide[:3], doubt[:2], past[:1]


# ---------------- 一家公司：港股 / A 股（财务看板） ----------------
def dash_debt(bal):
    """看板报表里这一期的有息负债（百万）和说明，取法同 debt_now：这一期没单列、一年内又有过债务的写 None（页面“—”），
    不当成 0（诺华半年报不单列有息负债，以前算成 0，净现金和企业价值都错）；一年内都没有债务的算 0。"""
    b = bal[-1]
    d = _f(b.get("total_debt"))
    if d is not None:
        return d, None
    end = _date(b["period_end"])
    for r in reversed(bal[:-1]):
        if (end - _date(r["period_end"])).days > 400:
            break
        p = _f(r.get("total_debt"))
        if p:
            return None, "这一期报表没有单列有息负债（%s 有息负债 %s 亿），看原文" % (r["period_end"], yi_text(p))
    return 0.0, None


def dash_metrics(dash_id):
    d = os.path.join(ROOT, "data", dash_id)
    bal = sorted(read_csv(os.path.join(d, "balance.csv")), key=lambda r: r["period_end"])
    cf = sorted(read_csv(os.path.join(d, "cashflow.csv")), key=lambda r: r["period_end"])
    if not bal:
        return None
    b = bal[-1]
    cash, sti = _f(b.get("cash")), _f(b.get("short_term_investments"))
    cs = _f(b.get("cash_and_sti"))
    liq = cs if cs is not None else (cash or 0) + (sti or 0)
    # 单期：优先 3 个月，没有就用半年（H1、H2 = FY − H1）
    q = [r for r in cf if r.get("months") == "3" and _f(r.get("cfo")) is not None]
    halves = []
    by_year = {}
    for r in cf:
        by_year.setdefault(r["fiscal_year"], {})[r["fiscal_period"]] = r
    for y in sorted(by_year):
        h1, fy = by_year[y].get("H1"), by_year[y].get("FY")
        if h1 and _f(h1.get("cfo")) is not None:
            halves.append({"period_end": h1["period_end"], "cfo": _f(h1["cfo"]), "label": "%sH1" % y})
            if fy and _f(fy.get("cfo")) is not None:
                halves.append({"period_end": fy["period_end"], "cfo": _f(fy["cfo"]) - _f(h1["cfo"]), "label": "%sH2" % y})
    halves.sort(key=lambda r: r["period_end"])
    use_q = q and q[-1]["period_end"] >= (halves[-1]["period_end"] if halves else "")
    if use_q:
        last = q[-1]
        burn_q = -_f(last["cfo"]) / 3 if _f(last["cfo"]) < 0 else 0.0
        last4 = q[-4:] if len(q) >= 4 else []
        cfo4 = sum(_f(r["cfo"]) for r in last4) if last4 else None
        per = last["period_end"]
    elif halves:
        last = halves[-1]
        burn_q = -last["cfo"] / 6 if last["cfo"] < 0 else 0.0
        cfo4 = halves[-1]["cfo"] + halves[-2]["cfo"] if len(halves) >= 2 else None
        per = last["period_end"]
    else:
        burn_q, cfo4, per = None, None, None
    burn_4q = (-cfo4 / 12 if cfo4 < 0 else 0.0) if cfo4 is not None else None
    series = []
    pts = q[-12:] if use_q else halves[-8:]
    for r in pts:
        bb = next((x for x in bal if x["period_end"] == r["period_end"]), None)
        l = None
        if bb:
            c2 = _f(bb.get("cash_and_sti"))
            l = c2 if c2 is not None else (_f(bb.get("cash")) or 0) + (_f(bb.get("short_term_investments")) or 0)
        idx = next((i for i, x in enumerate(bal) if x["period_end"] == r["period_end"]), None)
        series.append({"end": r["period_end"], "fp": r.get("label") or "%s%s" % (r.get("fiscal_year"), r.get("fiscal_period")),
                       "cfo": r1(_f(r["cfo"])), "liq": r1(l), "debt": r1(dash_debt(bal[:idx + 1])[0]) if idx is not None else None,
                       "equity_in": None, "debt_in": None, "rnd": None})
    inc = read_csv(os.path.join(d, "income.csv"))
    fy = sorted([r for r in inc if r.get("fiscal_period") == "FY"], key=lambda r: r["period_end"])
    rev = _f(fy[-1].get("revenue")) if fy else None
    return {"asof": b["period_end"], "source": b.get("source"), "currency": b.get("currency") or "CNY",
            "cash": r1(cash), "sti": r1(sti), "lti": None, "liquidity": r1(liq), "debt": r1(dash_debt(bal)[0]), "debt_note": dash_debt(bal)[1],
            "burn_q": r1(burn_q), "burn_4q": r1(burn_4q), "burn_q_period": per, "cfo_4q": r1(cfo4),
            "equity_in_4q": None, "debt_in_4q": None, "rnd_4q": None, "revenue_4q": r1(rev), "revenue_is_fy": True,
            "shares_m": None, "shares_m_1y": None, "series": series, "half_yearly": not use_q}


# ---------------- 行情 ----------------
STALE_DAYS = 14          # 日线最后一天比报价日期早这么多天：停牌或已退市（长假最多休市 9 天左右）


def stale_flag(mk):
    st = (mk or {}).get("stale")
    if not st:
        return []
    if st.get("quote") is not None:
        return ["行情停在 %s（之后没有成交，可能已退市或被收购）；现在的报价 %s 和最后收盘价对不上，不算市值" % (st["last_trade"], st["quote"])]
    return ["停牌或停止交易：最后成交 %s，价格和市值按那天的收盘价" % st["last_trade"]]


def market(price, fx, m, co):
    out = {"source": price.get("source"), "symbol": price.get("symbol")}
    if price.get("error"):
        out["error"] = price["error"]
    hist = price.get("history") or []
    if hist:
        out["price"], out["price_date"] = hist[-1][1], hist[-1][0]
        yago = (_date(hist[-1][0]) - dt.timedelta(days=365)).isoformat()
        old = [h for h in hist if h[0] <= yago]
        if old:
            out["chg_1y"] = r1((hist[-1][1] / old[-1][1] - 1) * 100)
        wk, seen = [], set()
        for d, c in hist:
            k = _date(d).isocalendar()[:2]
            if k in seen:
                wk[-1] = [d, c]
            else:
                seen.add(k)
                wk.append([d, c])
        out["weekly"] = wk[-110:]
    qf = price.get("quote_fields")
    us = (co.get("quote") or "").endswith(".us")
    quote_ccy = co.get("quote_ccy") or ("USD" if us else ("HKD" if co["market"] == "hk" else "CNY"))
    out["ccy"] = quote_ccy
    mcap = None
    if qf and len(qf) > 30 and _f(qf[3]):
        out["price"] = _f(qf[3])
        t = qf[30] or ""
        out["price_date"] = "%s-%s-%s" % (t[:4], t[4:6], t[6:8]) if re.match(r"^\d{8}", t) else t[:10].replace("/", "-")
    # 腾讯行情第 45 项：总市值，单位亿（A 股亿元、港股亿港元、美股亿美元；美股存托凭证已按 ADS 折算）→ 百万
    if qf and len(qf) > 45 and _f(qf[45]):
        mcap = _f(qf[45]) * 100.0
        out["mcap_how"] = "行情总市值"
    # 日线停在两周以前：停牌或已退市。停牌股的报价照样带当天日期（微创医疗 2026-09-01 起停牌），价格和日期改用最后一个交易日；
    # 报价和最后收盘价差 5% 以上（Arcellx 被收购退市后，代码上的报价是 0.069）说明报价不是这家公司的，不算市值
    if hist and out.get("price_date") and (_date(out["price_date"]) - _date(hist[-1][0])).days > STALE_DAYS:
        quote = out.get("price")
        out["stale"] = {"last_trade": hist[-1][0], "quote_date": out["price_date"]}
        out["price"], out["price_date"] = hist[-1][1], hist[-1][0]
        if quote and hist[-1][1] and abs(quote / hist[-1][1] - 1) > 0.05:
            out["stale"]["quote"] = quote
            mcap = None
            out.pop("mcap_how", None)
            us = False                 # 也不用封面股数核
    if us and out.get("price") is not None:
        # 美股再用“现价 × 10-Q / 10-K 封面流通股数”核一遍；封面超过一年的不用；存托凭证封面是普通股数，比不上，不核
        cover = (m or {}).get("cover_shares") or {}
        fresh = cover.get("date") and (dt.date.today() - _date(cover["date"])).days <= 370
        if fresh and cover.get("shares_m"):
            alt = out["price"] * cover["shares_m"]
            if mcap is None:
                mcap, out["mcap_how"] = alt, "现价 × 封面流通股数（%s）" % cover["date"]
            elif not co.get("ads_ratio"):
                gap = abs(alt / mcap - 1) * 100
                out["mcap_check"] = {"alt": r1(alt), "gap_pct": r1(gap), "cover_date": cover["date"]}
    if mcap is not None:
        out["mcap"] = r1(mcap)
        rate = to_report_ccy(quote_ccy, (m or {}).get("currency") or quote_ccy, fx)
        if rate is not None and m:
            mc = mcap * rate
            out["mcap_rc"] = r1(mc)
            if rate != 1.0:            # 页面上市值和企业价值都按报表币种写，副行注明换算前的数、汇率和日期
                out["fx_rate"] = round(rate, 6)
                out["fx_date"] = ((fx or {}).get("per_usd") or {}).get("date") or next((v.get("date") for k, v in (fx or {}).items() if k != "per_usd" and isinstance(v, dict)), None)
            # 债务不知道（这一期科目对不上）时企业价值也不算，不按 0 算
            out["ev"] = r1(mc + m["debt"] - (m.get("liquidity") or 0)) if m.get("debt") is not None else None
            if m.get("liquidity") is not None and mc:
                out["cash_to_mcap"] = r1(m["liquidity"] / mc * 100)
            if m.get("revenue_4q"):
                out["ev_to_rev"] = r1(out["ev"] / m["revenue_4q"], 2) if out["ev"] is not None and m["revenue_4q"] > 0 else None
    return out


def to_report_ccy(src, dst, fx):
    if src == dst:
        return 1.0
    per = ((fx or {}).get("per_usd") or {}).get("rates") or {}
    if per.get(src) and per.get(dst):           # 欧洲央行的所有币种：src → 美元 → dst
        return per[dst] / per[src]
    r = {k: (v or {}).get("rate") for k, v in (fx or {}).items() if k != "per_usd"}
    usdcny, usdhkd = r.get("usdcny"), r.get("usdhkd")
    table = {("HKD", "CNY"): usdcny / usdhkd if usdcny and usdhkd else None,
             ("HKD", "USD"): 1 / usdhkd if usdhkd else None,
             ("USD", "CNY"): usdcny, ("CNY", "USD"): 1 / usdcny if usdcny else None,
             ("CNY", "HKD"): usdhkd / usdcny if usdcny and usdhkd else None, ("USD", "HKD"): usdhkd}
    return table.get((src, dst))


# ---------------- 组装 ----------------
def runway(m, today):
    out = {}
    if not m or m.get("liquidity") is None:
        return out
    asof = _date(m["asof"])
    for k in ("q", "4q"):
        burn = m.get("burn_" + k)
        if burn is None:
            continue
        if burn <= 0:
            out[k] = {"months": None, "self_funded": True}
            continue
        months = m["liquidity"] / burn
        end = add_months(asof, months)
        out[k] = {"months": r1(months), "end": end.isoformat(), "left": r1((end - today).days / 30.4375)}
    return out


TIGHT_MONTHS, WATCH_MONTHS = 12, 24     # 分级的两个门槛（页面上的说明文字从输出里读，不写死）


def risk(m, rw, doubt, guide, today, half=False):
    """标签：紧 / 留意 / 宽 / 自给（规则见 RISK_RULES，页面上原样显示）。按近四季平均分档；公司指引更长时取指引；
    近一季比近四季明显快（跑道短三成以上）另加提醒。"""
    if doubt:
        return "紧", "定期报告里有“持续经营存疑”的原话"
    if not rw:
        return None, "没有数"
    q, f = rw.get("q") or {}, rw.get("4q") or {}
    base = f if f else q
    one, four = ("近半年", "近两个半年") if half else ("近一季", "近四季")
    if base.get("self_funded") and (q.get("self_funded") or not q):
        return "自给", "%s和%s经营现金流都为正" % (one, four)
    left = base.get("left") if base.get("left") is not None else q.get("left")
    how = four + "平均" if f.get("left") is not None else one
    for g in guide or []:
        if g.get("until") and g["until"].get("kind") != "12m":   # “申报后至少 12 个月”只是会计下限，不拿来放宽
            gl = (_date(g["until"]["e"]) - today).days / 30.4375
            if left is None or gl > left:      # 公司指引比我们算的长时取指引（公司知道已签的合作款、计划中的削减）
                left, how = gl, "公司指引"
    if left is None:
        return "自给", four + "经营现金流为正" if f.get("self_funded") else "没有数"
    if left < TIGHT_MONTHS:
        return "紧", "按%s，从今天起不到 %d 个月" % (how, TIGHT_MONTHS)
    if left < WATCH_MONTHS:
        return "留意", "按%s，从今天起 %d–%d 个月" % (how, TIGHT_MONTHS, WATCH_MONTHS)
    return "宽", "按%s，从今天起 %d 个月以上" % (how, WATCH_MONTHS)


def slowdown(rw, half=False):
    """近一季比近四季平均省很多（跑道长一半以上）：可能是一次性收入（里程碑、授权费），也可能真的在收缩。只提示，不改分级。"""
    q, y = ((rw or {}).get("q") or {}), ((rw or {}).get("4q") or {})
    a, b = _per(half)
    if y.get("months") and (q.get("self_funded") or (q.get("months") and q["months"] > y["months"] * 1.5)):
        return "%s消耗明显放缓：按%s算%s，按%s %.0f 个月（分级按%s）" % (
            a, a, "已不烧钱" if q.get("self_funded") else " %.0f 个月" % q["months"], b, y["months"], b)
    return None


def _per(half):
    return ("近半年", "近两个半年") if half else ("近一季", "近四季")


def speedup(rw, half=False):
    q, f = (rw or {}).get("q") or {}, (rw or {}).get("4q") or {}
    a, b = _per(half)
    if q.get("months") and f.get("months") and q["months"] < 0.7 * f["months"]:
        return "%s消耗明显加快：按%s算 %.0f 个月，按%s %.0f 个月" % (a, a, q["months"], b, f["months"])
    if q.get("months") and f.get("self_funded"):
        return "%s转为净流出" % a
    return None


SOURCES = [
    {"name": "SEC XBRL 财务数据（companyfacts）", "gives": "美股公司的现金、投资、债务、经营现金流、融资所得、股数", "freq": "每个交易日", "grade": "A"},
    {"name": "SEC 申报清单与正文（submissions、10-Q / 10-K）", "gives": "融资相关申报（424B、S-3、8-K 1.01 / 2.03 / 3.02）、公司的资金够用到何时、持续经营存疑原话", "freq": "每个交易日", "grade": "A"},
    {"name": "财务看板（本仓库 data/）", "gives": "港股、A 股和 20-F 公司的现金与经营现金流（季报或半年报）", "freq": "随看板更新", "grade": "A"},
    {"name": "腾讯行情（qt.gtimg.cn、web.ifzq.gtimg.cn）", "gives": "现价、总市值、日线收盘价", "freq": "每个交易日", "grade": "C（免费行情，未逐笔核对；美股市值已用封面股数核对）"},
    {"name": "欧洲央行参考汇率", "gives": "美元兑人民币、港元（换算市值到报表币种）", "freq": "每个交易日", "grade": "A"},
]


RISK_RULES_POST = "最新一份 10-Q / 10-K 里写明报表日之后已经到账的融资（增发、合作方入股、借款）计入可用资金，页面显示原话；只写了“预计 / 最多 / 里程碑”的不算"
RISK_RULES = ["按近四季平均消耗算从今天起还能撑多久（只有半年报的公司用最近两个半年）；公司自己的指引更长时取指引",
              "紧：不到 12 个月，或定期报告里有“持续经营存疑”的原话", "留意：12–24 个月", "宽：24 个月以上",
              "自给：经营现金流为正，不消耗现金", "近一季比近四季跑道短三成以上，另标“消耗加快”",
              "近一季比近四季跑道长一半以上，另标“消耗放缓”（可能是一次性收入），分级仍按近四季",
              RISK_RULES_POST,
              "催化剂“公司”页另外标出：三年内登记的这家公司自己的读出 / 审批落在跑道终点之后（红圈）或窗口跨过终点（黄圈）"]


def build(today=None):
    today = today or dt.date.today()
    from .universe import load as load_universe
    uni = load_universe(ROOT)
    fx_path = os.path.join(RAW, "_fx.json")
    fx = json.load(open(fx_path, encoding="utf-8")).get("fx") if os.path.exists(fx_path) else {}
    rows = []
    for co in uni:
        path = os.path.join(RAW, co["id"].replace(".", "_") + ".json")
        raw = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
        sec = raw.get("sec") or {}
        m, events, guide, doubt, doubt_past, note = None, [], [], [], [], None
        if co.get("sec_ticker") and sec.get("kind") == "10-K" and not sec.get("error"):
            m = sec_metrics(sec, co.get("dash"))
            events = sec_events(sec)
            guide, doubt, doubt_past = sec_texts(sec)
            src_kind = "SEC 10-Q / 10-K"
            latest = sorted([t for t in sec.get("texts") or [] if not t.get("error")], key=lambda t: t["date"])
            if m and latest:
                signed = parse_signed(latest[-1].get("post"), _date(m["asof"]))
                if signed:
                    m["signed_after"] = [{"text": x, "url": latest[-1]["url"], "form": latest[-1]["form"]} for x in signed]
                pp = parse_post(latest[-1].get("post"), _date(m["asof"]))
                if pp:
                    pp.update(url=latest[-1]["url"], form=latest[-1]["form"], report_date=latest[-1]["date"])
                    m["post"] = pp
                    m["liquidity_book"] = m["liquidity"]
                    m["liquidity"] = r1(m["liquidity"] + pp["amount"])
        elif co.get("dash"):
            m = dash_metrics(co["dash"])
            events = sec_events(sec) if sec.get("filings") else []
            src_kind = "财务看板（%s）" % ("SEC 20-F" if sec.get("kind") == "20-F" else "SEC 定期报告" if co["market"] == "us"
                                         else "港交所 / 巨潮定期报告")
            note = sec.get("note") or (sec.get("error") if not m else None)
        else:
            src_kind = "待接入"
            note = sec.get("error") or "不在财务看板里，港股 / A 股报表还没接入"
        rw = runway(m, today)
        half = bool(m and m.get("half_yearly"))
        tag, why = risk(m, rw, doubt, guide, today, half)
        if m and m.get("post") and tag:
            why += "（可用资金含报表日后到账的 %s 百万%s，见 %s 原话）" % (m["post"]["amount"], "，毛额" if m["post"]["gross"] else "", m["post"]["form"])
        post_fin = [e for e in events if m and e["date"] > m["asof"] and (e["type"] == "发行" or re.search(r"3\.02|2\.03", e.get("what") or ""))]
        mk = market(raw.get("price") or {}, fx, m, co) if raw.get("price") else {}
        dil = None
        if m and m.get("shares_m") and m.get("shares_m_1y"):
            dil = r1((m["shares_m"] / m["shares_m_1y"] - 1) * 100)
        # 资金自给的公司（礼来、默沙东等 13 家）这类申报多是债券摘牌、被收购子公司注销，和资金状况无关，不提示
        delisted = [e for e in events if e["type"] == "退市"] if tag != "自给" else []
        tender = [e for e in events if e["type"] == "收购"] if tag != "自给" else []
        rows.append({"id": co["id"], "name": co["name"], "en": co.get("en"), "group": co["group"], "market": co["market"], "dash": co.get("dash"),
                     "source_kind": src_kind, "note": note, "metrics": m, "runway": rw, "guidance": guide, "doubt": doubt,
                     "doubt_past": doubt_past,
                     "risk": tag, "risk_why": why, "dilution_1y": dil, "events": events[:40], "market_data": mk,
                     "flags": stale_flag(mk) +
                              (["近 3 年有退市 / 注销登记申报（可能只涉及某一类证券，看原文）"] if delisted else []) +
                              (["近 3 年有收购要约 / 合并相关申报（可能是它收购别人，看原文）"] if tender else []) +
                              ([speedup(rw, half)] if speedup(rw, half) else []) + ([slowdown(rw, half)] if slowdown(rw, half) else []) +
                              (["经营现金流只取到 %s，比资产负债表旧，消耗和跑道仅供参考" % m["cfo_last"]] if m and m.get("cfo_stale") else []) +
                              ([m["equity_note"]] if m and m.get("equity_note") else []) +
                              ((m or {}).get("equity_gaps") or []) +
                              (["一年股本增加 %.1f%%，近四季认出的股权融资只有 %.0f 百万：可能用了认不出的科目，也可能是以股票支付"
                                "（收购、授权、可转债转股），看原文" % (dil, m.get("equity_in_4q") or 0)]
                               if dil is not None and dil > 5 and m and m.get("equity_in_4q") is not None and (m.get("cfo_4q") or 0) < 0
                               and m["equity_in_4q"] < 0.02 * max(m.get("liquidity") or 0, 1) and not m.get("equity_gaps") else []) +
                              (sec.get("financing_notes") or [])[-1:] +
                              (["报表日后签了协议、报告里没说钱已到账（不计入可用资金）：%s" % (x["text"][:220] + ("…" if len(x["text"]) > 220 else "")) for x in (m or {}).get("signed_after") or []]) +
                              (["报表日（%s）之后有融资相关申报（%s），报告里没找到已到账的金额：可用资金可能已经变多，跑道按报表日算可能偏短" % (
                                  m["asof"], "、".join("%s %s" % (e["date"], e["form"]) for e in post_fin[:3]))] if post_fin and m and not m.get("post") else []) +
                              (["SEC 数据有提醒：" + "；".join(sec.get("warnings")[:2])] if sec.get("warnings") else [])})
    doc = {"asof": today.isoformat(), "metrics": METRICS, "risk_rules": RISK_RULES, "sources": SOURCES, "fx": fx,
           "thresholds": {"tight": TIGHT_MONTHS, "watch": WATCH_MONTHS}, "companies": rows}
    os.makedirs(OUT, exist_ok=True)
    text = json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    with open(os.path.join(OUT, "funding.json"), "w", encoding="utf-8") as f:
        f.write(text)
    return doc


if __name__ == "__main__":
    d = build()
    for c in d["companies"]:
        m = c["metrics"] or {}
        print("%-10s %-6s liq=%s burn_q=%s rw=%s risk=%s mcap=%s" % (c["id"], c["source_kind"][:6], m.get("liquidity"), m.get("burn_q"),
              {k: v.get("months") for k, v in (c["runway"] or {}).items()}, c["risk"], (c["market_data"] or {}).get("mcap")))
