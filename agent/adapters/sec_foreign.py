"""外国发行人（向 SEC 申报 20-F 年报、用 6-K 提交中期报告的公司）：companyfacts → 统一格式。

和 10-K/10-Q 公司的不同
- 科目：多数用国际财务报告准则（IFRS）的 ifrs-full 科目（Revenue、ProfitLossBeforeTax、Assets …），个别（例如和黄医药）
  用美国准则 us-gaap。哪个科目体系的数多就用哪个；IFRS 的候选科目见 IFRS_MAPS，美国准则沿用 sec_facts 的候选科目。
- 申报：全年在 20-F 里；中期数只有公司随 6-K 提交了 XBRL 才有（阿斯利康、诺华、赛诺菲、和黄医药交上半年报告，传奇生物
  每个季度都交）。只有新闻稿、没有 XBRL 的季度（葛兰素史克、诺和诺德、BioNTech）这里取不到。
- 节奏（cadence）按申报自动判断：近两年都有一季度数 → 季度（Q1~Q4）；有上半年数 → 半年（H1、H2）；都没有 → 只有全年。
  页面按季度或半年展示；只有全年数的公司数据照样写入，页面要等有了季度或半年数再上线（见 needs_interim）。

规则（都能对回原文）
- 一个期间的数尽量取自同一份申报（营收所在的那份，和 sec_facts 一样）；金额换算成百万，每股收益不变。
- 推算的期间（下半年 = 全年 − 上半年；第二季度 = 上半年 − 一季度（原文没单列时）；第三季度 = 9 个月 − 上半年；
  第四季度 = 全年 − 9 个月；单季现金流 = 年初至今相减）用同一批口径的数：年初至今取最新申报（后来的申报里作为比较数重述过的，
  以重述后为准），全年取这份申报之后的第一份 20-F；还没有这样的 20-F 时，两边都取首次申报的数。
- 原文单列了第二、三季度时，核对 一季度 + 第二季度 = 上半年、上半年 + 第三季度 = 9 个月（营收、归母净利润，四舍五入范围内）。
- 其余核对与 10-K 公司相同：净利润 = 税前利润 − 所得税（差额只能是原文列出的税后项目）、资产 = 负债 + 权益、
  毛利 = 营收 − 营业成本，以及统一格式本身的勾稽（agent/core/schema.py）。
- 金额币种必须是公司清单里写的报告币种（companyfacts 里同一科目偶尔有别的币种，只收报告币种的数）。
"""
import datetime as dt
import os

from . import sec_facts as F

FORMS = ("20-F", "20-F/A", "6-K", "6-K/A")
ANNUAL = ("20-F", "20-F/A")

# 统一字段 -> 候选科目（IFRS，ifrs-full）。字段名和 sec_facts 的一样，那边的取数函数可以直接用
IFRS_MAPS = [
    ("revenue", ["Revenue", "RevenueFromContractsWithCustomers", "RevenueFromSaleOfGoods"]),
    ("cost_of_sales", ["CostOfSales"]),
    ("gross_profit", ["GrossProfit"]),
    ("rnd", ["ResearchAndDevelopmentExpense"]),
    ("sga", ["SellingGeneralAndAdministrativeExpense"]),
    ("acquired_iprd", []),
    ("operating_income", ["ProfitLossFromOperatingActivities"]),
    ("pretax_income", ["ProfitLossBeforeTax"]),
    ("income_tax", ["IncomeTaxExpenseContinuingOperations"]),
    ("net_income", ["ProfitLoss"]),
    ("net_income_parent", ["ProfitLossAttributableToOwnersOfParent"]),
    ("eps_diluted", ["DilutedEarningsLossPerShare", "DilutedEarningsLossPerShareFromContinuingOperations"]),
    ("shares_diluted", ["AdjustedWeightedAverageShares"]),
    # 推算和核对用的辅助科目
    ("selling", ["SellingExpense", "DistributionCosts", "MarketingExpense"]),
    ("ga", ["GeneralAndAdministrativeExpense", "AdministrativeExpense"]),
    ("nonoperating", []),
    ("operating_calc", []),
    ("nci", ["ProfitLossAttributableToNoncontrollingInterests"]),
    ("discontinued", ["ProfitLossFromDiscontinuedOperations"]),
    ("equity_method", []),
    ("liabilities_and_equity", ["EquityAndLiabilities"]),
    ("debt_current", ["CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings", "ShorttermBorrowings", "CurrentBorrowings"]),
    ("debt_noncurrent", ["NoncurrentPortionOfNoncurrentBorrowings", "LongtermBorrowings", "NoncurrentBorrowings"]),
    ("cash", ["CashAndCashEquivalents"]),
    ("short_term_investments", ["ShorttermDepositsNotClassifiedAsCashEquivalents", "CurrentInvestments"]),
    ("cash_and_sti", []),
    ("receivables", ["TradeAndOtherCurrentReceivables", "CurrentTradeReceivables", "TradeReceivables"]),
    ("inventories", ["Inventories", "CurrentInventories"]),
    ("total_current_assets", ["CurrentAssets"]),
    ("total_assets", ["Assets"]),
    ("total_current_liabilities", ["CurrentLiabilities"]),
    ("total_debt", ["Borrowings"]),
    ("total_liabilities", ["Liabilities"]),
    ("total_equity", ["Equity"]),
    ("equity_parent", ["EquityAttributableToOwnersOfParent"]),
    ("cfo", ["CashFlowsFromUsedInOperatingActivities"]),
    ("capex", ["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "PurchaseOfPropertyPlantAndEquipment"]),
    ("dividends_paid", ["DividendsPaidClassifiedAsFinancingActivities", "DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities",
                        "DividendsPaid"]),
    ("buybacks", ["PaymentsToAcquireOrRedeemEntitysShares"]),
    ("other_revenue", ["OtherRevenue"]),
]
IFRS_NCI_BALANCE = "NoncontrollingInterests"


def taxonomy_of(companyfacts):
    """ifrs-full 和 us-gaap 哪个在 20-F/6-K 里的数多就用哪个。"""
    best, n_best = None, 0
    for tax in ("ifrs-full", "us-gaap"):
        g = (companyfacts.get("facts") or {}).get(tax) or {}
        n = sum(1 for v in g.values() for us in (v.get("units") or {}).values() for f in us if (f.get("form") or "") in FORMS)
        if n > n_best:
            best, n_best = tax, n
    return best


class Facts(F.Facts):
    """和 sec_facts.Facts 一样的索引，只收 20-F/6-K，而且金额只收报告币种的数。"""

    def __init__(self, companyfacts, taxonomy, currency):
        self.cik = companyfacts.get("cik")
        self.name = companyfacts.get("entityName")
        self.taxonomy = taxonomy
        g = (companyfacts.get("facts") or {}).get(taxonomy) or {}
        self.labels = {t: (v.get("label") or "") for t, v in g.items()}
        self.by_tag, self.filings, self.other_units = {}, {}, {}
        self.currency = currency
        for tag, v in g.items():
            for unit, facts in (v.get("units") or {}).items():
                kind = "shares" if unit == "shares" else ("per_share" if "/shares" in unit else "money")
                if (kind == "money" and unit != currency) or (kind == "per_share" and unit.split("/")[0] != currency):
                    if len(unit.split("/")[0]) == 3:
                        self.other_units[unit] = self.other_units.get(unit, 0) + len(facts)
                    continue
                for f in facts:
                    form = f.get("form") or ""
                    if form not in FORMS or "end" not in f or f.get("val") is None:
                        continue
                    rec = (f.get("filed") or "", f.get("accn") or "", form, float(f["val"]), unit, kind)
                    self.by_tag.setdefault(tag, {}).setdefault((f.get("start"), f["end"]), []).append(rec)
                    self.filings.setdefault(rec[1], {"form": form, "filed": rec[0]})


class Mapper(F.Mapper):
    """统一字段 -> 候选科目：IFRS 用 IFRS_MAPS，美国准则用 sec_facts 的候选科目。"""

    def __init__(self, facts, overrides=None):
        if facts.taxonomy != "ifrs-full":
            super().__init__(facts, overrides)
            return
        self.f = facts
        self.overrides = dict(overrides or {})
        self.all = {}
        for field, tags in IFRS_MAPS:
            extra = [t for t in self.overrides.get(field, []) if t not in tags]
            self.all[field] = extra + list(tags)
        self.used = {}
        self.no_revenue = not any(self.f.by_tag.get(t) for t in self.all["revenue"])
        self.gp_off, self.gp_mismatch = set(), set()     # 只有美国准则申报用得上（见 sec_facts.income_values）


def calendar(facts, m, first_year):
    """[(财年名称, 起始日, 截止日或 None)]：每个财年取 20-F 里出现最多的全年期间；最后一个 20-F 之后的进行中财年截止日为 None。"""
    count = {}
    for tag in m.all["revenue"] + m.all["net_income"] + m.all["pretax_income"]:
        for (start, end), recs in facts.by_tag.get(tag, {}).items():
            if start and 340 <= F._days(start, end) <= 380 and any(r[2] in ANNUAL for r in recs):
                lab = F.fiscal_label(end)
                count.setdefault(lab, {}).setdefault((start, end), 0)
                count[lab][(start, end)] += len(recs)
    cal = []
    for lab in sorted(count):
        start, end = max(count[lab].items(), key=lambda kv: kv[1])[0]
        if lab >= first_year:
            cal.append((lab, start, end))
    if cal:
        nxt = F._next_day(cal[-1][2])
        cal.append((F.fiscal_label((F._date(nxt) + dt.timedelta(days=364)).isoformat()), nxt, None))
    return cal


def cadence(facts, m, cal):
    """q（季度）/ h（半年）/ y（只有全年）：看最近两个有中期数的财年。"""
    tags = m.anchor_tags("income_fallback" if m.no_revenue else "income")
    seen = []
    for fy in cal:
        per = F.year_periods(facts, tags, fy)
        if "Q1" in per or "H1" in per:
            seen.append(per)
    recent = seen[-2:]
    if recent and all("Q1" in p for p in recent):
        return "q"
    if recent and all("H1" in p for p in recent):
        return "h"
    return "y"


def _vals(m, kind, key, vintage, accn=None):
    if kind == "income":
        return income_values(m, key, vintage, accn)
    return F.cashflow_values(m, key, vintage, accn)


def has_nci(facts):
    """这家公司在任何申报里列过少数股东损益或少数股东权益。"""
    return any(facts.by_tag.get(t) for t in ("ProfitLossAttributableToNoncontrollingInterests", IFRS_NCI_BALANCE,
                                             "NetIncomeLossAttributableToNoncontrollingInterest", "MinorityInterest"))


def income_values(m, key, vintage, accn=None):
    """sec_facts.income_values，再加两条 IFRS 公司常见的恒等关系：
    - 利润表分列“产品销售净额”和“其他收入”（诺华、赛诺菲），毛利 = 两者之和 − 营业成本：营收取两者之和（总收入），
      只有这样能让原文的毛利对上时才这么做；
    - 没单列归母净利润、而且这家公司从没列过少数股东（损益或权益）时，归母净利润 = 净利润。"""
    out = F.income_values(m, key, vintage, accn)
    if not out:
        return out
    rev, cos, gp = out.get("revenue"), out.get("cost_of_sales"), out.get("gross_profit")
    if None not in (rev, cos, gp) and abs(rev.v - cos.v - gp.v) > F.total_tol(rev, cos, gp) and "other_revenue" in m.all:
        other = m.get("other_revenue", key, vintage, out["_accn"])
        if other is not None and abs(rev.v + other.v - cos.v - gp.v) <= F.total_tol(rev, other, cos, gp):
            out["revenue"] = rev + other
            out["_other_revenue"] = True
    if out.get("net_income_parent") is None and out.get("net_income") is not None:
        nci = m.get("nci", key, vintage, out["_accn"])
        if nci is not None:
            out["net_income_parent"] = out["net_income"] - nci
        elif not has_nci(m.f):
            out["net_income_parent"] = out["net_income"]
    return out


def _pair(m, kind, per, ytd):
    """一个财年里同一批口径的 年初至今 + 全年：({期间: 数}, 口径说明)。ytd 是用来推算的年初至今期间（H1 或 9M）。"""
    out = {}
    fy_key = per.get("FY")
    if ytd not in per or fy_key is None:
        for p, key in per.items():
            v = _vals(m, kind, key, "latest")
            if v:
                out[p] = v
        return out, "latest"
    latest = _vals(m, kind, per[ytd], "latest")
    filed = m.f.filings.get(latest["_accn"], {}).get("filed", "") if latest else ""
    anchor = m.anchor_tags(kind if kind != "income" or not m.no_revenue else "income_fallback")
    later = [(d, a) for d, a in m.f.filings_for(anchor, fy_key) if d >= filed and m.f.filings.get(a, {}).get("form") in ANNUAL]
    vintage, fy_accn = ("latest", later[0][1]) if latest and later else ("original", None)
    for p, key in per.items():
        if p == "FY":
            v = _vals(m, kind, key, vintage, fy_accn)
        else:
            v = _vals(m, kind, key, vintage)
        if v:
            out[p] = v
    return out, vintage


def _diff(a, b, fields):
    out = {}
    for field in fields:
        x, y = a.get(field), b.get(field)
        out[field] = x - y if x is not None and y is not None else None
    for field in ("_discontinued", "_equity_method"):
        x, y = a.get(field), b.get(field)
        out[field] = x - y if x is not None and y is not None else x
    out["_other_revenue"] = a.get("_other_revenue") and b.get("_other_revenue")
    out["eps_diluted"] = out["shares_diluted"] = None
    return out


def _agree(a, b, fields=("revenue", "net_income_parent")):
    """两组数（例如 一季度 + 第二季度 与 上半年）在四舍五入范围内一致。返回不一致的说明。"""
    bad = []
    for field in fields:
        x, y = a.get(field), b.get(field)
        if x is not None and y is not None and abs(x.v - y.v) > F.total_tol(x, y):
            bad.append("%s %.1f vs %.1f" % (field, x.v, y.v))
    return bad


def build_statements(facts, first_year=2021, overrides=None):
    """companyfacts（20-F/6-K）-> sec_facts.Built，另加 built.cadence（q/h/y）。"""
    m = Mapper(facts, overrides)
    cur = facts.currency
    income, cashflow, notes, warns, errors, after_tax = [], [], [], [], [], []
    used, vint, other_rev = {}, {}, []
    cal = calendar(facts, m, first_year)
    mode = cadence(facts, m, cal)
    anchor = m.anchor_tags("income_fallback" if m.no_revenue else "income")

    def add_income(lab, p, key, months, basis, vals, accns):
        if vals.get("_other_revenue"):
            other_rev.append("%s %s" % (lab, p))
        row = F._row_base(lab, p, key[0], key[1], months, cur, basis, F._src(facts, accns, [vals.get("_filled")]))
        income.append(F._fill_income(row, vals, after_tax, errors))
        if basis == "reported":
            rev = vals.get("revenue")
            used[(str(lab), p)] = {"accn": vals["_accn"], "start": key[0], "end": key[1],
                                   "revenue": rev.v if rev is not None else None, "tol": rev.tol if rev is not None else 0}

    for fy in cal:
        lab = fy[0]
        per = F.year_periods(facts, anchor, fy)
        keep = {"q": ("Q1", "Q2", "Q3", "H1", "9M", "FY"), "h": ("H1", "FY"), "y": ("FY",)}[mode]
        per = {p: k for p, k in per.items() if p in keep}
        if not per:
            continue
        ytd = "9M" if mode == "q" else "H1"
        vals, vintage = _pair(m, "income", per, ytd)
        vint[lab] = vintage
        if mode == "q":
            q = {}
            if "Q1" in vals:
                q["Q1"] = (vals["Q1"], "reported", [vals["Q1"]["_accn"]], per["Q1"])
            for name, prev, cum in (("Q2", "Q1", "H1"), ("Q3", "H1", "9M")):
                start = F._next_day(per[prev][1]) if prev in per else None
                if name in vals and cum in vals and prev in vals:
                    pv = vals[prev]
                    bad = _agree({k: (pv[k] + vals[name][k]) if pv.get(k) is not None and vals[name].get(k) is not None else None
                                  for k in ("revenue", "net_income_parent")}, vals[cum])
                    if bad:
                        warns.append("%s 财年：%s + %s 与 %s 对不上（%s）" % (lab, prev, name, cum, "；".join(bad)))
                if name in vals:
                    q[name] = (vals[name], "reported", [vals[name]["_accn"]], per[name])
                elif cum in vals and prev in vals and start:
                    q[name] = (_diff(vals[cum], vals[prev], F.ADDITIVE_INCOME), "derived",
                               [vals[cum]["_accn"], vals[prev]["_accn"]], (start, per[cum][1]))
            for name in ("Q1", "Q2", "Q3"):
                if name in q:
                    v, basis, accns, key = q[name]
                    add_income(lab, name, key, 3, basis, v, accns)
            if "FY" in vals:
                add_income(lab, "FY", per["FY"], 12, "reported", vals["FY"], [vals["FY"]["_accn"]])
                if "9M" in vals:
                    key = (F._next_day(per["9M"][1]), per["FY"][1])
                    add_income(lab, "Q4", key, 3, "derived", _diff(vals["FY"], vals["9M"], F.ADDITIVE_INCOME),
                               [vals["FY"]["_accn"], vals["9M"]["_accn"]])
        else:
            if "H1" in vals:
                add_income(lab, "H1", per["H1"], 6, "reported", vals["H1"], [vals["H1"]["_accn"]])
            if "FY" in vals:
                if "H1" in vals:
                    key = (F._next_day(per["H1"][1]), per["FY"][1])
                    add_income(lab, "H2", key, 6, "derived", _diff(vals["FY"], vals["H1"], F.ADDITIVE_INCOME),
                               [vals["FY"]["_accn"], vals["H1"]["_accn"]])
                add_income(lab, "FY", per["FY"], 12, "reported", vals["FY"], [vals["FY"]["_accn"]])
        # 现金流量表：年初至今相减
        cper = F.year_periods(facts, m.anchor_tags("cashflow"), fy)
        steps = {"q": (("Q1", None, "Q1"), ("Q2", "Q1", "H1"), ("Q3", "H1", "9M"), ("Q4", "9M", "FY")),
                 "h": (("H1", None, "H1"), ("H2", "H1", "FY")), "y": ()}[mode]
        ckeep = {"q": ("Q1", "H1", "9M", "FY"), "h": ("H1", "FY"), "y": ("FY",)}[mode]
        cper = {p: k for p, k in cper.items() if p in ckeep}
        cvals, _ = _pair(m, "cashflow", cper, "9M" if mode == "q" else "H1")
        months = 3 if mode == "q" else 6
        for name, prev, cum in steps:
            if cum not in cvals or (prev and prev not in cvals):
                continue
            start = cper[cum][0] if prev is None else F._next_day(cper[prev][1])
            accns = [cvals[cum]["_accn"]] + ([cvals[prev]["_accn"]] if prev else [])
            row = F._row_base(lab, name, start, cper[cum][1], months, cur, "reported" if prev is None else "derived", F._src(facts, accns))
            for field in F.CASHFLOW_FIELDS:
                a = cvals[cum].get(field)
                b = cvals[prev].get(field) if prev else F.Value(0.0)
                row[field] = F._num(a - b) if a is not None and b is not None else None
            cashflow.append(row)
        if "FY" in cvals:
            row = F._row_base(lab, "FY", cper["FY"][0], cper["FY"][1], 12, cur, "reported", F._src(facts, [cvals["FY"]["_accn"]]))
            for field in F.CASHFLOW_FIELDS:
                row[field] = F._num(cvals["FY"].get(field))
            cashflow.append(row)
    for r in cashflow:
        r["fcf"] = round(r["cfo"] - r["capex"], 6) if r.get("cfo") is not None and r.get("capex") is not None else None
    balance = F.build_balance(m, cal, cur, warns, errors)
    if facts.taxonomy == "ifrs-full":
        _fix_equity_parent(m, balance)
    if mode != "q":
        balance = _relabel_balance(balance, cal, mode)
    # 只保留有利润表的期间的资产负债表（6-K 里偶尔带别的时点，例如权益变动表里的季末）
    ends = {r["period_end"] for r in income} | {fy[2] for fy in cal if fy[2]}
    balance = [r for r in balance if r["period_end"] in ends]
    if mode != "q":
        income = [r for r in income if r["fiscal_period"] in ("H1", "H2", "FY")]
    if other_rev:
        notes.append("利润表分列产品销售净额和其他收入、毛利按两者之和计算的期间，营收取两者之和（总收入）：%s" % "、".join(other_rev))
    if after_tax:
        notes.append("已保留所得税并单列核实的税后项目：%s" % "、".join(after_tax))
    later = [str(y) for y, v in sorted(vint.items()) if v == "latest"]
    if later:
        notes.append("%s 财年：年初至今取最新申报（含以后申报里的重述），全年取它之后的第一份 20-F" % "、".join(later))
    if facts.other_units:
        notes.append("companyfacts 里有非报告币种的数（%s），没有采用" % "、".join("%s %d 个" % kv for kv in sorted(facts.other_units.items())))
    b = F.Built()
    b.rows = {"income": income, "balance": balance, "cashflow": cashflow}
    b.notes, b.warns, b.errors, b.used, b.calendar, b.mapper = notes, warns, errors, used, cal, m
    b.cadence = mode
    return b


def _fix_equity_parent(m, balance):
    """sec_facts 在没单列归母权益时按“没有少数股东权益”处理（看 us-gaap 的 MinorityInterest）；IFRS 要看 NoncontrollingInterests。"""
    for r in balance:
        key = (None, r["period_end"])
        if m.f.pick(m.all["equity_parent"], key, "latest") is None and m.f.pick([IFRS_NCI_BALANCE], key, "latest") is not None:
            r["equity_parent"] = None


def _relabel_balance(balance, cal, mode):
    """半年 / 只有全年的公司，资产负债表的期间写 H1 / FY（和港股公司一样），不写季度。"""
    out = []
    for r in balance:
        for lab, s, e in cal:
            if s <= r["period_end"] and (e is None or r["period_end"] <= e):
                n = F._quarter_no(s, r["period_end"])
                if n == 4:
                    out.append(dict(r, fiscal_period="FY"))
                elif n == 2 and mode == "h":
                    out.append(dict(r, fiscal_period="H1"))
                break
    return out


def needs_interim(built):
    """只有全年数（cadence y）的公司，页面没法按季度或半年展示：数据照写，但不自动上线。"""
    return getattr(built, "cadence", "q") == "y"


# ---------------- companyfacts 漏掉的申报：读 XBRL 实例补上 ----------------
def missing_filings(subs, facts, first_start):
    """申报清单里有 XBRL、但 companyfacts 里没有的 20-F/6-K（2026 年起 SEC 的 companyfacts 常常不收 6-K 里的数）。"""
    r = subs.get("filings", {}).get("recent", {})
    forms = r.get("form") or []
    n = len(forms)
    xbrl = r.get("isXBRL") or [0] * n
    ixbrl = r.get("isInlineXBRL") or [0] * n
    out = []
    for i, form in enumerate(forms):
        if form not in FORMS or not (xbrl[i] or ixbrl[i]):
            continue
        acc = r["accessionNumber"][i]
        rep = (r.get("reportDate") or [""] * n)[i] or r["filingDate"][i]
        if rep < first_start or acc in facts.filings:
            continue
        out.append({"accn": acc, "form": form, "filed": r["filingDate"][i], "report_date": rep})
    return sorted(out, key=lambda f: (f["filed"], f["accn"]))


def instance_facts(sec, cik, filing, taxonomy):
    """一份申报 XBRL 实例里不带维度的 taxonomy 科目：[(科目, start, end, 值, 单位)]。"""
    from . import sec_xbrl as X
    folder = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (int(cik), filing["accn"].replace("-", ""))
    idx = sec.json(folder + "index.json")
    names = [it.get("name", "") for it in (idx.get("directory") or {}).get("item") or []]
    inst = [x for x in names if x.endswith("_htm.xml")]
    if not inst:
        return None
    out = []
    for r in X.Instance(sec.get(folder + inst[0])).fact_rows():
        c = r["concept"]
        if r["dims"] or not c.startswith(taxonomy + ":"):
            continue
        out.append((c.split(":", 1)[1], r["start"], r["end"], r["value"], r["unit"] or ""))
    return out


def add_instance(facts, filing, rows):
    """把实例里的数并进索引（只收报告币种的金额，和 companyfacts 的规则一样）。返回并进来的条数。"""
    n = 0
    for tag, start, end, val, unit in rows:
        kind = "shares" if unit == "shares" else ("per_share" if "/shares" in unit else "money")
        if (kind == "money" and unit != facts.currency) or (kind == "per_share" and unit.split("/")[0] != facts.currency):
            continue
        recs = facts.by_tag.setdefault(tag, {}).setdefault((start, end), [])
        if any(x[1] == filing["accn"] for x in recs):
            continue
        recs.append((filing["filed"], filing["accn"], filing["form"], float(val), unit, kind))
        n += 1
    if n:
        facts.filings.setdefault(filing["accn"], {"form": filing["form"], "filed": filing["filed"]})
    return n


# ---------------- 一家公司 ----------------
CADENCE_ZH = {"q": "季度", "h": "半年", "y": "只有全年"}


def build(run, first_year, res, write_state=True, force=False, code_hash=""):
    """sec.build 遇到 20-F 公司时调用。run：sec.Run（已 load）。返回 rows（没有新申报且不需要重建时为 None）。"""
    from ..core import schema as S
    co, ctx, sec = run.co, run.ctx, run.sec
    cur = co.get("currency") or "USD"
    cf = sec.json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % run.info["cik"], ttl=0)
    tax = taxonomy_of(cf)
    if tax is None:
        res.error("companyfacts 里没有 20-F/6-K 的 ifrs-full 或 us-gaap 数")
        return None
    facts = Facts(cf, tax, cur)
    if not facts.by_tag:
        res.error("companyfacts 里没有报告币种 %s 的数（有：%s）；请核对公司清单的币种" % (
            cur, "、".join(sorted(facts.other_units)) or "无"))
        return None
    added, no_inst = [], []
    for fl in missing_filings(run.subs, facts, "%d-12-31" % (first_year - 1)):
        rows = instance_facts(sec, run.info["cik"], fl, tax)
        if rows is None:          # 例如只改封面或附件的 20-F/A：没有财务数据，不是问题
            no_inst.append("%s %s（%s）" % (fl["form"], fl["accn"], fl["filed"]))
            continue
        if add_instance(facts, fl, rows):
            added.append("%s %s（%s）" % (fl["form"], fl["accn"], fl["filed"]))
    known = sorted(facts.filings)
    have_data = os.path.exists(os.path.join(ctx.data_dir(co["id"]), "income.csv"))
    from ..core import llmq
    answered = llmq.has_answers(os.path.dirname(ctx.state_dir("_")), co["id"], ("labels-",))
    if (run.state.get("foreign_filings") == known and run.state.get("code_hash") == code_hash and have_data
            and not run.state.get("retry_segments") and not answered
            and not force and run.state.get("cadence") != "y"):      # 季度数来自业绩公告的公司每次都看有没有新公告
        res.notes.append(("SEC", ["没有新的 20-F/6-K"]))
        run.state["last_check"] = ctx.today.isoformat()
        if write_state:
            run.save()
        return None
    built = build_statements(facts, first_year, run.state.get("mapping"))
    rows, tols = F.split_tol(built.rows)
    rows["segments"] = []
    run.state.pop("retry_segments", None)
    try:
        rows["segments"], seg_lines = foreign_segments(run, facts, built, cur, first_year, rows["income"], res)
    except Exception as e:  # noqa: BLE001 —— 收入构成拆不出来不影响三张表
        seg_lines = ["收入构成没有拆：%s: %s" % (type(e).__name__, e)]
        res.warnings.append(seg_lines[0])
        run.state["retry_segments"] = True
        # 网络或解析偶发失败时保留上次已核对的拆分，禁止用空表覆盖。
        from ..core.store import UnifiedStore
        rows["segments"] = UnifiedStore(ctx.data_dir(co["id"])).rows["segments"]
    for name in ("income", "balance", "cashflow"):
        probs = S.problems(name, rows[name])
        res.check("统一格式核对：%s" % name, not probs, "；".join(probs[:6]))
    for e in built.errors:
        res.error(e)
    res.warnings += built.warns
    lines = ["CIK %s，%s；外国发行人（20-F），科目体系 %s，报告币种 %s，%s数据" % (
        run.info["cik"], run.info["name"], tax, cur, CADENCE_ZH[built.cadence]),
        "利润表 %d 行、资产负债表 %d 行、现金流量表 %d 行" % (len(rows["income"]), len(rows["balance"]), len(rows["cashflow"]))]
    if rows["income"]:
        lines.append("期间：%s %s ~ %s %s" % (rows["income"][0]["fiscal_year"], rows["income"][0]["fiscal_period"],
                                           rows["income"][-1]["fiscal_year"], rows["income"][-1]["fiscal_period"]))
    lines += seg_lines
    if added:
        lines.append("companyfacts 里没有、已用 XBRL 实例补上的申报：%s" % "、".join(added))
    if no_inst:
        lines.append("标了 XBRL 但目录里没有实例文件的申报（没有可读的财务数据，跳过）：%s" % "、".join(no_inst))
    res.notes.append(("SEC 取数", lines + built.notes))
    empty = [k for k in ("revenue", "gross_profit", "operating_income", "net_income", "eps_diluted")
             if rows["income"] and all(r.get(k) is None for r in rows["income"])]
    if empty:
        res.notes.append(("没有披露（留空）", ["%s：XBRL 里没有对应的标准科目" % "、".join(empty)]))
    run.state.update(code_hash=code_hash, last_check=ctx.today.isoformat(), foreign_filings=known, taxonomy=tax,
                     cadence=built.cadence, periods=len(built.rows["income"]))
    run.tols = tols
    res._run = run
    if needs_interim(built):
        if not write_state:
            res.skipped = "只有 20-F 全年数；季度数来自业绩公告（回测不读公告）"
            return None
        # 6-K 公告发现需要先读 CIK；只保存身份、申报类型，不提前标记解析及写入成功。
        st = ctx.load_state(co["id"])
        st.update({k: run.state[k] for k in ("cik", "ticker", "form_type", "taxonomy", "cadence")})
        ctx.save_state(co["id"], st)
        rows = from_releases(co, ctx, res, rows)
        if not rows:
            return None
        st = ctx.load_state(co["id"])
        run.state.update({k: st[k] for k in ("documents", "source") if k in st})
    if run.state.get("retry_segments"):
        from .sec import check_segments
        probs = check_segments(rows["segments"], rows["income"])
        res.check("暂用的收入构成与本次营收一致", not probs, "；".join(probs[:6]))
    if write_state and res.ok:
        res.on_applied = run.save
    return rows


IFRS_SEG_VERSION = 3      # 20-F 收入构成拆法的版本（只影响 IFRS 科目，和 10-K 公司共用的 EXTRACT_VERSION 分开）：
                          # 2 = 认产品销售额 RevenueFromSaleOfGoods 和客户市场轴 MarketsOfCustomersAxis，申报里没标总收入时以利润表营收为准；
                          # 3 = 成员名称去掉 IFRS 标签结尾的小写“[member]”；定义链接库末级成员只列了一部分时也接受（差额列为其他）；
                          # 改了就加 1，20-F 申报会重新拆


def foreign_segments(run, facts, built, cur, first_year, income, res):
    """20-F（和带 XBRL 的 6-K）的收入构成：和 10-K 公司同一套拆法（sec_xbrl.filing_breakdown，IFRS 的产品 / 分部 / 地区轴），
    每份申报拆一次存进 sec_segments.json；按利润表对齐、成员之和必须等于营收（check_segments）。返回 (rows, 说明)。"""
    from . import sec as A
    first_start = built.calendar[0][1] if built.calendar else "%d-01-01" % first_year
    filings = sorted(({"accn": a, "form": f["form"], "filed": f["filed"], "report_date": f["filed"]} for a, f in facts.filings.items()
                      if f["form"] in ("20-F", "6-K", "20-F/A") and f["filed"] >= first_start), key=lambda f: (f["filed"], f["accn"]))
    done = run.seg.setdefault("filings", {})
    stmt_rev = {(u["start"], u["end"]): u["revenue"] for u in built.used.values() if u.get("revenue") is not None}
    exclude = {k: set(v) for k, v in (run.state.get("segment_exclude") or {}).items()}
    n, failed = 0, []
    for fl in filings:
        old = done.get(fl["accn"])
        if old and old.get("v") == A.EXTRACT_VERSION and old.get("vf") == IFRS_SEG_VERSION:
            continue
        try:
            ext, _plain = A.extract_filing(run.sec, run.info["cik"], fl, stmt_rev, exclude, statement_total=True)
        except A.SecError as e:                # 网络一时出错（例如 504）：这份先不拆、不记，下次再拆；其余申报照常
            failed.append("%s %s：%s" % (fl["form"], fl["accn"], e))
            continue
        ext["extra"] = []                      # 20-F 公司缺的数由 add_instance 补，这里只存收入构成
        ext["vf"] = IFRS_SEG_VERSION
        done[fl["accn"]] = ext
        n += 1
    if failed:
        run.state["retry_segments"] = True
        res.warnings.append("收入构成有 %d 份申报这次没下载成功，下次再拆：%s" % (len(failed), "；".join(failed[:3])))
    seg_rows, seg_notes, seg_probs = A.build_segments(built, run.seg, cur)
    if seg_rows:
        seg_rows = run.label_members(seg_rows)
    probs = A.check_segments(seg_rows, income)
    res.check("收入构成之和 = 营收", not probs, "；".join(probs[:6]))
    res.warnings += seg_probs[:10]
    return seg_rows, ["收入构成 %d 行（本次新拆 %d 份申报）" % (len(seg_rows), n)] + seg_notes[:6]


def from_releases(co, ctx, res, xbrl_rows):
    """6-K 里没有 XBRL 的公司：季度数从业绩公告读（sec_release.py，用港股、A 股那套核对），
    每个全年再和 20-F 的 XBRL 对一遍（营收、税前利润、净利润、归母净利润、总资产，各差不超过 1 百万：两边都按百万四舍五入）。"""
    from . import cn_pdf as P
    from . import sec_release as R
    rr = P.run_update(co, ctx, R)
    res.checks += rr.checks
    res.warnings += rr.warnings
    res.notes += rr.notes
    if not rr.rows:
        res.skipped = rr.skipped or "季度业绩公告还没有读完（见提醒）"
        return None
    rows = dict(rr.rows)
    rows["segments"] = [r for r in xbrl_rows.get("segments") or [] if r.get("fiscal_period") == "FY"]   # 收入构成只有 20-F 全年的
    xi = {(r["fiscal_year"], r["fiscal_period"]): r for r in xbrl_rows["income"]}
    xb = {r["period_end"]: r for r in xbrl_rows["balance"]}
    bad, n = [], 0
    for r in rows["income"]:
        x = xi.get((r["fiscal_year"], "FY")) if r["fiscal_period"] == "FY" else None
        for f in ("revenue", "pretax_income", "net_income", "net_income_parent") if x else ():
            if r.get(f) is not None and x.get(f) is not None:
                n += 1
                if abs(r[f] - x[f]) > 1.0:
                    bad.append("%s 年 %s：业绩公告 %.1f，20-F %.1f" % (r["fiscal_year"], f, r[f], x[f]))
    for r in rows["balance"]:
        x = xb.get(r["period_end"])
        if x and r.get("total_assets") is not None and x.get("total_assets") is not None:
            n += 1
            if abs(r["total_assets"] - x["total_assets"]) > 1.0:
                bad.append("%s 总资产：业绩公告 %.1f，20-F %.1f" % (r["period_end"], r["total_assets"], x["total_assets"]))
    if not n:
        res.warnings.append("业绩公告里还没有可以和 20-F 比较的全年数")
    else:
        res.check("业绩公告的全年数 = 20-F（XBRL）", not bad, "；".join(bad[:6]))
    if not bad and n:
        res.notes.append(("与 20-F 核对", ["业绩公告的全年数和 20-F 的 XBRL 一致（比较了 %d 个数）" % n]))
    return rows
