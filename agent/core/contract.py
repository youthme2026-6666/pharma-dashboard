"""出图规格（page/contract.json）的核对：每张图、每张表该有的数在不在、该填满的格子满不满。

以前的三道关只查一半：入库前只查“比上次少没少”，出页时没数据就整块不生成，发布前只查“不该出现的有没有出现”。
从第一天就空着的格子因此一直没人知道。这里补上另一半，三处都用同一份规格：

- 入库前（agent/core/run.py 的 apply）：新数据带来规格里不许有的新空格，这家公司这次不写入，留用上一版，别的公司照常。
- 出页时（agent/core/site.py）：每家公司核对一遍，结果写进 _site/audit/contract.json。
- 发布前（python3 -m agent.core.contract _site）：拦下一类的缺口如果不在欠账单里，退出码为 1，不部署。

欠账单 page/contract_debts.json 是现在已经缺着的，只能减少：新缺口不会自动加进去；补上了的用 --shrink 划掉。
预警一类（落后、粒度不够、空着没写原因、没连上、没有中文）只报告，和欠账单比多了几处。

    python3 -m agent.core.contract _site                     # 发布前核对
    python3 -m agent.core.contract _site --company bmy       # 只看一家，逐条列出
    python3 -m agent.core.contract _site --shrink            # 补上了的从欠账单划掉
    python3 -m agent.core.contract _site --baseline          # 第一次建欠账单（已有时拒绝）

只用标准库。
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, OrderedDict, defaultdict

from .page_contents import PHARMA

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC = os.path.join(ROOT, "page", "contract.json")
DEBTS = os.path.join(ROOT, "page", "contract_debts.json")
QS, HS = ("Q1", "Q2", "Q3", "Q4"), ("H1", "H2")
ALL = "全部"
# 一格的状态：有、空（必须填满）、空（没写原因）、空（有原因）、空（允许）、不适用
OK, MISS, ASK, WHY, FREE, NA = "1", "0", "?", "x", "-", " "


def load(path=SPEC):
    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=OrderedDict)


def load_debts(path=DEBTS):
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)["items"]


def num(v):
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------- 期间 ----------

def label(r):
    fp = r["fiscal_period"]
    return str(r["fiscal_year"]) + ("" if fp == "FY" else fp)


def grain(p):
    return "FY" if len(p) == 4 else p[4]


def finest(labels):
    got = {grain(p) for p in labels}
    return "Q" if "Q" in got else "H" if "H" in got else "FY" if got else None


def _order(p):
    return (p[:4], p[5:] or "9")


def runs(periods, universe):
    """连续的期间写成区间：2021Q1–2022Q4、2024Q1。universe 是应有的全部期间，按先后排。"""
    pos = {p: i for i, p in enumerate(universe)}
    out, cur = [], []
    for p in sorted(periods, key=lambda x: pos.get(x, 10 ** 6)):
        if cur and pos.get(p, -9) == pos.get(cur[-1], -99) + 1:
            cur.append(p)
        else:
            if cur:
                out.append(cur)
            cur = [p]
    if cur:
        out.append(cur)
    return "、".join(c[0] if len(c) == 1 else "%s–%s" % (c[0], c[-1]) for c in out)


# ---------- 公司类型 ----------

def trailing_revenue(income):
    """近四季（或两个半年、或最近一个全年）的营收。"""
    by = defaultdict(list)
    for r in income:
        by[r["fiscal_period"][0] if r["fiscal_period"] != "FY" else "FY"].append(r)
    for g, n in (("Q", 4), ("H", 2), ("FY", 1)):
        rows = sorted(by.get(g, []), key=lambda r: r["period_end"])[-n:]
        if len(rows) == n:
            return sum(num(r.get("revenue")) or 0 for r in rows)
    return 0


def types_of(co, income, products=(), funding=None):
    rev = trailing_revenue(income)
    floor = 1000 if (co.get("currency") or "") in ("CNY", "HKD", "DKK") else 500
    cats = set(co.get("categories") or [])
    pharma = bool(cats & PHARMA)
    src = {"hkex": "港股", "cninfo": "A股"}.get(co.get("source"), "SEC")
    have = {ALL, src, "药企" if pharma else "非药企"}
    have |= {zh for c, zh in (("devices", "器械"), ("supply_chain", "CRO与工具"), ("computing", "计算")) if c in cats and not pharma}
    if rev > 0:
        have.add("有营收")
    have.add("营收成规模" if rev >= floor else "营收还小" if rev > 0 else "还没有营收")
    last = sorted(income, key=lambda r: r["period_end"])[-4:]
    sells = any(num(r.get("cost_of_sales")) for r in last)          # 利润表有营业成本：在卖东西，不只是合作收入
    if pharma and (rev >= floor or sells or product_table(products)):
        have.add("有上市产品")
    if funding and not funding.get("self_funded"):
        have.add("非自给")
    return have


def applies(when, types):
    return not when or any(w in types for w in when.split("或"))


def level_of(item, types):
    """这一项对这类公司的要求。soften：对某类公司放宽成“可以空，要写原因”。"""
    for x in item.get("soften", []):
        if applies(x["when"], types):
            return x["level"]
    return item["level"]


# ---------- 核对 ----------

class Check:
    """一家公司的核对。add() 记问题，cell() 记格子。结果给发布前核对、欠账单和校验台用。"""

    def __init__(self, spec, co, types):
        self.spec, self.co, self.types = spec, co, types
        self.cards, self.findings = OrderedDict(), []
        self.reasons = [r for r in spec.get("reasons", []) if r["company"] == co["id"]]
        for f in (f for c in spec["cards"] for k in ("fields", "rows", "slots") for f in c["grid"].get(k, [])):
            if "level" not in f:
                raise ValueError("出图规格里 %s 没写 level" % f.get("f"))

    def reason(self, card, field, period=None):
        for r in self.reasons:
            if r["card"] in (card, "*") and r["field"] == field and (not r.get("periods") or period in r["periods"]):
                return r["why"]
        return None

    def begin(self, card, cols):
        self.cards[card["id"]] = {"cols": list(cols), "rows": []}

    def row(self, card, f, zh, level, states, notes=None):
        r = {"f": f, "zh": zh, "level": level, "s": "".join(states)}
        if notes:
            r["notes"] = notes
        self.cards[card["id"]]["rows"].append(r)

    def add(self, card, kind, field, zh, periods, universe, text=None):
        periods = list(periods)
        self.findings.append({"card": card["id"], "kind": kind, "field": field, "zh": zh, "periods": periods,
                              "block": self.spec["kinds"][kind]["block"], "echo": card.get("echo"),
                              "open": bool(periods and universe and periods[-1] == universe[-1]),
                              "text": text or "%s %s" % (zh, runs(periods, universe))})


def _expected(income, spec_from, recent_years=None):
    """这家公司应有的期间：按利润表最细的粒度，从第一期到最新一期一期不缺。"""
    got = sorted({label(r) for r in income}, key=_order)
    g = finest(got)
    if not g:
        return [], None
    mine = [p for p in got if grain(p) == g]
    fps = {"Q": QS, "H": HS, "FY": ("",)}[g]
    first, last = mine[0], mine[-1]
    out = []
    for y in range(int(first[:4]), int(last[:4]) + 1):
        for fp in fps:
            p = "%d%s" % (y, fp)
            if _order(first) <= _order(p) <= _order(last):
                out.append(p)
    return out, g


def _table(chk, card, rows, periods, scope):
    """期间 × 科目。rows：{期间: 行}。"""
    g = card["grid"]
    # 第一年往往只有年报（补录从那一年的年报开始）：这张表自己的第一期之前、同一财年内的季度不算断档
    first = next((i for i, p in enumerate(periods) if p in rows), 0)
    if 0 < first < 4 and periods[0][:4] == periods[first][:4]:
        periods = periods[first:]
    cols = periods
    if scope == "latest":
        cols = periods[-1:]
    elif scope == "latest_yoy" and periods:
        prior = str(int(periods[-1][:4]) - 1) + periods[-1][4:]
        cols = [p for p in (prior, periods[-1]) if p in periods]
    chk.begin(card, cols)
    used = [dict(f, level=level_of(f, chk.types)) for f in g["fields"] if applies(f.get("when"), chk.types)]
    gone = [p for p in cols if p not in rows]
    must = any(f["level"] == "must" for f in used)
    if gone and must:
        chk.add(card, "absent" if len(gone) == len(cols) else "gap", "*", "整期没有", gone, periods)
    # 整张图都是可空的（价格、销量、汇率）：一期都没有时只说一句，不按科目各说一遍
    empty = not must and not any(num((rows.get(p) or {}).get(f["f"])) is not None for p in cols for f in used)
    for f in used:
        states, blank, notes = [], [], {}
        # 公司还小、这一行从来没有或后来才有：产品没上市，报表上没有这一行
        filled = [p for p in periods if num((rows.get(p) or {}).get(f["f"])) is not None]
        start = filled[0] if filled else None
        for p in cols:
            r = rows.get(p)
            if r is not None and num(r.get(f["f"])) is not None:
                states.append(OK)
                continue
            why = chk.reason(card["id"], f["f"], p)
            for ok in f.get("blank_ok", []):
                if r is None:
                    continue
                if (ok.get("basis") and r.get("basis") == ok["basis"]) or ok.get("when") in chk.types or \
                        (ok.get("blank_too") and num(r.get(ok["blank_too"])) is None) or \
                        (ok.get("before_first") and "营收成规模" not in chk.types and (start is None or _order(p) < _order(start))):
                    why = why or ok["why"]
            if why:
                states.append(WHY)
                notes[p] = why
            elif f["level"] == "must":
                states.append(MISS)
                if r is not None:
                    blank.append(p)
            elif f["level"] == "why":
                states.append(ASK)
                if r is not None or not must:
                    blank.append(p)
            else:
                states.append(FREE)
        chk.row(card, f["f"], f["zh"], f["level"], states, notes)
        if blank and not empty:
            chk.add(card, "blank" if f["level"] == "must" else "reason", f["f"], f["zh"], blank, periods)
    if empty and cols and not chk.reason(card["id"], "*"):
        chk.add(card, "reason", "*", "、".join(f["zh"] for f in used), cols, periods, "%s 一期都没有" % "、".join(f["zh"] for f in used))


def _axis_periods(segments, axes):
    return {label(r) for r in segments if r.get("axis") in axes and num(r.get("value")) is not None}


def _want(chk, periods, g, have):
    """收入拆分应有的期间。SEC 公司和利润表同一粒度；港股按半年，A 股按半年（季报不拆产品、地区）。
    只有更粗的粒度时返回更粗的那一套，并说明粒度不够。返回 (期间, 粒度, 应有的粒度)。"""
    need = g if "SEC" in chk.types else ("H" if g in ("Q", "H") else g)
    years = sorted({p[:4] for p in periods})
    if "SEC" not in chk.types:
        years = years[-3:]
    hg = finest(have)
    use = need if hg in (None, need, "Q") else hg
    if use == "FY":
        done = [y for y in years if y + {"Q": "Q4", "H": "H2"}.get(g, "") in periods]
        return done, "FY", need
    if need == "H" and g == "Q":
        out = []
        for y in years:
            out += [y + h for h, q in (("H1", "Q2"), ("H2", "Q4")) if y + q in periods]
        return out, "H", need
    return [p for p in periods if p[:4] in years], need, need


GRAIN_ZH = {"Q": "季度", "H": "半年", "FY": "全年"}


def _covered(p, have):
    """一期有没有数：原样有，或者能由更细、更粗的期间直接相加减出来（下半年 = 全年 − 上半年）。"""
    if p in have:
        return True
    if len(p) > 4 and p[4] == "H":
        if all(p[:4] + q in have for q in (QS[:2] if p[5] == "1" else QS[2:])):
            return True
        return p[5] == "2" and p[:4] in have and p[:4] + "H1" in have
    if len(p) == 4:
        return all(p + q in have for q in QS) or all(p + h in have for h in HS)
    return False


def _axis_row(chk, card, spec_row, have, periods, g, scope):
    want, got_g, need = _want(chk, periods, g, have)
    zh, f, must = spec_row["zh"], spec_row["f"], level_of(spec_row, chk.types) == "must"
    if scope == "latest":
        want = want[-1:]
    hit = [p for p in want if _covered(p, have)]
    miss = [p for p in want if p not in hit]
    notes = {p: chk.reason(card["id"], f, p) for p in miss}
    notes = {p: w for p, w in notes.items() if w}
    miss = [p for p in miss if p not in notes]
    states = {p: OK if p in hit else WHY if p in notes else MISS if must else ASK for p in want}
    if not have:
        if miss:
            chk.add(card, "absent" if must else "reason", f, zh, miss, want, "%s 一期都没有" % zh)
    else:
        if got_g == "FY" and need != "FY" and scope != "latest":
            chk.add(card, "grain", f, zh, [], want, "%s 只有全年，没有%s" % (zh, GRAIN_ZH[need]))
        tail = []
        while miss and want and miss[-1] == want[-1 - len(tail)]:
            tail.append(miss.pop())
        coarse = [] if "SEC" in chk.types else [p for p in miss + tail if len(p) > 4 and p[:4] in have]
        if coarse:                                     # 港股、A 股有的公司只在年报拆：全年有，上下半年没有
            miss, tail = [p for p in miss if p not in coarse], [p for p in tail if p not in coarse]
            states.update({p: ASK for p in coarse})
            chk.add(card, "grain", f, zh, sorted(coarse, key=_order), want, "%s 只有全年：%s" % (zh, "、".join(sorted({p[:4] for p in coarse}))))
        if tail:
            states.update({p: ASK for p in tail})      # 比利润表晚到，只预警
            chk.add(card, "stale", f, zh, tail[::-1], want, "%s 停在 %s，报表已到 %s" % (
                zh, max((p for p in have if grain(p) == got_g or got_g == "H"), key=_order, default="—"), periods[-1]))
        if miss:
            chk.add(card, "gap" if must else "reason", f, zh, miss, want)
    return want, states, notes


def _axis(chk, card, income_by, segments, periods, g):
    scope = card["grid"].get("scope")
    rows, cols = [], []
    # 分部、地区至少要有一种；有了一种，另一种空着只预警（德康医疗只有一条产品线，只按地区拆）
    have_any = [sr["f"] for sr in card["grid"]["rows"] if sr.get("axes") and _axis_periods(segments, sr["axes"])]
    for sr in card["grid"]["rows"]:
        if sr.get("axes") and sr["f"] not in have_any and have_any:
            sr = dict(sr, level="why")
        if sr["f"] == "revenue":
            want = periods
            states = {p: OK if num((income_by.get(p) or {}).get("revenue")) is not None else MISS for p in want}
            first = next((i for i, p in enumerate(want) if states[p] == OK), 0)
            states.update({p: NA for p in want[:first]})             # 第一笔营收之前
            bad = [p for p in want if states[p] == MISS]
            if bad:
                chk.add(card, "blank", "revenue", sr["zh"], bad, want)
            rows.append((sr, want, states, {}))
        else:
            want, states, notes = _axis_row(chk, card, sr, _axis_periods(segments, sr["axes"]), periods, g, scope)
            rows.append((sr, want, states, notes))
        cols = sorted(set(cols) | set(rows[-1][1]), key=_order)
    chk.begin(card, cols)
    for sr, want, states, notes in rows:
        chk.row(card, sr["f"], sr["zh"], level_of(sr, chk.types), [states.get(p, NA) for p in cols], notes)


def product_table(rows):
    """{产品: {期间: 金额}}，只收单个产品（不收业务线、收入类型、余额、多品牌合计）。"""
    out = OrderedDict()
    for r in rows:
        if r.get("placeholder") or (r.get("kind") or "product") != "product" or num(r.get("total")) is None:
            continue
        out.setdefault(r["product"], {})[str(r["quarter"])] = num(r["total"])
    return out


def main_products(card, table, periods, revenue, axis_last):
    """近四季占营收 5% 以上或排前 10 的单个产品。返回 [(产品, 近一年收入)]，大的在前。"""
    m = card["main"]
    sums = {}
    for p, by in table.items():
        g = finest(by)
        n = {"Q": 4, "H": 2, "FY": 1}[g]
        window = [x for x in axis_last if grain(x) == g][-n:]
        v = sum(by.get(x) or 0 for x in window)
        if v > 0:
            sums[p] = v
    top = sorted(sums.items(), key=lambda kv: -kv[1])
    return [kv for i, kv in enumerate(top) if i < m["top"] or (revenue and kv[1] / revenue >= m["share"])]


def _products(chk, card, prows, periods, g):
    """产品 × 期间。整期没有拆分算断档；一个产品中间断了算空格；后来不再单列的不算（公司并进了其他）。"""
    table = product_table(prows)
    axis_all = {str(r["quarter"]) for r in prows if not r.get("placeholder") and num(r.get("total")) is not None}
    have = {p for by in table.values() for p in by}
    scope = card["grid"].get("scope")
    if not table:
        want, _, _ = _want(chk, periods, g, axis_all)
        if scope == "latest":
            want = want[-1:]
        chk.begin(card, want)
        why = chk.reason(card["id"], "*")
        lv = level_of(card["grid"], chk.types)
        chk.row(card, "*", "单个产品", lv, [WHY if why else MISS if lv == "must" else ASK] * len(want), {p: why for p in want} if why else None)
        if not why:
            chk.add(card, "absent" if lv == "must" else "reason", "*", "单个产品", want, want,
                    "没有单个产品的收入，只有业务线或收入类型" if axis_all else "没有产品收入")
        return table, []
    sr = {"f": "*", "zh": "整期有产品拆分", "level": level_of(card["grid"], chk.types)}
    want, states, notes = _axis_row(chk, card, sr, have, periods, g, scope)
    chk.begin(card, want)
    chk.row(card, "*", sr["zh"], sr["level"], [states[p] for p in want], notes)
    seen = sorted(have, key=_order)
    for name, by in table.items():
        mine = [p for p in want if _covered(p, by)]
        if not mine:
            continue
        a, b = want.index(mine[0]), want.index(mine[-1])
        s, blank, nt = [], [], {}
        for i, p in enumerate(want):
            if p in mine:
                s.append(OK)
            elif i < a or i > b:
                s.append(NA)                                     # 还没上市，或公司不再单列
            elif states[p] != OK:
                s.append(NA)                                     # 整期没有拆分，上面一行已经记了
            else:
                why = chk.reason(card["id"], name, p)
                s.append(WHY if why else MISS)
                if why:
                    nt[p] = why
                else:
                    blank.append(p)
        chk.row(card, name, name, "must", s, nt)
        if blank:
            chk.add(card, "blank", name, name, blank, want)
        if scope != "latest" and b == len(want) - 2 and states[want[-1]] == OK and not chk.reason(card["id"], name, want[-1]):
            chk.add(card, "dropped", name, name, [want[-1]], want, "%s 上一期有，%s 没有" % (name, want[-1]))
    return table, seen


def _slots(chk, card, table, seen, prows, periods, revenue, facts):
    """主要产品 × 该有的信息。facts(产品) 返回 {slot: 值或数目}。"""
    slots = card["grid"]["slots"]
    chk.begin(card, [s["zh"] for s in slots])
    mains = main_products(card, table, periods, revenue, seen)
    if not mains:                                     # 没有单个产品，这张图出不来；缺口记在产品热力图，这里只标出来
        heat = next((f for f in chk.findings if f["card"] == "heat" and f["field"] == "*" and not f["echo"]), None)
        must = bool(heat and heat["block"])
        chk.row(card, "*", "单个产品", "must" if must else "why", [MISS if must else ASK] * len(slots))
        chk.add(dict(card, echo="heat"), "absent" if must else "reason", "*", "单个产品", [], [], "没有单个产品的收入，这张图出不来")
    lack = defaultdict(list)
    split = {r["product"] for r in prows if num(r.get("us")) is not None and num(r.get("intl")) is not None}
    for name, v in mains:
        got = facts(name) if facts else {}
        got["curve"] = len(table[name])
        got["split"] = 1 if name in split else 0
        states, notes = [], {}
        for s in slots:
            if got.get(s["f"]):
                states.append(OK)
                continue
            why = chk.reason(card["id"], s["f"]) or chk.reason(card["id"], name + "." + s["f"])
            if why:
                states.append(WHY)
                notes[s["zh"]] = why
            else:
                states.append({"must": MISS, "why": ASK, "free": FREE}[s["level"]])
                if s["level"] != "free":
                    lack[s["f"]].append(name)
        chk.row(card, name, name, "must", states, notes)
        chk.cards[card["id"]]["rows"][-1].update(v=round(v, 1), n={s["f"]: got.get(s["f"]) for s in slots if got.get(s["f"])})
    for s in slots:
        names = lack.get(s["f"])
        if names:
            kind = "link" if s.get("link") else "reason"
            chk.add(card, kind, s["f"], s["zh"], names, names, "%s：%d 个主要产品没有（%s%s）" % (
                s["zh"], len(names), "、".join(names[:4]), "等" if len(names) > 4 else ""))


def _figures(chk, card, fund):
    chk.begin(card, ["最新"])
    used = [f for f in card["grid"]["fields"] if applies(f.get("when"), chk.types)]
    if not fund:
        chk.add(card, "absent", "*", "整块没有", ["最新"], ["最新"], "资金层没有这家公司")
    for f in used:
        why = chk.reason(card["id"], f["f"])
        ok = fund and fund.get(f["f"]) not in (None, "")
        chk.row(card, f["f"], f["zh"], f["level"], [OK if ok else WHY if why else MISS if f["level"] == "must" else ASK if f["level"] == "why" else FREE],
                {"最新": why} if why and not ok else None)
        if fund and not ok and not why and f["level"] != "free":
            chk.add(card, "blank" if f["level"] == "must" else "reason", f["f"], f["zh"], ["最新"], ["最新"], "%s 没有" % f["zh"])


REAL = ("获批", "临床")


def real_date(e):
    """事件日期是决定日、公布日、公告日，不是管线表或年报的披露日。"""
    b = e.get("basis") or ""
    return not (b.startswith("管线披露") or b.startswith("证券申报") or b.startswith("报告发布"))


def _events(chk, card, events, today):
    since = "%04d%s" % (int(today[:4]) - 2, today[4:])
    near = [e for e in events if (e.get("date") or "") >= since]
    body = [e for e in near if e.get("type") not in ("财报披露", "融资", "重大事项", "业绩说明")]
    drug = [e for e in body if e.get("type") in ("获批", "申报", "临床", "管线", "定价与可及")]
    val = {"approval": sum(1 for e in near if e.get("type") == "获批" and real_date(e)),
           "clinical": sum(1 for e in near if e.get("type") == "临床" and real_date(e)),
           "deal": sum(1 for e in near if e.get("type") in ("并购", "合作"))}
    zh = re.compile(r"[一-鿿]")
    # “管线列示已获批 · 英文适应症”：前半句是模板，适应症还是英文，按没有中文算
    plain = [re.sub(r"^管线列示[^·]*· ", "", e.get("title") or "") for e in body]
    val["linked"] = (sum(1 for e in drug if e.get("product")) / len(drug)) if drug else None
    val["chinese"] = (sum(1 for t in plain if zh.search(t)) / len(plain)) if plain else None
    chk.begin(card, ["近两年"])
    for f in card["grid"]["fields"]:
        if not applies(f.get("when"), chk.types):
            continue
        v, low = val[f["f"]], f.get("min")
        ok = v is not None and (v >= low if low else v > 0) or (low and v is None)
        why = None if ok else chk.reason(card["id"], f["f"])
        chk.row(card, f["f"], f["zh"], f["level"], [OK if ok else WHY if why else MISS if f["level"] == "must" else ASK if f["level"] == "why" else FREE],
                {"近两年": why} if why else None)
        chk.cards[card["id"]]["rows"][-1]["v"] = None if v is None else round(v, 3)
        if not ok and not why and f["level"] != "free":
            kind = "lang" if f["f"] == "chinese" else "link" if f["f"] == "linked" else "reason"
            chk.add(card, kind, f["f"], f["zh"], ["近两年"], ["近两年"], "%s：%s" % (
                f["zh"], "没有" if v in (None, 0) else "%d%%，要 %d%%" % (round(v * 100), round(low * 100)) if low else v))


TABLE_SOURCES = ("income", "balance", "cashflow")


# ---------- 建站时：把每家公司页面实际用的数据交进来，核对并写出结果 ----------

class Library:
    """产品能连到的信息：通用名、中文名、适应症、靶点、下一个节点、同类药。全部来自仓库里已有的模块，不新造。"""

    def __init__(self, root, catalog, feed=None):
        self.catalog, self.info, self.next, self.sold = catalog, {}, defaultdict(int), defaultdict(set)
        feed = feed or {}
        for d in (feed.get("drugs") or {}).values():
            if d.get("mid"):
                x = self._of(d["mid"])
                x["ind"] |= {i[0] for i in d.get("i") or []}
                x["target"] |= set(d.get("tg") or [])
                if re.search(r"[一-鿿]", d.get("n") or ""):
                    x["zh"] = True
        path = os.path.join(root, "disease_pyramid", "data", "drugs.json")
        if os.path.isfile(path) and catalog:
            with open(path, encoding="utf-8") as f:
                for d in json.load(f):
                    mid = catalog.maps.get("pyramid_drugs", {}).get(d["id"])
                    if mid:
                        x = self._of(mid)
                        x["ind"] |= {i["dis"] for i in d.get("inds") or [] if i.get("dis")}
                        x["target"] |= set(d.get("targets") or [])
        ids = {k: d.get("mid") for k, d in (feed.get("drugs") or {}).items()}
        for e in feed.get("events") or []:
            if not e.get("past") and e.get("cat") in ("read", "reg", "acc") and ids.get(e.get("drug")):
                self.next[ids[e["drug"]]] += 1
        for ident, r in (catalog.sales if catalog else {}).items():
            if r.get("sub"):
                self.sold[r["sub"]].add(ident.split("/")[0])

    def _of(self, mid):
        return self.info.setdefault(mid, {"ind": set(), "target": set(), "zh": False})

    def peers(self, sub):
        x = self.info.get(sub)
        if not x:
            return 0
        return sum(1 for s in self.sold if s != sub and s in self.info and
                   (self.info[s]["ind"] & x["ind"] or self.info[s]["target"] & x["target"]))

    def facts(self, cid, names, events):
        """返回函数：产品名 → 各栏有没有。names 是公司页的 {成员编号: 显示名}。"""
        from .company_modules import details
        from .pagedata import clean_name
        by = {}
        for member, it in (details(self.catalog, cid).items() if self.catalog else ()):
            for n in [names.get(member)] + list(it["names"]):
                if n:
                    by.setdefault(clean_name(n), it)
        zh = re.compile(r"[一-鿿]")

        def get(name):
            it = by.get(clean_name(name)) or {}
            sub = it.get("sub") if it.get("product") else None
            x = self.info.get(sub) or {}
            mine = [e for e in events if name in (e.get("product") or "").split("、")]
            return {"inn": int(bool(sub)), "zh": int(bool(x.get("zh") or zh.search(name) or any(zh.search(a[0]) for a in it.get("aliases") or []))),
                    "ind": len(x.get("ind") or ()), "target": len(x.get("target") or ()), "event": len(mine),
                    "approval": sum(1 for e in mine if e.get("type") == "获批" and real_date(e)),
                    "next": self.next.get(sub, 0) if sub else 0, "peer": self.peers(sub) if sub else 0}
        return get


def evaluate_site(root, inputs, out_dir, today, catalog=None):
    """inputs：[(公司, {rows, prows, pv, fund, events, names})]。写 <网站>/audit/contract.json，返回 {公司: Check}。"""
    spec = load()
    feed = {}
    path = os.path.join(out_dir, "catalyst", "catalysts.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            feed = json.load(f)
    lib = Library(root, catalog, feed)
    out = OrderedDict()
    for co, x in inputs:
        out[co["id"]] = evaluate(spec, co, x["rows"], x["prows"], x["pv"], x["fund"], x["events"],
                                 lib.facts(co["id"], x.get("names") or {}, x["events"]), today)
    os.makedirs(os.path.join(out_dir, "audit"), exist_ok=True)
    data = {"today": today, "companies": [
        {"id": c, "name": k.co["name_zh"], "en": k.co["name_en"], "source": k.co["source"], "types": sorted(k.types), "latest": k.latest,
         "cards": k.cards, "findings": k.findings} for c, k in out.items()]}
    with open(os.path.join(out_dir, "audit", "contract.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return out


def evaluate(spec, co, rows, prows=None, pv=None, fund=None, events=None, facts=None, today="", only_data=False):
    """核对一家公司。rows：统一格式的 income、balance、cashflow、segments；prows、pv：页面用的产品行、价量行。
    only_data=True 是入库前用的：只看三张报表、收入拆分和产品收入；事件、药名、行情要等出页时。"""
    income = rows["income"]
    fund = fund or None
    chk = Check(spec, co, types_of(co, income, prows or (), fund))
    periods, g = _expected(income, None)
    by = {n: {label(r): r for r in rows.get(n) or []} for n in TABLE_SOURCES}
    for p, r in list(by["balance"].items()):               # 期末是同一天：全年 = 第四季度末 = 下半年末，上半年 = 第二季度末
        for q in {"": ("Q4", "H2"), "H1": ("Q2",), "Q2": ("H1",), "H2": ("Q4",), "Q4": ("H2",)}.get(p[4:], ()):
            by["balance"].setdefault(p[:4] + q, r)
    half = [p[:4] + {"Q2": "H1", "Q4": "H2"}[p[4:]] for p in periods if p[4:] in ("Q2", "Q4")] if "港股" in chk.types and g == "Q" else None
    by["price_volume"] = {str(r["quarter"]): r for r in pv or [] if r.get("region") in ("Total Revenue", "Worldwide")}
    table, seen = OrderedDict(), []
    for card in spec["cards"]:
        gtype = card["grid"]["type"]
        if not applies(card.get("when") if card.get("when") != ALL else None, chk.types):
            continue
        if only_data and (gtype in ("slots", "figures", "events") or card["grid"].get("source") == "price_volume"):
            continue
        if gtype == "table":
            src = card["grid"]["source"]                    # 港股季报只有利润表，资产负债表、现金流量表按半年要
            _table(chk, card, by[src], half if half and src in ("balance", "cashflow") else periods, card["grid"]["scope"])
        elif gtype == "axis":
            _axis(chk, card, by["income"], rows.get("segments") or [], periods, g)
        elif gtype == "products":
            table, seen = _products(chk, card, prows or [], periods, g)
        elif gtype == "slots":
            _slots(chk, card, table, seen, prows or [], periods, trailing_revenue(income), facts)
        elif gtype == "figures":
            _figures(chk, card, fund)
        elif gtype == "events":
            _events(chk, card, events or [], today)
    chk.latest = periods[-1] if periods else None
    return chk


def key(cid, f):
    return "|".join((cid, f["card"], f["kind"], f["field"]))


def compare(findings, debts):
    """和欠账单比。findings：{公司: [问题]}。返回 (新的拦下项, 新的预警项, 已经补上的 key)。
    同一项多了几期也算新的；少了几期算补上一部分，用 --shrink 收紧。"""
    new_block, new_warn, seen = [], [], {}
    for cid, fs in findings.items():
        for f in fs:
            if f.get("echo"):                # 和另一张图是同一格（最新一期的缺口，逐期那张已经记了），不重复计
                continue
            k = key(cid, f)
            seen[k] = f
            more = f["periods"]
            if k in debts:
                old = debts[k].get("periods", [])
                more = [p for p in more if p not in old and not (debts[k].get("open") and old and _order(p) > _order(old[-1]))]
                if not more:
                    continue
            (new_block if f["block"] else new_warn).append((cid, f, more))
    fixed = [k for k in debts if k.split("|")[0] in findings and k not in seen]
    return new_block, new_warn, fixed


def _intake_cells(spec, co, rows, glossary, data_dir):
    """入库前看的格子：{(模块, 行): (名称, 是不是必填, {期间: 状态})}，只收和别的图不重复的那几张。"""
    from .pagedata import product_rows
    from .product_sources import attach_quarters, merge_segments
    segs = merge_segments(data_dir, [dict(r) for r in rows.get("segments") or []])
    names = {}
    real = any((r.get("kind") or "") in ("product", "") for r in segs if r.get("axis") == "product" and num(r.get("value")) is not None)
    prows = product_rows(segs, (glossary or {}).get("areas", {}), names, own_all=not real)[0]
    attach_quarters(co["id"], segs, names, prows)
    chk = evaluate(spec, co, dict(rows, segments=segs), prows, only_data=True)
    echo = {c["id"] for c in spec["cards"] if c.get("echo")}
    return {(cid, r["f"]): (r["zh"], r["level"] == "must", dict(zip(c["cols"], r["s"]))) for cid, c in chk.cards.items() if cid not in echo for r in c["rows"]}


def new_gaps(spec, co, before, after, glossary=None, data_dir="."):
    """入库前：这次更新弄出来的必填空格。只拦两种，返回说明列表：
    - 原来有数、这次空了（三张报表、收入拆分、单个产品都看）；
    - 新来的一期，少了上一期还有的必填格子（只看三张报表；产品、地区拆分常比利润表晚，按“落后”预警，不拦）。

    从没有到有一部分是在补数据，不拦；一直空着的那一行新一期还空着，是老欠账，不拦；第一次接入的公司不拦。"""
    if not before.get("income"):
        return []
    was, now = (_intake_cells(spec, co, x, glossary, data_dir) for x in (before, after))
    tables = {c["id"] for c in spec["cards"] if c["grid"].get("source") in TABLE_SOURCES}
    names, out = card_names(), []
    for (card, f), (zh, must, cells) in now.items():
        if not must:
            continue
        old = was.get((card, f), (zh, must, {}))[2]
        last = max(old, key=_order, default=None)
        lost = [p for p, s in cells.items() if s in (MISS, ASK) and old.get(p) == OK]
        fresh = [p for p, s in cells.items() if s == MISS and p not in old and last and _order(p) > _order(last) and old[last] == OK] if card in tables else []
        if lost:
            out.append("%s %s %s 原来有数，这次空了" % (names.get(card, card), zh, runs(lost, list(cells))))
        if fresh:
            out.append("%s %s %s 空着，上一期还有" % (names.get(card, card), zh, runs(fresh, list(cells))))
    for (card, f), (zh, _, old) in was.items():             # 整个产品、整行不见了
        if (card, f) not in now and OK in old.values() and card == "heat" and f != "*":
            out.append("%s %s 整行不见了" % (names.get(card, card), zh))
    return out


def card_names():
    with open(os.path.join(ROOT, "page", "contents.json"), encoding="utf-8") as f:
        return {c["id"]: c["name"] for c in json.load(f)["cards"]}


def summary_lines(spec, results, debts, names, zh):
    """报告用的几行：拦下、预警、已补上、各类数目。"""
    block, warn, fixed = compare(results, debts)
    n = Counter((f["kind"], f["block"]) for fs in results.values() for f in fs if not f.get("echo"))
    lines = ["出图核对 %d 家：欠着 %d 处要填满的、%d 处预警。" % (
        len(results), sum(v for (k, b), v in n.items() if b), sum(v for (k, b), v in n.items() if not b)),
        "其中 " + "、".join("%s %d" % (spec["kinds"][k]["zh"], sum(v for (a, _), v in n.items() if a == k))
                         for k in spec["kinds"] if any(a == k for a, _ in n))]
    for tag, rows in (("新缺口，要处理", block), ("预警", warn)):
        for cid, f, more in rows[:20]:
            lines.append("%s：%s「%s」%s" % (tag, zh.get(cid, cid), names.get(f["card"], f["card"]), f["text"]))
        if len(rows) > 20:
            lines.append("%s：另有 %d 处" % (tag, len(rows) - 20))
    if fixed:
        lines.append("已经补上 %d 处，运行 python3 -m agent.core.contract _site --shrink 从欠账单划掉" % len(fixed))
    return lines, block


def main(argv=None):
    ap = argparse.ArgumentParser(description="出图规格核对")
    ap.add_argument("site", help="网站目录（_site），先运行 python3 -m agent.core.run site")
    ap.add_argument("--company", help="只看一家，逐条列出")
    ap.add_argument("--baseline", action="store_true", help="第一次建欠账单")
    ap.add_argument("--shrink", action="store_true", help="把已经补上的从欠账单划掉（只减不加）")
    ap.add_argument("--append-report", help="没通过时把问题补进这个 Markdown 报告")
    a = ap.parse_args(argv)
    spec, names = load(), card_names()
    with open(os.path.join(a.site, "audit", "contract.json"), encoding="utf-8") as f:
        data = json.load(f)
    results = {c["id"]: c["findings"] for c in data["companies"]}
    zh = {c["id"]: c["name"] for c in data["companies"]}
    debts = load_debts()
    if a.company:
        for f in results.get(a.company, []):
            print("%s　%s　%s　%s" % ("拦下" if f["block"] else "预警", names.get(f["card"], f["card"]), spec["kinds"][f["kind"]]["zh"], f["text"]))
        return 0
    if a.baseline or a.shrink:
        if a.baseline and debts:
            print("欠账单已经有了。只能用 --shrink 减少，不能重建")
            return 1
        items = OrderedDict()
        for cid, fs in sorted(results.items()):
            for f in fs:
                if f.get("echo"):
                    continue
                k = key(cid, f)
                old = debts.get(k)
                if a.shrink and old is None:
                    continue
                items[k] = {"periods": f["periods"] if a.baseline else [p for p in f["periods"] if p in old["periods"]]}
                if f.get("open"):
                    items[k]["open"] = True
                items[k].update({x: old[x] for x in ("note", "url") if old and x in old})
        with open(DEBTS, "w", encoding="utf-8") as f:
            f.write('{\n "about": "出图规格现在还欠着的（公司|模块|问题|字段）。只能减少，不能手加；由 python3 -m agent.core.contract 维护",\n "items": {\n')
            f.write(",\n".join("  %s: %s" % (json.dumps(k, ensure_ascii=False), json.dumps(v, ensure_ascii=False)) for k, v in items.items()))
            f.write("\n }\n}\n")
        print("欠账单：%d 处" % len(items))
        return 0
    lines, block = summary_lines(spec, results, debts, names, zh)
    print("\n".join(lines))
    if block:
        print("\n出图核对没有通过，这次不部署")
        if a.append_report:
            with open(a.append_report, "a", encoding="utf-8") as f:
                f.write("\n\n## 出图核对没有通过（这次没有部署网页）\n\n" + "\n".join("- " + x for x in lines) + "\n")
        return 1
    print("\n出图核对通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
