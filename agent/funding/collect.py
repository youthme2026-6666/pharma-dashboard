"""资金层采集（要联网，在 GitHub Actions 里跑）：每家公司一份原始记录 agent/funding/raw/<id>.json。

美股（universe.json 里有 sec_ticker 的公司，含在美国申报的港股公司）
- companyfacts（SEC XBRL）：现金、短期投资、债务、经营现金流沿用财务看板的解析（sec_facts.build_statements），
  另取资金层要的：长期有价证券、融资活动现金流、股权融资所得、债务融资所得、期末股本、封面股数（dei）。
  现金流量表是年初至今累计，单季 = 相邻两期相减（同一份申报里取数）。
- 申报清单（submissions）：近 3 年的 424B（发行招股书补充）、S-3 / S-1 / F-3（发行登记）、8-K（带事项编号）、10-Q / 10-K、
  25 / 15（退市、注销登记）。
- 最近一份 10-Q / 10-K 正文：找“现金够用到哪年”的原话（sufficient to fund ... into 2028）和“持续经营存疑”（substantial doubt）。
行情（免费、第三方，C 级）：腾讯行情（美股、港股、A 股的现价、总市值、日线）；汇率用欧洲央行参考汇率。
被拒绝（403、验证页等）就跳过、记提醒，不绕开（stooq 返回验证页，已不用）。

港股 / A 股（没有 sec_ticker）：不在这里采，build 直接读财务看板 data/<dash>/ 里已核对的报表。
运行：python -m agent.funding.collect [--only ID ...]
"""
import csv
import datetime as dt
import html as htmllib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

from ..adapters import sec_facts as F
from ..pipeline.sec import SEC, SecError

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
RAW = os.path.join(HERE, "raw")
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FIRST_YEAR = 2022
KEEP_FORMS = ("424B1", "424B2", "424B3", "424B4", "424B5", "424B7", "S-1", "S-1/A", "S-3", "S-3ASR", "S-3/A", "F-1", "F-3",
              "F-3ASR", "8-K", "6-K", "10-Q", "10-K", "20-F", "25", "25-NSE", "15-12B", "15-12G", "SC TO-T", "DEFM14A")

# 资金层另取的科目（同一份申报里按顺序取第一个有值的；equity 例外，见 _equity）
LTI_TAGS = ["LongTermInvestments", "MarketableSecuritiesNoncurrent", "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent",
            "DebtSecuritiesAvailableForSaleExcludingAccruedInterestNoncurrent", "HeldToMaturitySecuritiesNoncurrent",
            "DebtSecuritiesHeldToMaturityExcludingAccruedInterestAfterAllowanceForCreditLossNoncurrent", "LongTermMarketableSecurities"]
# 短期投资、债务的备选科目和看板的资产负债表共用一套（sec_facts.STI_ALT、alt_debt）：看板已经按它们取到时，这里取到的是同一个数
STI_EXTRA = F.STI_ALT
DEBT_SETS = F.DEBT_ALT_SETS
SHARES_TAGS = ["CommonStockSharesOutstanding"]
CF_TAGS = {
    "cff": ["NetCashProvidedByUsedInFinancingActivities", "NetCashProvidedByUsedInFinancingActivitiesContinuingOperations"],
    "debt_in": ["ProceedsFromConvertibleDebt", "ProceedsFromIssuanceOfLongTermDebt", "ProceedsFromIssuanceOfSeniorLongTermDebt",
                "ProceedsFromIssuanceOfDebt", "ProceedsFromNotesPayable", "ProceedsFromLongTermLinesOfCredit",
                # 2026-12-15 补：CRISPR 的 6 亿有担保借款、Beam 的借款净额以前一个都对不上，被当成“有融资流入没认出”
                "ProceedsFromIssuanceOfSecuredDebt", "ProceedsFromDebtNetOfIssuanceCosts", "ProceedsFromIssuanceOfUnsecuredDebt",
                "ProceedsFromBankDebt"],
    "rnd": ["ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost", "ResearchAndDevelopmentExpense"],
}
EQUITY_TOTAL = ["ProceedsFromIssuanceOrSaleOfEquity"]
CFF_PROXY = "NetCashProvidedByUsedInFinancingActivities（代替股权融资）"
UNKNOWN = "（认不出）"
EQUITY_PARTS = ["ProceedsFromIssuanceOfCommonStock", "ProceedsFromIssuanceOfPreferredStockAndPreferenceStock",
                "ProceedsFromIssuanceOfWarrants", "ProceedsFromIssuanceInitialPublicOffering", "ProceedsFromIssuanceOfPrivatePlacement",
                "ProceedsFromWarrantExercises"]
# 员工期权行权、股权激励计划、员工持股计划的所得：不算股权融资，算“融资活动现金流比认出的股权 + 借款多多少”时扣掉
# （Ionis 2025 年第四季度员工行权 1 亿多，以前被当成“有融资流入没认出”）
EMPLOYEE_TAGS = ["ProceedsFromStockOptionsExercised", "ProceedsFromIssuanceOfSharesUnderIncentiveAndShareBasedCompensationPlansIncludingStockOptions",
                 "ProceedsFromIssuanceOfSharesUnderIncentiveAndShareBasedCompensationPlans", "ProceedsFromStockPlans",
                 "ProceedsFromEmployeeStockPurchasePlan"]

RUNWAY_RE = re.compile(r"(sufficient|enough|adequate)\s+to\s+(fund|meet|support|finance|satisfy)[^.;]{0,260}?"
                       r"(\b20[2-4]\d\b|next\s+(twelve|12)\s+months|at\s+least\s+the\s+next)", re.I)
RUNWAY_RE2 = re.compile(r"cash\s+runway[^.;]{0,200}?\b20[2-4]\d\b", re.I)
DOUBT_RE = re.compile(r"substantial\s+doubt", re.I)
# 报表日之后到账的钱（候选句；build 里再按“之后 / 已到账 / 有金额”筛）
POST_RE = re.compile(r"(gross|net|aggregate)\s+(cash\s+)?proceeds\s+(of\s+)?(approximately\s+)?\$\s?[\d,.]+\s*(million|billion)|"
                     r"received[^.;]{0,100}?\$\s?[\d,.]+\s*(million|billion)", re.I)


def load_universe():
    from .universe import load
    return load(ROOT)


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return True
    return False


# ---------------- 文本 ----------------
def plain_text(doc):
    doc = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", doc)
    doc = re.sub(r"(?is)<ix:header>.*?</ix:header>", " ", doc)
    doc = re.sub(r"<[^>]+>", " ", doc)
    doc = htmllib.unescape(doc).replace("\xa0", " ")
    return re.sub(r"\s+", " ", doc)


def sentences_with(text, rx, limit=4, width=520):
    out = []
    for m in rx.finditer(text):
        a = text.rfind(". ", 0, m.start())
        a = 0 if a < 0 else a + 2
        b = text.find(". ", m.end())
        b = len(text) if b < 0 else b + 1
        s = text[a:b].strip()
        if len(s) > width:
            s = s[:width] + "…"
        if s not in out:
            out.append(s)
        if len(out) >= limit:
            break
    return out


# ---------------- 申报正文里的公司自定义科目 ----------------
# companyfacts 只有标准科目。不少公司的增发、按市价增发（ATM）、私募所得用自己定义的科目（例如 Dyne、Mineralys），
# 只算标准科目时近四季股权融资是 0，可一年股本多了三成。融资活动现金流净额比认出的股权 + 借款多一截的期间，
# 到这一期申报的内联 XBRL 正文里找：期间正好是这一期、没有维度、名字是“股票 / 股权 / 认股权证的发行或出售所得”的自定义科目。
STD_PREFIXES = {"us-gaap", "dei", "srt", "ifrs-full", "country", "currency", "exch", "naics", "sic", "stpr", "invest", "ecd", "cyd"}
CUSTOM_EQUITY_HAS = re.compile(r"(Issu|Sale|Sold|Offering|Placement|AtTheMarket).*(Stock|Share|Equity|Warrant|Offering|Placement|AtTheMarket)|"
                               r"(Stock|Share|Equity|Warrant).*(Issu|Sale|Sold|Offering|Placement)|Exercis.*Warrant|Warrant.*Exercis", re.I)
CUSTOM_EQUITY_NOT = re.compile(r"Debt|Note|Loan|Credit|Convertib|Option|EmployeeStock|PurchasePlan|ESPP|Compensation|Incentive|Award|Benefit|"
                               r"Royalt|Asset|Business|Subsidiar|Investment|Securities|Marketable|Property|Equipment|Treasury|Repurchase|"
                               r"Receivable|Tax|Withh|Cost|Expense|Fee", re.I)
_IX_CTX = re.compile(r"<(?:xbrli:)?context\b[^>]*\bid=\"([^\"]+)\"[^>]*>(.*?)</(?:xbrli:)?context>", re.S | re.I)
_IX_NUM = re.compile(r"<ix:nonFraction\b([^>]*)>(.*?)</ix:nonFraction>", re.S | re.I)
_ATTR = re.compile(r"([\w:.-]+)=\"([^\"]*)\"")


def ix_number(attrs, text):
    """内联 XBRL 数字（单位：元 / 美元，未除百万）；认不出返回 None。"""
    raw = re.sub(r"<[^>]+>", "", text).replace("&#160;", "").replace("&nbsp;", "").strip()
    fmt = attrs.get("format", "")
    if "zero" in fmt or raw in ("", "-", "—", "–"):
        v = 0.0
    else:
        t = raw.replace(" ", "")
        t = t.replace(".", "").replace(",", ".") if ("comma-decimal" in fmt or "numcommadecimal" in fmt) else t.replace(",", "")
        try:
            v = float(t)
        except ValueError:
            return None
    v *= 10 ** int(attrs.get("scale") or 0)
    return -v if attrs.get("sign") == "-" else v


_IX_DIM = re.compile(r"<xbrldi:explicitMember\b[^>]*\bdimension=\"([^\"]+)\"[^>]*>\s*([^<\s]+)\s*</xbrldi:explicitMember>", re.I)


def _ix_contexts(html, dims=False):
    """{context id: (起, 止, 有没有维度)}；dims=True 时第三项是 [(维度, 成员)]。"""
    ctx = {}
    for cid, body in _IX_CTX.findall(html):
        a, b = re.search(r"startDate>\s*([\d-]+)", body), re.search(r"endDate>\s*([\d-]+)", body)
        if a and b:
            d = _IX_DIM.findall(body) if dims else bool(re.search(r"<(?:xbrli:)?segment|<xbrldi:", body, re.I))
            ctx[cid] = (a.group(1), b.group(1), d)
    return ctx


def ix_dimension_equity(html, start, end):
    """标准股权科目（EQUITY_PARTS）在这一期只有按某个维度分项的数时（Mineralys、Summit 的增发按发行方式分项，companyfacts
    里没有合计）：同一科目、同一维度下各成员相加。返回 [(“科目 / 维度”, 百万)]，大的在前；用不用、用哪个由调用方按缺口决定。"""
    ctx, names = _ix_contexts(html, dims=True), {"us-gaap:" + t for t in EQUITY_PARTS}
    groups = {}
    for attrs, text in _IX_NUM.findall(html):
        a = dict(_ATTR.findall(attrs))
        c = ctx.get(a.get("contextRef"))
        if a.get("name") not in names or not c or c[:2] != (start, end) or len(c[2]) != 1:
            continue
        v = ix_number(a, text)
        if v is not None:
            axis, member = c[2][0]
            groups.setdefault((a["name"].split(":", 1)[1], axis.split(":")[-1]), {})[member] = v / 1e6
    out = [("%s / %s" % k, round(sum(m.values()), 3)) for k, m in groups.items()]
    return sorted([x for x in out if x[1] > 0], key=lambda x: -x[1])


def ix_proceeds_seen(html, start, end, limit=12):
    """核对用：这一期申报正文里名字带 Proceeds、期间正好是 start–end 的全部数（含标准科目、带维度的），
    写进原始数据（不上页面），补不上股权融资时维护者照着它查是哪个科目。"""
    ctx, seen = _ix_contexts(html), {}
    for attrs, text in _IX_NUM.findall(html):
        a = dict(_ATTR.findall(attrs))
        name, c = a.get("name", ""), ctx.get(a.get("contextRef"))
        if "Proceeds" not in name or not c or c[:2] != (start, end):
            continue
        v = ix_number(a, text)
        if v is not None:
            seen["%s%s" % (name, "（带维度）" if c[2] else "")] = round(v / 1e6, 3)
    return sorted(seen.items(), key=lambda kv: -abs(kv[1]))[:limit]


def ix_custom_equity(html, start, end):
    """申报正文里期间为 start–end、没有维度的自定义股权融资科目 → [(科目名, 百万)]，大的在前。
    附注里同一笔钱换个名字再标一次的，金额相同只算一次。"""
    ctx = {k: v[:2] for k, v in _ix_contexts(html).items() if not v[2]}
    found = {}
    for attrs, text in _IX_NUM.findall(html):
        a = dict(_ATTR.findall(attrs))
        name = a.get("name", "")
        if ":" not in name:
            continue
        prefix, local = name.split(":", 1)
        if prefix.lower() in STD_PREFIXES or ctx.get(a.get("contextRef")) != (start, end):
            continue
        core = re.split(r"NetOf", local)[0]          # “……NetOfIssuanceCosts / NetOfUnderwritingDiscounts” 后半截不参与判断
        if "Proceeds" not in core or not CUSTOM_EQUITY_HAS.search(core) or CUSTOM_EQUITY_NOT.search(core):
            continue
        v = ix_number(a, text)
        if v is not None:
            found[local] = v / 1e6
    out, seen = [], []
    for k, v in sorted(found.items(), key=lambda kv: -kv[1]):
        if v > 0 and not any(abs(v - x) < 0.5 for x in seen):
            seen.append(v)
            out.append((k, round(v, 3)))
    return out


def fill_custom_equity(vals, lookup, notes, fy):
    """融资活动现金流净额比认出的股权 + 借款 + 员工行权多出 25 百万以上的期间，到申报正文里补股权融资：
    先找公司自定义科目，还有缺口时再看标准股权科目按维度分项的数（同一科目、同一维度各成员相加）。
    补的数不超过缺口（多出 5% 以内算对得上）：多了就只取最大的一个，还多就不补，留给“没认出”的提示。"""
    for p, x in vals.items():
        e, c, d = x.get("equity_in"), x.get("cff"), x.get("debt_in") or 0.0
        if e is None or c is None or UNKNOWN in x["_eq_tags"] or CFF_PROXY in x["_eq_tags"]:
            continue
        gap = c - e - d - (x.get("employee_in") or 0.0)
        if gap <= 25:
            continue
        got = lookup(x["_accn"], x["_start"], x["_end"])
        if not isinstance(got, dict):
            got = {"hits": got or []}
        added, tags = 0.0, []
        for kind, cands in (("custom", got.get("hits") or []), ("dims", got.get("dims") or [])):
            left = gap - added
            if not cands or left <= 25:
                continue
            tol = max(5.0, 0.05 * left)
            if kind == "custom":
                use = cands if sum(v for _, v in cands) <= left + tol else [h for h in cands[:1] if h[1] <= left + tol]
            else:      # 几个维度是同一笔钱的不同拆法，只取一个：放得进缺口的最大那个
                use = [h for h in cands if h[1] <= left + tol][:1]
            if not use:
                notes.append("%s 财年 %s：申报正文里的%s合计 %.0f 百万，比融资缺口 %.0f 还多，没有补" % (
                    fy, p, "自定义股权科目" if kind == "custom" else "按维度分项的股权科目", cands[0][1], left))
                continue
            added += sum(v for _, v in use)
            tags += ["%s（申报正文%s）" % (k, "" if kind == "custom" else "，按维度分项合计") for k, _ in use]
        if added:
            x["equity_in"] = e + added
            x["_eq_tags"] = x["_eq_tags"] + tags
        elif got.get("seen"):
            x["_eq_seen"] = got["seen"]


# ---------------- companyfacts ----------------
def _pick_in(facts, tags, key, accn):
    r = facts.pick(tags, key, "latest", accn)
    if r is None or r[2] != accn:
        return None
    return r[0] / 1e6, r[1]


def _equity(facts, key, accn, total=True):
    tot = _pick_in(facts, EQUITY_TOTAL, key, accn) if total else None
    if tot:
        return tot[0], [tot[1]]
    vals, tags = 0.0, []
    for t in EQUITY_PARTS:
        r = _pick_in(facts, [t], key, accn)
        if r:
            vals += r[0]
            tags.append(t)
    return (vals, tags) if tags else (0.0, [])


def cash_flow_extra(facts, cal, lookup=None):
    """单季（和全年）的经营现金流、融资现金流、股权 / 债务融资所得、研发费用。期间和申报跟经营现金流一致。
    经营现金流也在这里另算一遍：看板的报表构建器对个别公司会停在较早的年份（例如 Summit 只到 2024 年），资金层不能用旧的消耗。"""
    cfo_tags = F.CASHFLOW_MAP[0][1]
    rows, used_tags, notes = [], set(), []
    for fy in cal:
        per = F.year_periods(facts, cfo_tags, fy)
        vals = {}
        for p in ("Q1", "H1", "9M", "FY"):
            if p not in per:
                continue
            r = facts.pick(cfo_tags, per[p], "latest")
            if r is None:
                continue
            accn = r[2]
            v = {"_accn": accn, "_end": per[p][1], "_start": per[p][0], "cfo": r[0] / 1e6}
            for k, tags in CF_TAGS.items():
                x = _pick_in(facts, tags, per[p], accn)
                v[k] = x[0] if x else (0.0 if k == "debt_in" else None)
                if x:
                    used_tags.add(x[1])
            eq, tg = _equity(facts, per[p], accn)
            v["equity_in"], v["_eq_tags"], v["_key"] = eq, tg, per[p]
            emp = []          # 员工行权等：几个科目各算一次，同一金额换个名字只算一次
            for t in EMPLOYEE_TAGS:
                x = _pick_in(facts, [t], per[p], accn)
                if x and x[0] and not any(abs(x[0] - y) < 0.5 for y in emp):
                    emp.append(x[0])
            v["employee_in"] = sum(emp)
            used_tags.update(tg)
            vals[p] = v
        # 股权融资合计科目是整亿的数、又比同期整个融资活动现金流还多一亿以上（Praxis：2025 年全年 18 亿、2026 年各期 24 亿，
        # 融资现金流只有几亿）：这是申报里把发行额度标成了现金流，不是实际所得；这一期改用分项科目（普通股、优先股、认股权证……）
        # Praxis 的这个数其实是附注里“自成立以来累计募资”（10-Q 原话：raised $2.4 billion in aggregate），实际的增发所得用的是公司自定义科目。
        # 分项科目也没有、这期又没有借款时，改用融资活动现金流净额（增发所得 − 限制性股票代扣税 + 期权行权；Praxis 2026 年前三季度
        # 增发 621.2、融资现金流 614.9）；同一财年里其他没有股权科目、也没借款的期间一起改，单季相减才是同一口径
        swapped = False
        for p, x in vals.items():
            e, c = x["equity_in"], x.get("cff")
            if x["_eq_tags"] == EQUITY_TOTAL[:1] and e >= 500 and abs(e / 100 - round(e / 100)) < 1e-9 and c is not None and e > c + 100:
                x["equity_in"], x["_eq_tags"] = _equity(facts, x["_key"], x["_accn"], total=False)
                how = "改用分项科目"
                if not x["_eq_tags"]:
                    if x.get("debt_in") == 0:
                        x["equity_in"], x["_eq_tags"], swapped = c, [CFF_PROXY], True
                        how = "分项科目也没有、这期没有借款，改用融资活动现金流净额"
                    else:
                        x["equity_in"], x["_eq_tags"] = None, [UNKNOWN]
                        how = "分项科目也没有、这期有借款，股权融资所得认不出"
                notes.append("%s 财年 %s：股权融资合计科目是 %.0f 百万（比融资现金流 %.0f 还多，像发行额度或累计数），%s" % (fy[0], p, e, c, how))
        if swapped:
            for p, x in vals.items():
                if not x["_eq_tags"] and x.get("debt_in") == 0 and x.get("cff") is not None:
                    x["equity_in"], x["_eq_tags"] = x["cff"], [CFF_PROXY]
        if lookup:
            fill_custom_equity(vals, lookup, notes, fy[0])
            for x in vals.values():
                used_tags.update(t for t in x["_eq_tags"] if "（申报正文" in t)
        for q, prev, cur in (("Q1", None, "Q1"), ("Q2", "Q1", "H1"), ("Q3", "H1", "9M"), ("Q4", "9M", "FY")):
            if cur not in vals or (prev and prev not in vals):
                continue
            a, b = vals[cur], (vals[prev] if prev else None)
            row = {"fy": fy[0], "fp": q, "start": a["_start"] if b is None else F._next_day(b["_end"]), "end": a["_end"],
                   "accn": [a["_accn"]] + ([b["_accn"]] if b else []), "derived": b is not None}
            for k in ("cfo", "cff", "debt_in", "equity_in", "rnd", "employee_in"):
                x, y = a.get(k), (b.get(k) if b else 0.0)
                row[k] = round(x - y, 3) if x is not None and y is not None else None
            # 年初至今的两期一期有股权科目、一期没有（Intellia：全年报了增发所得，前三季度的 10-Q 用别的科目）：相减出来的单季
            # 可能是全年的数。单季现金流说得通（不超过这一季融资活动现金流）才用，否则认不出
            if b is not None and bool(a["_eq_tags"]) != bool(b["_eq_tags"]) and row["equity_in"] is not None:
                if row["cff"] is None or row["equity_in"] > row["cff"] + 1:
                    row["equity_in"] = None
            if UNKNOWN in a["_eq_tags"] or (b is not None and UNKNOWN in b["_eq_tags"]):
                row["equity_in"] = None
            if CFF_PROXY in a["_eq_tags"]:
                row["equity_proxy"] = True
            if a.get("_eq_seen"):
                row["equity_seen"] = a["_eq_seen"]      # 补不上时申报正文里看到的 Proceeds 科目（核对用，不上页面）
            rows.append(row)
    return rows, sorted(used_tags), notes


def balance_extra(facts, ends):
    out = {}
    anchor = F.BALANCE_MAP[[f for f, _ in F.BALANCE_MAP].index("total_assets")][1]
    for end in ends:
        r = facts.pick(anchor, (None, end), "latest")
        if r is None:
            continue
        accn = r[2]
        lti = _pick_in(facts, LTI_TAGS, (None, end), accn)
        pick = lambda tags: _pick_in(facts, tags, (None, end), accn)  # noqa: E731
        sti_v, sti_tag = F.alt_sti(pick)
        sti = (sti_v, sti_tag) if sti_v is not None else None
        sh = facts.pick(SHARES_TAGS, (None, end), "latest", accn)
        debt, debt_tags = F.alt_debt(pick)
        out[end] = {"debt_alt": debt, "debt_alt_tags": debt_tags, "lti": round(lti[0], 3) if lti else None, "lti_tag": lti[1] if lti else None,
                    "sti_alt": round(sti[0], 3) if sti else None, "sti_alt_tag": sti[1] if sti else None,
                    "shares_m": round(sh[0] / 1e6, 3) if sh and sh[1] else None}
    return out


def cover_shares(companyfacts):
    """封面上的流通股数（dei:EntityCommonStockSharesOutstanding），取最近一期；多个类别同一天的相加。"""
    g = ((companyfacts.get("facts") or {}).get("dei") or {}).get("EntityCommonStockSharesOutstanding") or {}
    by_end = {}
    for f in (g.get("units") or {}).get("shares", []):
        if f.get("form") not in F.FORMS:
            continue
        by_end.setdefault((f["end"], f.get("accn")), 0.0)
        by_end[(f["end"], f.get("accn"))] += float(f["val"])
    if not by_end:
        return None
    (end, accn), v = max(by_end.items(), key=lambda kv: kv[0][0])
    return {"date": end, "accn": accn, "shares_m": round(v / 1e6, 3)}


def sec_company(sec, co, tickers_json):
    t = co["sec_ticker"].upper()
    found = [v for v in tickers_json.values() if str(v.get("ticker", "")).upper() == t]
    if not found:
        return {"error": "SEC 代码清单里查不到 %s（可能已退市或被收购）" % t}
    cik = "%010d" % int(found[0]["cik_str"])
    subs = sec.json("https://data.sec.gov/submissions/CIK%s.json" % cik, ttl=0)
    rec = subs.get("filings", {}).get("recent", {})
    since = (dt.date.today() - dt.timedelta(days=3 * 366)).isoformat()
    filings = []
    for i, form in enumerate(rec.get("form") or []):
        d = rec["filingDate"][i]
        if d < since or form not in KEEP_FORMS:
            continue
        accn = rec["accessionNumber"][i]
        doc = rec.get("primaryDocument", [""] * (i + 1))[i]
        filings.append({"form": form, "date": d, "accn": accn, "items": (rec.get("items") or [""] * (i + 1))[i] or "",
                        "desc": (rec.get("primaryDocDescription") or [""] * (i + 1))[i] or "",
                        "url": "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (int(cik), accn.replace("-", ""), doc)})
    forms = {f["form"] for f in filings}
    kind = "10-K" if forms & {"10-Q", "10-K"} else ("20-F" if forms & {"20-F", "6-K"} else None)
    out = {"cik": cik, "sec_name": subs.get("name"), "kind": kind, "filings": filings,
           "fiscal_year_end": subs.get("fiscalYearEnd")}
    if kind != "10-K":
        out["note"] = "不是 10-K / 10-Q 申报人（%s），财务数从财务看板取" % (kind or "近 3 年没有定期报告")
        return out
    # companyfacts 动辄十几 MB：最近 10 天有新的 10-Q / 10-K 才每天重下，否则一周一次（大药企的文件很大，不必天天下）
    last_periodic = max([f["date"] for f in filings if f["form"] in ("10-Q", "10-K", "10-Q/A", "10-K/A")] or ["1900-01-01"])
    fresh = (dt.date.today() - dt.date.fromisoformat(last_periodic)).days <= 10
    cf = sec.json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % cik, ttl=0 if fresh else 6 * 86400)
    facts = F.Facts(cf)
    built = F.build_statements(facts, first_year=FIRST_YEAR)
    out["currency"] = facts.currency
    keep_b = ("fiscal_year", "fiscal_period", "period_end", "cash", "short_term_investments", "cash_and_sti", "total_debt",
              "total_assets", "total_equity", "source")
    bal = [{k: r.get(k) for k in keep_b} for r in built.rows["balance"]]
    ext = balance_extra(facts, [r["period_end"] for r in bal])
    for r in bal:
        r.update(ext.get(r["period_end"], {}))
    out["balance"] = bal
    keep_c = ("fiscal_year", "fiscal_period", "period_start", "period_end", "months", "cfo", "capex", "source")
    out["cashflow"] = [{k: r.get(k) for k in keep_c} for r in built.rows["cashflow"]]
    keep_i = ("fiscal_year", "fiscal_period", "period_end", "months", "revenue", "rnd", "net_income_parent", "shares_diluted")
    out["income"] = [{k: r.get(k) for k in keep_i} for r in built.rows["income"]]
    docs = {f["accn"]: f["url"] for f in filings if f["form"] in ("10-Q", "10-K", "10-Q/A", "10-K/A")}

    def lookup(accn, start, end):
        if accn not in docs:
            return {"hits": [], "seen": [("（申报不在近三年的定期报告清单里）", 0.0)]}
        try:
            html = sec.text(docs[accn], ttl=None)
        except Exception as e:  # noqa: BLE001 —— 正文读不到就不补，照旧提示“没认出”
            return {"hits": [], "seen": [("（正文读不到：%s）" % str(e)[:80], 0.0)]}
        hits, dims = ix_custom_equity(html, start, end), ix_dimension_equity(html, start, end)
        return {"hits": hits, "dims": dims, "seen": [] if hits or dims else ix_proceeds_seen(html, start, end)}

    extra, tags, fin_notes = cash_flow_extra(facts, built.calendar, lookup)
    out["financing_notes"] = fin_notes
    out["financing"] = extra
    out["financing_tags"] = tags
    out["cover_shares"] = cover_shares(cf)
    out["warnings"] = built.warns[:5] + built.errors[:5]
    # 最近一期资产负债表在同一份申报里的全部金额科目（> 0），核对“可用资金”漏没漏科目用
    if bal:
        end = bal[-1]["period_end"]
        anchor = facts.pick(["Assets"], (None, end), "latest")
        if anchor:
            dump = {}
            for tag, periods in facts.by_tag.items():
                for rec in periods.get((None, end), []):
                    if rec[1] == anchor[2] and rec[5] == "money" and rec[3] > 0:
                        dump[tag] = round(rec[3] / 1e6, 3)
            out["bal_dump"] = dict(sorted(dump.items(), key=lambda kv: -kv[1])[:60])
    # 最近一份定期报告的原话
    periodic = [f for f in filings if f["form"] in ("10-Q", "10-K")]
    texts = []
    for f in sorted(periodic, key=lambda f: f["date"], reverse=True)[:2]:
        try:
            body = plain_text(sec.text(f["url"], ttl=None))
        except Exception as e:  # noqa: BLE001 —— 正文读不到不影响数字
            texts.append({"form": f["form"], "date": f["date"], "url": f["url"], "error": str(e)[:200]})
            continue
        texts.append({"form": f["form"], "date": f["date"], "url": f["url"],
                      "runway": sentences_with(body, RUNWAY_RE) or sentences_with(body, RUNWAY_RE2),
                      "doubt": sentences_with(body, DOUBT_RE, limit=3),
                      "post": sentences_with(body, POST_RE, limit=14, width=600)})
    out["texts"] = texts
    return out


# ---------------- 行情 ----------------
def _http(url, timeout=20, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0 (pharma-dashboard funding layer; daily)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def stooq_history(symbol, years=3):
    raw = _http("https://stooq.com/q/d/l/?s=%s&i=d" % symbol).decode("utf-8", "replace")
    if not raw.startswith("Date"):
        raise RuntimeError("stooq 没有返回数据：%s" % raw[:80])
    since = (dt.date.today() - dt.timedelta(days=years * 366)).isoformat()
    rows = [r for r in csv.DictReader(io.StringIO(raw)) if r.get("Date", "") >= since and r.get("Close")]
    return [[r["Date"], round(float(r["Close"]), 4)] for r in rows]


def tencent_quote(symbol):
    raw = _http("https://qt.gtimg.cn/q=%s" % symbol).decode("gbk", "replace")
    m = re.search(r'="([^"]*)"', raw)
    if not m or "~" not in m.group(1):
        raise RuntimeError("腾讯行情没有返回数据：%s" % raw[:80])
    return m.group(1).split("~")


def tencent_history(symbol, n=760):
    raw = _http("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,qfq" % (symbol, n)).decode("utf-8", "replace")
    d = json.loads(raw).get("data", {}).get(symbol, {})
    k = d.get("qfqday") or d.get("day") or []
    return [[r[0], round(float(r[2]), 4)] for r in k if len(r) > 2]


MIN_HISTORY = 20         # 少于这么多个交易日、又有别的写法出错时，不当成取到了日线
HISTORY_TRIES = 2        # 日线接口偶尔整批返回 501（2026-12-16 晚 85 家取不到），隔几秒再试一次
KEEP_HISTORY_DAYS = 7    # 还取不到时沿用上次取到的日线，但那份日线最多是这么多天前取的（再旧就当没有：日线停得太早会被当成停牌）


def keep_history(out, old, today=None):
    """这次日线没取到：上次的原始记录里有、而且是近几天取的，就沿用，并记下是哪天取的。
    按“哪天取的”算，不按日线最后一天：停牌的股票（微创医疗）日线本来就停在几个月前，照样沿用。"""
    if out.get("history") or not old or not old.get("history"):
        return out
    today = today or dt.date.today()
    fetched = (old.get("history_kept") or {}).get("fetched") or old.get("fetched")
    if not fetched or (today - dt.date.fromisoformat(fetched)).days > KEEP_HISTORY_DAYS:
        return out
    out["history"], out["history_symbol"] = old["history"], old.get("history_symbol")
    out["history_kept"] = {"fetched": fetched, "last": old["history"][-1][0]}
    return out


def prices(co, old=None, sleep=time.sleep):
    """腾讯行情（免费、第三方）：现价、总市值和日线。美股代码写成 usXXXX，日线要带交易所后缀（.OQ 纳斯达克 / .N 纽交所）。
    old 是上次的行情记录：日线这次取不到时沿用（keep_history）。"""
    q = co["quote"]
    sym = "us" + q[:-3].upper() if q.endswith(".us") else q
    out = {"symbol": sym, "fetched": dt.date.today().isoformat(), "source": "腾讯行情"}
    try:
        out["quote_fields"] = tencent_quote(sym)
    except (urllib.error.HTTPError, urllib.error.URLError, RuntimeError, ValueError) as e:
        out["error"] = str(e)[:200]
        return out
    tries = [sym] if not sym.startswith("us") else [sym + ".OQ", sym + ".N", sym + ".AM", sym]
    if sym.startswith("us") and len(out["quote_fields"]) > 2 and "." in out["quote_fields"][2]:
        tries.insert(0, "us" + out["quote_fields"][2])
    best = None
    for attempt in range(HISTORY_TRIES):
        failed = False
        for t in tries:
            try:
                h = tencent_history(t)
            except Exception as e:  # noqa: BLE001
                out["history_error"], failed = str(e)[:200], True
                continue
            if h and (best is None or len(h) > len(best[0])):
                best = (h, t)
            if h and len(h) >= MIN_HISTORY:
                break
        # 正确的代码写法出错时，别的交易所后缀可能只回一天的数（2026-12-16 晚 usNVS.AM 只有当天一条），不能当成日线
        if best and (len(best[0]) >= MIN_HISTORY or not failed):
            out["history"], out["history_symbol"] = best
            out.pop("history_error", None)
            return out
        if not failed:          # 接口正常、只是没有这只股票的日线，再试也一样
            break
        if attempt + 1 < HISTORY_TRIES:
            sleep(3)
    keep_history(out, old)
    if not out.get("history") and best:     # 没有可沿用的，几天的数也比没有强（现价、停牌判断还用得上）
        out["history"], out["history_symbol"] = best
    return out


def fx_rates():
    """汇率：欧洲央行每日参考汇率（官方、免费，以欧元计价），换算成 美元兑人民币、美元兑港币。"""
    url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
    try:
        raw = _http(url).decode("utf-8", "replace")
    except (urllib.error.HTTPError, urllib.error.URLError) as e:
        return {"error": str(e)[:200]}
    day = re.search(r"time=['\"](\d{4}-\d\d-\d\d)['\"]", raw)
    rate = dict(re.findall(r"currency=['\"]([A-Z]{3})['\"]\s+rate=['\"]([\d.]+)['\"]", raw))
    if not day or not {"USD", "CNY", "HKD"} <= set(rate):
        return {"error": "欧洲央行汇率格式不认识"}
    usd = float(rate["USD"])
    src = {"date": day.group(1), "source": "欧洲央行参考汇率", "url": url}
    # 1 美元合多少该币种（欧元按 1 / 欧元兑美元）；页面和市值换算用
    per_usd = {c: round(float(v) / usd, 6) for c, v in rate.items()}
    per_usd["EUR"], per_usd["USD"] = round(1 / usd, 6), 1.0
    return {"usdcny": dict(src, rate=round(float(rate["CNY"]) / usd, 5)), "usdhkd": dict(src, rate=round(float(rate["HKD"]) / usd, 5)),
            "per_usd": dict(src, rates=per_usd)}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    only = set(argv[argv.index("--only") + 1:]) if "--only" in argv else None
    sec = SEC(cache_dir=os.path.join(ROOT, "agent", ".cache", "sec"), min_interval=0.25, retries=4)
    tickers_json = None
    changed, report = 0, []
    for co in load_universe():
        if only and co["id"] not in only:
            continue
        rec = {"id": co["id"], "collected": dt.date.today().isoformat()}
        if co.get("sec_ticker"):
            try:
                if tickers_json is None:
                    tickers_json = sec.json(TICKERS_URL, ttl=86400)
                rec["sec"] = sec_company(sec, co, tickers_json)
            except (SecError, urllib.error.URLError, ValueError, KeyError) as e:
                rec["sec"] = {"error": str(e)[:300]}
        path = os.path.join(RAW, co["id"].replace(".", "_") + ".json")
        old = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None
        rec["price"] = prices(co, (old or {}).get("price"))
        if old:
            rec["collected"] = old.get("collected") if {k: v for k, v in old.items() if k != "collected"} == \
                {k: v for k, v in rec.items() if k != "collected"} else rec["collected"]
        changed += _write(path, rec)
        s = rec.get("sec") or {}
        report.append("%-10s sec=%s bal=%d fin=%d text=%s price=%s" % (
            co["id"], s.get("error") or s.get("kind") or "-", len(s.get("balance") or []), len(s.get("financing") or []),
            sum(len(t.get("runway") or []) for t in s.get("texts") or []), rec["price"].get("error") or "%d%s" % (len(rec["price"].get("history") or []),
                                                    "（日线没取到，沿用 %s 取的）" % rec["price"]["history_kept"]["fetched"] if rec["price"].get("history_kept") else "")))
    if not only:
        changed += _write(os.path.join(RAW, "_fx.json"), {"fx": fx_rates()})
    print("\n".join(report))
    print("changed", changed)


if __name__ == "__main__":
    main()
