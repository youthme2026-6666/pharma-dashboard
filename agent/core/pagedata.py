"""公司详情页：礼来的页面是标准，其他公司用同一份页面（page/index.html、calcs.js、app.js）。

这里把一家公司的统一格式数据（data/<公司>/income.csv、balance.csv、segments.csv、events.json）
换算成礼来页面读的 7 个数据文件，并给出这家公司的页面设置（分组、地区名、财年、个别报表行的名字）
和页面上公司专属文字的替换内容（page/index.html 里带 data-co 的元素）。

只做搬运和必要的相减、相加，规则写在每个函数的说明里；没披露的项目留空（None），页面上显示“—”或不列出。
- 季度编号用公司自己的财年：fiscal_year + Q1~Q4（美敦力 2027Q2 = 2027 财年第二季度）。
- 利润表：gross_margin = 毛利；msa = 销售、一般及管理费用（SG&A）；
  other_opex = 毛利 − 研发 − SG&A − 外购在研 − 营业利润（倒算，含无形资产摊销、减值、重组等）；
  other_net = 税前利润 − 营业利润。
- 年度：公司公布的全年数（FY 行）；当年未满四个季度时把已公布的季度相加得到年初至今，并给出上年相同季度之和用于同比（相加的行没有每股收益）。
- 产品：同一成员取最近一期的名字和分组。同一季度同时出现的同名成员按分组或原始成员编号区分，没有分组的归入 Other。
- 地区：axis=geography 的行，只用各地区之和等于营收（差额不超过 0.5%）的期间；另加 Total Revenue 行。
- 资产负债表：核实原申报中的负债和非流动资产明细，余额由合计相减计算。
- 币种：金额单位跟着公司的报告币种（人民币写“亿元”“百万元”，港元写“亿港元”）。
- 只有半年报的公司（港股）：期间写成 2026H1、2026H2，一年两期；A 股有季报，照常按季度。
- 产品拆分保留原生季度、半年及全年；没有产品拆分的公司用总营收画趋势，并注明缺项。
"""
import csv
import html
import json
import os
import re
from collections import Counter

from .page_contents import PHARMA
from .pages import company_data
from .revenue_items import type_label
from .segment_names import public_en, public_zh

QUARTERS = ("Q1", "Q2", "Q3", "Q4")
HALVES = ("H1", "H2")
CUR_ZH = {"USD": "美元", "CNY": "元", "HKD": "港元", "EUR": "欧元", "GBP": "英镑", "CHF": "瑞士法郎", "DKK": "丹麦克朗", "JPY": "日元"}
CUR_NAME = {"USD": "美元", "CNY": "人民币", "HKD": "港元", "EUR": "欧元", "GBP": "英镑", "CHF": "瑞士法郎", "DKK": "丹麦克朗", "JPY": "日元"}


def period_mode(income):
    """有季度数据就按季度；只有半年和全年（港股）就按半年。"""
    fps = {r.get("fiscal_period") for r in income}
    return "q" if fps & set(QUARTERS) else "h"
INCOME_FIELDS = ["revenue", "cost_of_sales", "gross_margin", "rnd", "msa", "acquired_iprd", "impairment_restructuring", "other_opex",
                 "operating_income", "other_net", "pretax_income", "income_tax", "after_tax_items", "net_income", "eps_diluted", "diluted_shares_k",
                 "ng_gross_margin", "ng_operating_income", "ng_net_income", "ng_eps_diluted"]
SUMMABLE = ["revenue", "cost_of_sales", "gross_margin", "rnd", "msa", "acquired_iprd", "operating_income", "pretax_income", "income_tax", "after_tax_items", "net_income"]
REGION_TOL = 0.005


def _num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    v = str(v).strip()
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _r(x):
    """去掉浮点尾差（金额单位百万，保留三位小数足够）。"""
    return None if x is None else round(x, 3)


def _read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def clean_name(s):
    """产品、地区名：去掉商标符号和脚注标记（如 ®、(1)、(a)、*），去掉“- total revenue”这类后缀。"""
    s = (s or "").replace("®", "").replace("™", "").replace(" ", " ")
    s = re.sub(r"\s*\((?:\d+|[a-z])\)\s*", " ", s)
    s = re.sub(r"\s*-\s*total revenue$", "", s, flags=re.I)
    # 品牌名后面的“Sales, Net”“Revenue, Net”（Ionis “DAWNZERA Sales, Net”）去掉；只在剩下的是大写品牌名时去，收入类型不动
    t = re.sub(r"\s+(?:product\s+)?(?:sales|revenues?),?\s+net$", "", s, flags=re.I)
    if t != s and re.search(r"\b[A-Z]{4,}\b", t):
        s = t
    s = s.rstrip("*:").strip()
    return re.sub(r"\s+", " ", s)


def _qlabel(fy, fp):
    return "%s%s" % (str(fy).strip(), fp)


# ---------- 利润表 ----------
def _income_values(r):
    rev, cos, gp = _num(r.get("revenue")), _num(r.get("cost_of_sales")), _num(r.get("gross_profit"))
    if gp is None and rev is not None and cos is not None:
        gp = rev - cos
    op, pt = _num(r.get("operating_income")), _num(r.get("pretax_income"))
    sh = _num(r.get("shares_diluted"))
    return {
        "revenue": rev, "cost_of_sales": cos, "gross_margin": gp, "rnd": _num(r.get("rnd")), "msa": _num(r.get("sga")),
        "acquired_iprd": _num(r.get("acquired_iprd")), "operating_income": op, "pretax_income": pt,
        "income_tax": _num(r.get("income_tax")), "after_tax_items": _num(r.get("after_tax_items")), "net_income": _num(r.get("net_income")),
        "eps_diluted": _num(r.get("eps_diluted")), "diluted_shares_k": None if sh is None else sh * 1000,
    }


def _finish(v):
    """补上倒算的两行，并按礼来文件的列给出一整行。"""
    gp, op, pt = v.get("gross_margin"), v.get("operating_income"), v.get("pretax_income")
    other_opex = None
    if gp is not None and op is not None:
        other_opex = gp - op - sum(v.get(k) or 0 for k in ("rnd", "msa", "acquired_iprd"))
        if abs(other_opex) < 0.5:
            other_opex = None  # 对得上就不单列
    out = {k: None for k in INCOME_FIELDS}
    out.update({k: _r(v.get(k)) for k in v if k in out})
    out["other_opex"] = _r(other_opex)
    out["other_net"] = _r(pt - op) if pt is not None and op is not None else None
    if out["eps_diluted"] is not None:
        out["eps_diluted"] = round(out["eps_diluted"], 4)
    return out


def _sum(rows):
    out = {}
    for k in SUMMABLE:
        vals = [r.get(k) for r in rows]
        out[k] = None if any(x is None for x in vals) else sum(vals)
    return out


def income_rows(income):
    """返回 (income_statement, income_annual)。只有半年报的公司，期间写成 2026H1、2026H2。"""
    per = QUARTERS if period_mode(income) == "q" else HALVES
    step = 12 // len(per)
    q, fy, h1 = {}, {}, {}
    for r in income:
        fp = r.get("fiscal_period")
        if fp == "H1":
            h1[str(r["fiscal_year"])] = r
        if fp in per:
            q[(str(r["fiscal_year"]), fp)] = r
        elif fp == "FY":
            fy[str(r["fiscal_year"])] = r
    stmt = []
    for (y, fp) in sorted(q):
        r = q[(y, fp)]
        row = {"quarter": _qlabel(y, fp), "period_end": r.get("period_end")}
        row.update(_finish(_income_values(r)))
        stmt.append(row)
    annual = []
    years = sorted(set(fy) | {y for (y, _) in q})

    def qs_of(y, n):
        got = [q.get((y, per[i])) for i in range(n)]
        return got if all(got) else None

    for y in years:
        if y in fy:
            r = fy[y]
            row = {"year": y, "months": 12, "period_end": r.get("period_end")}
            row.update(_finish(_income_values(r)))
            annual.append(row)
        elif qs_of(y, len(per)):
            got = qs_of(y, len(per))
            row = {"year": y, "months": 12, "period_end": got[-1].get("period_end")}
            row.update(_finish(_sum([_income_values(x) for x in got])))
            annual.append(row)
    def year_to_date(y, got):
        # 半年报 / 一季报会直接披露 EPS 等不可加项目，优先用同期间合并报表。
        months = step * len(got)
        direct = h1.get(y) if months == 6 else got[0] if months == 3 else None
        values = _sum([_income_values(x) for x in got])
        if direct and direct.get("period_end") == got[-1].get("period_end") and direct.get("currency") == got[-1].get("currency"):
            values.update({k: v for k, v in _income_values(direct).items() if v is not None})
        return dict(_finish(values), year=y, months=months, period_end=got[-1].get("period_end"))

    last = max((y for (y, _) in q), default=None)
    if last and last not in fy:
        n = 0
        while n < len(per) and (last, per[n]) in q:
            n += 1
        if 0 < n < len(per) and not any((last, p) in q for p in per[n:]):
            annual.append(year_to_date(last, qs_of(last, n)))
            prev = str(int(last) - 1)
            pg = qs_of(prev, n)
            if pg:
                annual.append(year_to_date(prev, pg))
    annual.sort(key=lambda r: (r["year"], r["months"]))
    return stmt, annual


# ---------- 产品与分组 ----------
def _area_zh(a, g_areas):
    """分组的中文名：术语表里的领域译名（不分大小写，强生的 ELECTROPHYSIOLOGY）；同名项拆开后的“A · B”逐段译
    （Illumina 的 Consumables · Sequencing → 耗材 · 测序），品牌名那段照原样（Veeva Vault · 订阅服务）；都没有就用原名。"""
    def one(x):
        hit = g_areas.get(x) or next((v for k, v in g_areas.items() if k.casefold() == x.casefold()), None)
        return (hit or {}).get("zh")
    zh = one(a)
    if zh:
        return zh
    parts = a.split(" · ")
    if len(parts) > 1:
        got = [one(x) for x in parts]
        if any(got):
            return " · ".join(z or x for z, x in zip(got, parts))
    return a


_COSTY = re.compile(r"\b(expenses?|costs?)\b|费用|成本", re.I)


def _canon_group(g, glossary_areas, spellings):
    g = re.sub(r"\s+segment$", "", (g or "").strip().rstrip(":"), flags=re.I)
    if not g:
        return "Other"
    for k in glossary_areas:
        if k.lower() == g.lower():
            return k
    return spellings.get(g.lower(), g)


def member_words(member, name):
    """同名收入项靠成员键区分时，读者看到的不能是 XBRL 风格的键：SubscriptionServicesVeevaVault（名字 Veeva Vault）
    拆成词、去掉名字里已有的词，得到 “Subscription services”。拆不出新词时原样返回。"""
    words = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", member or "")
    have = {w.lower() for w in re.findall(r"[A-Za-z0-9]+", name or "")}
    rest = [w for w in words if w.lower() not in have and w.lower() not in ("member", "segment")]
    if not rest or not re.fullmatch(r"[A-Za-z0-9_]+", member or ""):
        return member
    text = " ".join(w if (w.isupper() and len(w) > 1) else w.lower() for w in rest)
    return text[0].upper() + text[1:]


def product_rows(segments, glossary_areas, names=None, own_all=False):
    """返回产品收入与分组顺序。沿用 quarter 列名，值为 2025Q1、2025H1 或 2025（全年）。

    own_all：这家公司产品轴上没有真产品（全是业务线、收入类型）时，每一项自己成组，公司营收板块按这一层看
    （强生的免疫、肿瘤、骨科等，不再只并成两个分部）。"""
    rows = [r for r in segments if r.get("axis") == "product"
            and r.get("fiscal_period") in QUARTERS + HALVES + ("FY",) and _num(r.get("value")) is not None]
    if not rows:
        return [], []
    # 分组名的写法：同一个分组大小写不同时取出现最多的写法
    count = {}
    for r in rows:
        g = re.sub(r"\s+segment$", "", (r.get("group") or "").strip().rstrip(":"), flags=re.I)
        if g:
            count.setdefault(g.lower(), {}).setdefault(g, 0)
            count[g.lower()][g] += 1
    spellings = {k: max(v.items(), key=lambda kv: kv[1])[0] for k, v in count.items()}
    # 每个成员：最近一期的名字；最近一期有分组就用它，否则用更早的分组
    latest = {}
    for r in sorted(rows, key=lambda r: (r.get("period_end") or "", r.get("fiscal_year"), r.get("fiscal_period"))):
        m = r["member"]
        info = latest.setdefault(m, {"name": None, "group": None})
        # 美股按申报原名（英文品牌名）；巨潮、披露易的报告原文是中文，按中文名列示（以前一律取英文，恒瑞、迈瑞等页面上全是英文名）
        if re.search(r"cninfo\.com\.cn|hkexnews\.hk|巨潮|披露易", r.get("source") or ""):
            name = clean_name(public_zh(r)) or clean_name(public_en(r)) or m
        else:
            name = clean_name(public_en(r)) or clean_name(public_zh(r)) or m
        # SEC 申报里同一成员在费用表里也出现时，适配器偶尔取到费用表的标签（Insmed “ARIKAYCE external R&D expenses”、
        # 查尔斯河 “Cost of products sold”）：收入项的名字里有费用、成本字样，而以前有过干净的名字，就沿用干净的
        if _COSTY.search(name) and info["name"] and not _COSTY.search(info["name"]):
            name = info["name"]
        info["name"] = name
        if (r.get("group") or "").strip():
            info["group"] = r["group"]
    # 同一项换了成员键，都用最近一期那个成员的名字，接成一条：
    # 英文名相同、从不在同一期同时出现（泰格医药 2024 年中报的 ClinicalRelatedAndLaboratoryServices2，中文名少了“服务”两字），
    # 或 SEC 申报用新成员列的以前各期和旧成员的数一样（revenue_items.renames 写的 series：Veeva、Tempus 改了名）
    series = {r["member"]: r["series"] for r in rows if r.get("series") in latest}
    roots = set(series.values())
    en_of, periods_of = {}, {}
    for r in rows:
        en = clean_name(public_en(r)).casefold()
        if en:
            en_of.setdefault(r["member"], en)
        periods_of.setdefault(r["member"], set()).add((r["fiscal_year"], r["fiscal_period"]))
    for m in list(en_of):
        if m in series or m in roots:
            en_of[m] = "series:" + series.get(m, m)
    by_en, rep = {}, {}                                 # rep：接成一条的成员都以最近一期那个成员为准
    for m, en in en_of.items():
        by_en.setdefault(en, []).append(m)
    for en, ms in by_en.items():
        if len(ms) < 2 or len({latest[m]["name"] for m in ms}) < 2:
            continue
        seen_p = [p for m in ms for p in periods_of[m]]
        if len(seen_p) != len(set(seen_p)):
            continue
        last = max(ms, key=lambda m: max(periods_of[m]))
        for m in ms:
            rep[m] = last
            latest[m]["name"] = latest[last]["name"]
            latest[m]["group"] = latest[m]["group"] or latest[last]["group"]
    # 不同分部都可能有“耗材”“订阅”等同名收入。同时出现时不能把两笔收入
    # 合在一起再全部归给其中一个分部。只换过成员键、没有同期重叠的仍沿用历史序列。
    seen, conflicts, groups = set(), set(), {}
    for m, info in latest.items():
        groups.setdefault((info["name"], info["group"]), set()).add(rep.get(m, m))
    for r in rows:
        name = latest[r["member"]]["name"]
        key = (r["fiscal_year"], r["fiscal_period"], name)
        if key in seen:
            conflicts.add(name)
        seen.add(key)
    suffixes = {}
    for m, info in latest.items():
        name, group = info["name"], info["group"]
        if name in conflicts:
            suffixes[m] = group if group and len(groups[name, group]) == 1 else member_words(rep.get(m, m), name)
    full = [(latest[m]["name"], x) for m, x in suffixes.items() if rep.get(m, m) == m]
    if len(set(full)) < len(full):                      # 同一个名字下拆出来的词撞了，退回成员键
        suffixes = {m: (latest[m]["group"] if latest[m]["group"] and len(groups[latest[m]["name"], latest[m]["group"]]) == 1 else rep.get(m, m))
                    for m in suffixes}
    for m, suffix in suffixes.items():
        latest[m]["name"] = latest[m]["name"] + " · " + suffix
    if names is not None:
        names.update({m: item["name"] for m, item in latest.items()})
    sums, area_of, last_q, tag = {}, {}, {}, {}
    for r in rows:
        info = latest[r["member"]]
        name = info["name"]
        ql = _qlabel(r["fiscal_year"], "" if r["fiscal_period"] == "FY" else r["fiscal_period"])
        if (ql, name) in sums:
            raise ValueError("同一期间产品重复：%s %s" % (ql, name))
        sums[(ql, name)] = _num(r["value"])
        tag[(ql, name)] = (r.get("kind") or "", r.get("scheme") or "")
        # 名字相同的成员：分组跟最近一期出现的那个成员走
        end = r.get("period_end") or ql
        if end >= last_q.get(name, ""):
            last_q[name] = end
            # 没有分组的业务线、收入类型自己就是公司的一种拆分（恒瑞的治疗领域、CRO 的服务线），各自成组，不并进 Other
            # SEC 适配器给没有分组的项填了占位的“Other”，按没有分组算（Regeneron、CRISPR 的收入类型以前都并进了一个 Other）
            own = r.get("kind") in ("line", "revenue_type") and ((info["group"] or "").strip().lower() in ("", "other") or own_all)
            own = own or (own_all and r.get("kind") == "brand_group")
            # 收入类型按公开中文名成组：定好的叫法（type_zh，美股和英文年报的 Product、Recurring revenue 等），
            # 或补充表里有原文的中文名（BioNTech 对外许可收入）；都没有才用英文原名
            pz = (public_zh(r) or "").strip()
            label = pz if re.search(r"[一-鿿]", pz) else name
            area_of[name] = (type_label(label) if r.get("kind") == "revenue_type" else name) if own else _canon_group(info["group"], glossary_areas, spellings)
    # 自己成组的项只差大小写时（薛定谔 Hosted Software / Hosted software）用出现最多的写法
    spell = Counter(area_of[name] for (_, name) in sums)
    by_fold = {}
    for a in spell:
        by_fold.setdefault(a.casefold(), []).append(a)
    pick = {a: max(v, key=lambda x: spell[x]) for v in by_fold.values() for a in v}
    area_of = {n: pick.get(a, a) for n, a in area_of.items()}
    # kind：这一项是什么（revenue_items.KINDS）；scheme：属于哪一套拆分，同比只在同一 scheme 里算
    out = [{"quarter": ql, "area": area_of[name], "product": name, "us": None, "intl": None, "total": _r(v),
            "kind": tag[(ql, name)][0], "scheme": tag[(ql, name)][1]} for (ql, name), v in sums.items()]
    out.sort(key=lambda r: (r["quarter"], r["area"], -(r["total"] or 0), r["product"]))
    # 分组顺序按最近四季、两半年或一个全年，各粒度不能相加。
    periods = sorted({r["quarter"] for r in out})
    code = next((c for c in ("Q", "H") if any(p[4:5] == c for p in periods)), "")
    native = [p for p in periods if p[4:5] == code]
    window = {"Q": 4, "H": 2, "": 1}[code]
    recent = set(native[-window:])
    tot_recent, tot_all = {}, {}
    for r in out:
        tot_all.setdefault(r["area"], 0.0)
        if r["quarter"] in native:
            tot_all[r["area"]] += r["total"]
        if r["quarter"] in recent:
            tot_recent[r["area"]] = tot_recent.get(r["area"], 0.0) + (r["total"] or 0)
    areas = sorted(tot_all, key=lambda a: (a == "Other", -tot_recent.get(a, 0.0), -tot_all[a]))
    return out, areas


# ---------- 地区 ----------
def region_rows(segments, stmt, annual):
    """返回 (price_volume, price_volume_annual, 地区中文名)。只有价格/汇率/销量为空的地区收入。"""
    geo = [r for r in segments if r.get("axis") == "geography" and _num(r.get("value")) is not None]
    names, zh, canon = {}, {}, {}
    for r in sorted(geo, key=lambda r: r.get("period_end") or ""):
        n = clean_name(r.get("name_en")) or r["member"]
        if re.search(r"total", n, re.I):
            n = re.sub(r"\s*total\s*", " ", n, flags=re.I).strip() or r["member"]
        if n.isupper() and len(n) > 4:
            n = n.title()  # “UNITED STATES” → “United States”（产品名的全大写是品牌写法，不改）
        # 中文名用公开名称（英文年报的地区按 revenue_items.REGION_ZH 的固定叫法）；中文名相同的地区接成一条（康方 Mainland China / Chinese mainland）
        pz = (public_zh(r) or "").strip()
        if r.get("kind") == "residual":                 # “其他”“其他地区”是同一个余额项
            n = canon.setdefault("_residual", n)
        elif re.search(r"[一-鿿]", pz):
            n = canon.setdefault(pz, n)
        names[r["member"]] = n
        if pz:
            zh[n] = pz
    rev_q = {r["quarter"]: r["revenue"] for r in stmt}
    rev_y = {(r["year"], r["months"]): r["revenue"] for r in annual}

    def collect(keyf, rows):
        by = {}
        for r in rows:
            k = keyf(r)
            if k is None:
                continue
            reg = names[r["member"]]
            by.setdefault(k, {}).setdefault(reg, 0.0)
            by[k][reg] += _num(r["value"])
        return by

    def ok(regs, total):
        return total and abs(sum(regs.values()) - total) <= max(2.0, abs(total) * REGION_TOL)

    pv = []
    per = HALVES if any(x["quarter"][4] == "H" for x in stmt) else QUARTERS
    step = 12 // len(per)
    byq = collect(lambda r: _qlabel(r["fiscal_year"], r["fiscal_period"]) if r.get("fiscal_period") in per else None, geo)
    good_q = {}
    for ql in sorted(byq):
        regs, total = byq[ql], rev_q.get(ql)
        if not ok(regs, total):
            continue
        good_q[ql] = regs
        for reg, v in sorted(regs.items(), key=lambda kv: -kv[1]):
            pv.append({"quarter": ql, "period_end": None, "region": reg, "revenue": _r(v), "price": None, "rate": None, "volume": None, "total_change": None})
        pv.append({"quarter": ql, "period_end": None, "region": "Total Revenue", "revenue": _r(total), "price": None, "rate": None, "volume": None, "total_change": None})
    pva = []
    byy = collect(lambda r: str(r["fiscal_year"]) if r.get("fiscal_period") == "FY" else None, geo)
    years = sorted(set(byy) | {q[:4] for q in good_q})
    # 每年在年度视图里用的月数：有全年用 12，当年未满四个季度用年初至今的月数（与 income_annual 一致）
    span = {}
    for r in annual:
        span[r["year"]] = max(span.get(r["year"], 0), r["months"])
    for y in years:
        regs, months = None, None
        if y in byy and ok(byy[y], rev_y.get((y, 12))):
            regs, months = byy[y], 12
        else:
            qs = [q for q in sorted(good_q) if q.startswith(y)]
            n = len(qs)
            if n and qs == ["%s%s" % (y, per[i]) for i in range(n)] and (y, step * n) in rev_y and span.get(y) == step * n:
                regs, months = {}, step * n
                for q in qs:
                    for reg, v in good_q[q].items():
                        regs[reg] = regs.get(reg, 0.0) + v
        if regs is None:
            continue
        for reg, v in sorted(regs.items(), key=lambda kv: -kv[1]):
            pva.append({"year": y, "months": months, "region": reg, "revenue": _r(v), "price": None, "rate": None, "volume": None, "total_change": None})
        pva.append({"year": y, "months": months, "region": "Total Revenue", "revenue": _r(rev_y.get((y, months))), "price": None, "rate": None, "volume": None, "total_change": None})
    used = {r["region"] for r in pv} | {r["region"] for r in pva}
    return pv, pva, {k: v for k, v in zh.items() if k in used}


# ---------- 资产负债表 ----------
def balance_rows(balance, mode="q", warnings=None, stmt=()):
    """mode：q 按季度末（全年末记为 Q4）；h 按半年末（全年末记为 H2）。
    现金及短期投资 + 应收 + 存货 超过流动资产合计时（取数口径有问题，例如把长期存款算进了短期投资），
    “其他流动资产”不列出，并在 warnings 里记一条，生成网站时写进报告的提醒。"""
    per = QUARTERS if mode == "q" else HALVES
    quarter_ends = {(r["quarter"][:4], r["period_end"]): r["quarter"][4:] for r in stmt if r["period_end"]}
    by = {}
    for r in balance:
        fp = r.get("fiscal_period")
        # 资产负债表是时点数。利润表有季报但资产负债表只披露半年时，以同一财年、同一日对齐。
        if fp in HALVES and mode == "q":
            fp = quarter_ends.get((str(r["fiscal_year"]), r.get("period_end")))
        if fp not in per and fp != "FY":
            continue
        ql = _qlabel(r["fiscal_year"], per[-1] if fp == "FY" else fp)
        if ql not in by or (r.get("period_end") or "") > (by[ql].get("period_end") or ""):
            by[ql] = r
    out = []
    for ql in sorted(by):
        r = by[ql]
        g = lambda k: _num(r.get(k))  # noqa: E731
        ta = g("total_assets")
        if ta is None:
            continue
        cash = g("cash_and_sti")
        if cash is None and g("cash") is not None:
            cash = g("cash") + (g("short_term_investments") or 0)
        tca, tcl, tl, te = g("total_current_assets"), g("total_current_liabilities"), g("total_liabilities"), g("total_equity")
        if tl is None and te is not None:
            tl = ta - te - (g("temporary_equity") or 0)
        recv, inv = g("receivables"), g("inventories")
        oca = tca - cash - (recv or 0) - (inv or 0) if tca is not None and cash is not None else None
        if oca is not None and oca < -max(2.0, abs(tca) * 0.001):
            if warnings is not None:
                warnings.append("%s 现金及短期投资 + 应收 + 存货比流动资产合计多 %.1f 百万，其他流动资产不列出；请检查短期投资等项目的取数"
                                % (r.get("period_end"), -oca))
            oca = None
        row = {
            "quarter": ql, "period_end": r.get("period_end"),
            "cash_and_sti": cash, "accounts_receivable": recv, "inventories": inv, "other_current_assets": oca, "total_current_assets": tca,
            "investments": None, "goodwill_intangibles": None, "ppe": None,
            "other_noncurrent_assets": ta - tca if tca is not None else None, "total_assets": ta,
            "short_term_debt": None, "accounts_payable": None, "sales_rebates": None, "other_current_liabilities": tcl, "total_current_liabilities": tcl,
            "long_term_debt": None, "other_noncurrent_liabilities": tl - tcl if tl is not None and tcl is not None else None,
            "total_liabilities": tl, "temporary_equity": g("temporary_equity"), "total_equity": te, "total_liabilities_equity": ta, "total_debt": g("total_debt"),
        }
        out.append({k: (_r(v) if isinstance(v, float) else v) for k, v in row.items()})
    return out


# ---------- 页面设置与文字 ----------
def _listing(co):
    return " / ".join("%s: %s" % (l["exchange"], l["code"]) for l in co.get("listings") or [])


def _join_zh(a, b):
    """中文名和后面的中文词之间：中文名以英文字母结尾时加空格（“Moderna 财务看板”）。"""
    return a + (" " if a and a[-1].isascii() and a[-1].isalnum() else "") + b


def _source_key(co, data_dir, income):
    """说明文字用哪一套：SEC 的外国发行人（数据出处是 20-F/6-K）单独一套，科目体系看 state/<公司>/state.json 的 taxonomy。"""
    key = co.get("source") or "sec"
    srcs = [r.get("source") or "" for r in income]
    # 读 6-K 业绩公告的外国公司：出处是公告原文链接，没有 10-Q / 10-K 编号。
    # 美国本土公司（10-Q / 10-K）补录时也可能附 SEC 档案链接，不能因此算成 6-K 那一套（会把口径写成国际财务报告准则）。
    domestic = sum(1 for x in srcs if re.search(r"SEC 10-[QK]\b", x))
    if key == "sec" and not domestic and any("sec.gov/Archives/edgar" in x for x in srcs):
        return "sec_release"
    if key == "sec" and any(" 20-F " in (r.get("source") or "") or " 6-K " in (r.get("source") or "") for r in income):
        st = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(data_dir))), "state", co["id"], "state.json")
        tax = None
        if os.path.exists(st):
            with open(st, encoding="utf-8") as f:
                tax = json.load(f).get("taxonomy")
        return "sec_foreign_us" if tax == "us-gaap" else "sec_foreign"
    return key


def readable_split(parts, total):
    """一期拆分能不能当“公司怎么拆收入”给人看：余额（其他、差额、未单列）占营收一半以上，或者有名有姓的项是负数
    （传奇生物的地区拆分：其他占 98%，还有负数），这一期只留在原表，不画构成和同比。"""
    rest = sum(_num(r["value"]) for r in parts if r.get("kind") == "residual")
    if total > 0 and rest >= total * 0.5:
        return False
    return not any(_num(r["value"]) < 0 for r in parts if r.get("kind") not in ("residual", "brand_group"))


_CANON = re.compile(r"[^a-z]")


def _canon(name):
    return _CANON.sub("", re.sub(r"\s+segment$", "", (name or "").strip().rstrip(":"), flags=re.I).lower())


def same_split(products, segments):
    """产品分组和业务分部是不是同一套拆分（雅培、丹纳赫、强生、美敦力、默沙东等）：最近一期产品分组都能按名字对上分部，
    对上的金额相差不超过“其他”分组（它可能并在某个分部里）加 0.5% 营收；而且分部覆盖到产品的最近一期。是的话只留分部。"""
    groups, segs = {}, {}
    for r in products:
        if r.get("placeholder") or r.get("total") is None:
            continue
        groups.setdefault(r["quarter"], {}).setdefault(r["area"], 0.0)
        groups[r["quarter"]][r["area"]] += r["total"]
    for r in segments:
        if r.get("axis") == "segment" and _num(r.get("value")) is not None:
            ql = _qlabel(r["fiscal_year"], "" if r["fiscal_period"] == "FY" else r["fiscal_period"])
            segs.setdefault(ql, {})[_canon(r.get("name_en") or r["member"])] = _num(r["value"])
    if not groups or not segs:
        return False
    last = max(groups)
    if last not in segs:
        return False
    g, sg = groups[last], segs[last]
    named = {_canon(a): v for a, v in g.items() if _canon(a) != "other"}
    other = sum(v for a, v in g.items() if _canon(a) == "other")
    if len(g) < 2 or not named or any(k not in sg for k in named):
        return False
    total = sum(g.values())
    return sum(abs(v - sg[k]) for k, v in named.items()) <= max(2.0, 0.005 * abs(total)) + abs(other)


def revenue_views(income, segments, currency):
    """原生期间与分母。跨币种、跨期间、成员重复或合计不符的分项只留在原表。"""
    reports, groups, axes, checked = {}, {}, {}, {}
    lengths = {**dict.fromkeys(QUARTERS, 3), **dict.fromkeys(HALVES, 6), "FY": 12}
    for row in income:
        fp = row.get("fiscal_period")
        value = _num(row.get("revenue"))
        if (fp not in lengths or _num(row.get("months")) != lengths[fp] or value is None
                or row.get("currency") != currency or row.get("unit") != "millions" or not row.get("period_end")):
            continue
        key = str(row["fiscal_year"]) + fp
        reports[key] = None if key in reports else (row, value)
    for row in segments:
        axis = row.get("axis")
        if axis in {"product", "segment", "geography"}:
            key = str(row["fiscal_year"]) + row["fiscal_period"]
            groups.setdefault((axis, key), []).append(row)
    for (axis, key), parts in groups.items():
        if not reports.get(key):
            continue
        report, total = reports[key]
        if total <= 0 or len({r.get("member") for r in parts}) != len(parts):
            continue
        if any(not r.get("member") or _num(r.get("value")) is None
               or any(report[k] != r.get(k) for k in ("period_end", "currency", "unit"))
               or _num(report["months"]) != _num(r.get("months")) for r in parts):
            continue
        if abs(sum(_num(r["value"]) for r in parts) - total) <= max(2., total * REGION_TOL):
            checked.setdefault(axis, []).append((report["period_end"], key, total, readable_split(parts, total)))
    # 最近一期拆分读不了（余额过半或有负数）的方向整块不出，不拿几年前的一期充当现在的拆分（传奇生物的地区）
    for axis, got in checked.items():
        got.sort()
        if got[-1][3]:
            axes[axis] = {key: total for _, key, total, ok in got if ok}
    pairs = []
    for key, row in reports.items():
        prior = reports.get(str(int(key[:4]) - 1) + key[4:])
        if row and prior and (row[1] or prior[1]):
            pairs.append(key)
    return axes, pairs


def company_page(data_dir, co, glossary):
    """返回 {rows, profile, subs, title, description, footer, downloads}。"""
    e = html.escape
    income = _read_csv(os.path.join(data_dir, "income.csv"))
    balance = _read_csv(os.path.join(data_dir, "balance.csv"))
    from .product_sources import merge_segments, attach_quarters
    segments = merge_segments(data_dir, _read_csv(os.path.join(data_dir, "segments.csv")))
    events = []
    ev_path = os.path.join(data_dir, "events.json")
    if os.path.exists(ev_path):
        with open(ev_path, encoding="utf-8") as f:
            events = json.load(f)
    g_areas = (glossary or {}).get("areas", {})
    stmt, annual = income_rows(income)
    mode = period_mode(income)
    names = {}
    # 产品板块（热力图、版图、详情）只放真产品：业务线、收入类型、余额是公司自己的营收拆分，在公司营收板块按分组看（docs/page-design.md F）
    item_kinds = Counter(r.get("kind") or "" for r in segments if r.get("axis") == "product" and _num(r.get("value")) is not None)
    real_products = bool(item_kinds["product"] or item_kinds[""])
    products, areas = product_rows(segments, g_areas, names, own_all=not real_products)
    has_products = bool(products)
    native = sorted({r["quarter"] for r in products})
    cadence = "q" if any("Q" in p for p in native) else "h" if any("H" in p for p in native) else "y" if products else None
    # A 股的产品拆分常以半年为单位，主报表却按季度绘制。分母只用同期、同币种且能核对的利润表。
    def key(r):
        return _qlabel(r["fiscal_year"], "" if r["fiscal_period"] == "FY" else r["fiscal_period"])

    reports = {key(r): r for r in income}
    totals, unmatched = {}, set()
    for r in segments:
        if r.get("axis") != "product":
            continue
        period = key(r)
        report = reports.get(period, {})
        value = _num(r.get("value"))
        if value is None or any(report.get(k) != r.get(k) for k in ("period_end", "currency", "unit")):
            unmatched.add(period)
        else:
            totals[period] = totals.get(period, 0) + value
    for row in products:
        period = row["quarter"]
        revenue = _num(reports.get(period, {}).get("revenue"))
        checked = period not in unmatched and revenue and abs(totals[period] - revenue) <= max(2.0, abs(revenue) * REGION_TOL)
        row["revenue"] = revenue if checked else None
    product_sources = attach_quarters(co["id"], segments, names, products)
    if not has_products:
        # 没有产品拆分：每期一行“营收合计”，趋势图照常画总营收；其余卡片说明缺项
        products = [{"quarter": r["quarter"], "area": "Total", "product": "营收合计", "placeholder": True, "us": None, "intl": None, "total": r["revenue"]}
                    for r in stmt if r["revenue"] is not None]
        areas = ["Total"]
    pv, pva, region_zh = region_rows(segments, stmt, annual)
    bs_warn = []
    rows = {
        "income_statement": stmt, "income_annual": annual, "product_revenue": products,
        "price_volume": pv, "price_volume_annual": pva, "balance_sheet": balance_rows(balance, mode, bs_warn, stmt), "events": events,
    }
    from .asset_detail import enrich
    asset_detail = enrich(data_dir, rows["balance_sheet"])
    fiscal = int(co.get("fiscal_year_end_month") or 12) != 12
    zh, en = co["name_zh"], co["name_en"]
    meta = {}
    if os.path.exists(os.path.join(data_dir, "meta.json")):
        with open(os.path.join(data_dir, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
    cur = (meta.get("currency") or co.get("currency") or "USD").upper()
    cz, cname = CUR_ZH.get(cur, cur), CUR_NAME.get(cur, cur)
    src = SOURCES.get(_source_key(co, data_dir, income), SOURCES["sec"])
    profile = {
        "id": co["id"], "name_zh": zh, "name_en": en, "fiscal": fiscal, "fiscal_year_end_month": int(co.get("fiscal_year_end_month") or 12),
        "currency": cur, "currency_zh": cz, "half": mode == "h",
        "areas": areas, "area_zh": {a: ("营收合计" if a == "Total" and not has_products else _area_zh(a, g_areas)) for a in areas},
        "region_zh": region_zh, "product_names": names, "product_mode": cadence, "product_periods": native,
        "labels": {"msa": "销售、一般及管理费用", "flow_msa": "销售管理", "acquired_iprd": "外购在研项目"},
        "asset_detail": asset_detail, "product_sources": product_sources,
        "product_basis": {
            "azn": "单季按产品销售额列示，不含另列的合作收入。占比以当季总营收为分母。",
            "nvo": "2026 年采用 IFRS 报告收入。未将调整后销售额的地区比例套用到报告收入。",
            "sny": "产品列净销售额，营收占比的分母还包括其他收入。",
            "gsk": "季度按品牌及组合列示，年报按业务类别列示。2022 年上半年有少量销售未分配到品牌。",
            "nvs": "按持续经营业务列示，2023 年采用次年重述的可比口径。",
            "bntx": "按疫苗、许可等业务类别列示，未将合并收入分配给单个品牌。",
            "arwr": "按业务类别拆分。产品净收入为营收扣除合作及许可收入的差额。",
        }.get(co["id"]),
        "terms": {"msa": "sga", "other_current_liabilities": "current_liability_balance",
                  "other_noncurrent_liabilities": "long_liability_balance"},
        "bs_labels": {"other_current_assets": "其他流动资产（流动资产合计减去已列项目）", "other_noncurrent_assets": "非流动资产余额（合计减已列类别）",
                      "other_current_liabilities": "流动负债余额（合计减已列项）", "other_noncurrent_liabilities": "非流动负债余额（合计减已列项）"},
        "bs_short": {"other_noncurrent_assets": "非流动资产余额", "other_current_liabilities": "流动负债余额",
                     "other_noncurrent_liabilities": "非流动负债余额"},
    }
    if co["id"] == "azn":
        labels = {"short_term_debt": "current_with_leases", "long_term_debt": "long_with_leases",
                  "accounts_payable": "trade_other_payables"}
        profile["terms"].update(labels)
        for field, term in labels.items():
            name = glossary.get("terms", {}).get(term, {}).get("zh")
            if name:
                profile["bs_labels"][field] = profile["bs_short"][field] = name
    revenue_axes, pairs = revenue_views(income, segments, cur)
    # 2022 年两个半年为原合并口径，全年与 2023 年各期为重述口径。
    if co["id"] == "sinobiopharm":
        from ..supplement.sino_scope import SOURCE
        if any(r["source"] == SOURCE for r in income):
            for period in stmt:
                if period["quarter"] in ("2022H1", "2022H2"):
                    period["original_scope"] = True
            pairs = [p for p in pairs if p not in ("2023H1", "2023H2")]
    profile["revenue_axes"] = revenue_axes
    profile["revenue_pairs"] = pairs
    # 产品分组和分部是同一套拆分：公司营收板块只留分部（不出两个版本）
    area_is_segment = has_products and bool(revenue_axes.get("segment")) and same_split(products, segments)
    profile["area_is_segment"] = area_is_segment
    profile["real_products"] = real_products
    has_region = bool(revenue_axes.get("geography"))
    has_segment = bool(revenue_axes.get("segment"))
    # 产品只有一个分组时，“按分组”就是营收合计，不算公司自己的拆分（Regeneron、Arrowhead 等 7 家）
    area_split = has_products and len(areas) >= 2 and not area_is_segment
    has_mix = area_split or has_region or has_segment
    # “按分组”叫什么：有真产品时是产品分组；没有时按这一层多数项的类型叫业务线或收入类型
    area_word = "group" if real_products else max(("line", "revenue_type"), key=lambda k: item_kinds[k])
    has_prv = any(r.get(k) is not None for r in pv + pva for k in ("price", "rate", "volume"))
    has_split = any(r.get("us") is not None for r in products)
    has_mz = any(_num(r.get("temporary_equity")) for r in balance)
    # 保留统一表的原生期间，不能把全年或半年的产品销售额平摊到季度。
    profile["filings"] = company_data(data_dir)
    # 同一个英文名只用一个中文名：分部名和产品分组名对得上时，都用术语表里的领域译名，没有再用分部的中文名
    area_by = {_canon(a): a for a in areas}
    for r in profile["filings"]["segments"]:
        if r["axis"] != "segment":
            continue
        a = area_by.get(_canon(r["en"]))
        one = ((g_areas.get(a) or {}).get("zh") if a else None) or next((v.get("zh") for k, v in g_areas.items() if _canon(k) == _canon(r["en"])), None)
        if one:
            r["zh"] = one
        if a and not (g_areas.get(a) or {}).get("zh") and r["zh"]:
            profile["area_zh"][a] = r["zh"]
    cik = co.get("sec_cik")
    if not cik and co.get("source") == "sec":
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(data_dir))), "state", co["id"], "state.json")
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                cik = json.load(f).get("cik")
    if str(cik).isdigit():
        profile["cik"] = str(int(cik))
    axes = {r.get("axis") for r in segments if _num(r.get("value")) is not None}
    missing = [x for x in src["missing"] if x != "分产品、分业务和分地区的收入"]
    missing.extend(name for key, name in (("product", "分产品收入"), ("segment", "业务分部收入"), ("geography", "分地区收入")) if key not in axes)
    product_note = PRODUCT_NOTE if has_products else NO_PRODUCT_NOTE
    if co["id"] == "hengrui":
        profile["cadence_note"] = "季度按创新药销售及营收差额。半年按商品类型（2024）或收入类型（2025 起），年报按全品种治疗领域。各口径不相加。"
        product_note += profile["cadence_note"] + " 创新药季度收入按本年累计分类逐期相减，原表按亿元保留两位小数。"
    if co["id"] == "unitedimaging":
        profile["cadence_note"] = "半年按收入附注的设备、维修、软件及其他业务列示。下半年为全年减上半年。"
        product_note += profile["cadence_note"]
    if co["id"] == "hutchmed":
        product_note += " 半年按 6-K 收入附注的销售、分销、服务和许可等类别列示，下半年由年报减上半年取得。"
    if product_sources:
        product_note += " 季度产品取自公司季度业绩表，年度优先采用原始年报。单季销售额不含单列的其他收入，产品归类和四舍五入可造成跨期差异。"
        if has_split:
            missing = [x for x in missing if x != "分产品的美国与国际拆分"]
    if "product" in axes and co.get("source") == "sec":
        product_note += " 产品中文名只采用已核实的公司用名，其他产品保留申报原名。"
    fy_note = ("财年截至 %d 月，季度和年份都按财年编号（例如 %s 财年第一季度）。" % (profile["fiscal_year_end_month"], "2027")) if fiscal else ""
    eyebrow = "%s · %s · %s财务，金额为%s" % (e(en), e(_listing(co)), "半年度" if mode == "h" else "季度", cname)
    if fiscal:
        eyebrow += " · 财年截至 %d 月" % profile["fiscal_year_end_month"]
    title = '%s <span class="ly-en">%s Financial Dashboard</span>' % (e(_join_zh(zh, "财务看板")), e(en))
    subs = {
        # 原始拆分表：分部、地区在收入构成卡底部；没有真产品时，分产品那张表（其实是业务线、收入类型）也在这里
        "segments-link": "KEEP" if axes & {"segment", "geography"} or ("product" in axes and not real_products) else None,
        "product-raw": "KEEP" if "product" in axes and real_products else None,
        "eyebrow": eyebrow,
        "title": title,
        "eps-ng": None,
        "tv-area": None if area_is_segment else (AREA_WORD[area_word][0] if area_split else "营收合计"),
        "tv-segment": "KEEP" if has_segment else None,
        "tv-region": "KEEP" if has_region else None,
        "cv-area": AREA_WORD[area_word][1] if area_split else None,
        "cv-segment": "KEEP" if has_segment else None,
        "cv-region": "地区" if has_region else None,
        "bs-note": "季度视图取当季末，年度视图取年末（当年未满四个季度时取最近一个季度末）。同比是与去年同一时点相比；有息负债取公司披露的债务合计，报表没有单列时取资金层同一报表日的债务科目并注明。净现金见「现金与资金」。",
        "area-word": "公司披露的业务或领域",
        "p-split": "KEEP" if has_split else None,
        "p-us": "KEEP" if has_split else None,
        "p-intl": "KEEP" if has_split else None,
        # 每个产品都画销售走势：有美国 / 国际拆分画两层，没有就画合计。事件标在柱子上方，热力图看不出事件（page/contract.json 的 product.curve）
        "p-chart": "KEEP" if real_products else None,
        "stmt-note": src["basis"] + '。每股收益按对应报告期列示。季报、半年报和年报分别比较。',
        "ev-note": "取自公司官网新闻稿（GPT 检索、规则核对后收录），所选季度的事件会高亮。标题链接到原文；点击一行把整页切换到该季度。",
        "notes": NOTES.format(zh=e(zh), fy_note=fy_note, mz_note=MZ_NOTE if has_mz else "", source=src["notes"].format(zh=e(zh)),
                              purchases="员工福利信托购股" if co["id"] == "azn" else "回购",
                              basis=src["basis"], update=src["update"], products=product_note,
                              missing="".join("<li>%s</li>" % x for x in missing)),
        "mix": "KEEP" if has_mix else None,
        "mix-ctrl": "KEEP" if has_mix else None,
        "heat-ctrl": "KEEP" if real_products else None,
        "p-heading": "KEEP" if real_products else None,
        "p-pill": "KEEP" if real_products else None,
        "product-detail": "KEEP" if real_products else None,
        "heat": "KEEP" if real_products else None,
        "products": "KEEP" if real_products else None,
        "tv-seg": "KEEP" if has_mix else None,
        "trend-note": "按原报告期间展示收入，分部和地区仅列可与总营收核对的期间。同比变化比较上年同期，点击柱子选择期间。" if has_segment or has_region else "按原报告期间展示营收。" if not area_split else "按原报告期间展示收入，未收录产品拆分的期间只列总营收。切换到同比变化可查看相对上年同期的增减。点击柱子选择期间。",
    }
    if mode == "h":
        subs.update({
            "tg-q": "季度" if cadence == "q" else "半年",
            "bg-q": "半年",
            "bst-note": "每根柱子是一个半年末的资产（或负债与股东权益）构成，单位亿美元；折线是资产负债率。年度视图每根柱子是年末（标 * 的年份只有上半年，取上半年末）。点击柱子把整页切换到该期间。",
            "latest-btn": "回到最新一期",
            "range-note": '数据范围 <span data-draw="qtext" data-k="range" data-source="kpi">—</span>。' + src.get("half_why", "这家公司只发布中期报告和年报，一年两期（上半年、下半年）") + '；可以按年份看全年（当年为年初至今），也可以看单个半年；点击图表里的期间或年份，整页都会切换过去。',
            "bs-note": "半年视图取半年末，年度视图取年末（当年只有上半年时取上半年末）。同比是与去年同一时点相比；有息负债取公司披露的借款合计，报表没有单列时取资金层同一报表日的债务科目并注明。净现金见「现金与资金」。",
        })
    if real_products:
        if cadence == "y":
            subs["hg-q"] = None
        elif cadence == "h":
            subs["hg-q"] = "半年"
    # 只看最近一年（最近 4 期）：以前偶尔有授权收入、现在没有营收的公司，按没有营收处理
    recent = sorted(income, key=lambda r: (r.get("period_end") or "", r.get("months") or ""))[-4:]
    # 收入构成卡：有公司自己的拆分，或者有分部、地区的原始拆分表（分产品的原表在产品热力图卡里）
    mix_card = has_mix or bool(axes & {"segment", "geography"}) or ("product" in axes and not real_products)
    # 产品版图：至少有一期列出三项以上产品才生成（只有一两项时，版图就是热力图里那一两行）
    per_count = Counter(r["quarter"] for r in products if r.get("kind") in ("product", "") and not r.get("placeholder") and (r["total"] or 0) > 0)
    product_tree = max(per_count.values(), default=0) > 2
    source_key = _source_key(co, data_dir, income)
    flags = page_flags(income, has_products=real_products, has_mix=mix_card, has_prv=has_prv, product_tree=product_tree)
    has_op = any(_num(r.get("operating_income")) is not None for r in recent)
    subs.update(card_subs(has_revenue=flags["has_revenue"], has_products=real_products,
                          has_mix=mix_card, has_prv=has_prv, subs=subs, has_iprd=flags["has_iprd"],
                          us_quarterly=source_key == "sec", product_tree=product_tree, has_op=has_op))
    replace = [] if cur == "USD" else [("美元", cz)]
    if not set(co.get("categories") or []) & PHARMA:
        # 器械、CRO与工具、计算公司：产品板块叫“产品线”，事件检索不提药名（docs/page-design.md E）
        replace += [('产品 <span class="ly-en">Products</span></h2>', '产品线 <span class="ly-en">Product lines</span></h2>'),
                    ('placeholder="搜索药名、研发代号、事件或日期"', 'placeholder="搜索产品、事件或日期"')]
    downloads = [(fn, label) for fn, label in (("income.csv", "利润表"), ("balance.csv", "资产负债表"), ("cashflow.csv", "现金流量表"),
                                                ("segments.csv", "收入构成"), ("events.json", "重大事件"))
                 if os.path.exists(os.path.join(data_dir, fn))]
    return {
        "rows": rows, "profile": profile, "subs": subs,
        "title": "%s · %s" % (_join_zh(zh, "财务看板"), en),
        "description": "%s（%s）季度财务数据看板：营收、利润、产品与业务构成、资产负债表，每天自动检查更新。" % (zh, en),
        "footer": "非官方看板，仅供参考，不构成投资建议。" + src["footer"].format(zh=zh),
        "downloads": downloads,
        "replace": replace,
        "warnings": (["资产负债表有 %d 期取数可疑（最近一期：%s）" % (len(bs_warn), bs_warn[-1])] if bs_warn else []),
        "flags": flags, "source_key": source_key,
    }


def page_flags(income, has_products, has_mix, has_prv, product_tree=None):
    """页面出现条件要用的几个事实（page_contents.conditions_for）。只看最近一年（最近 4 期）判断有没有营收：
    以前偶尔有授权收入、现在没有营收的公司，按没有营收处理；外购在研看最近 8 期有没有披露值。"""
    rows = sorted(income, key=lambda r: (r.get("period_end") or "", r.get("months") or ""))
    return {"has_revenue": any((_num(r.get("revenue")) or 0) > 0 for r in rows[-4:]), "has_products": bool(has_products),
            "has_mix": bool(has_mix), "has_prv": bool(has_prv), "mode": period_mode(income),
            "product_tree": bool(has_products if product_tree is None else has_products and product_tree),
            "has_iprd": any(_num(r.get("acquired_iprd")) is not None for r in rows[-8:])}


SOURCES = {
    "sec": {
        "notes": "{zh}向美国证监会（SEC）提交的 10-Q、10-K：利润表和资产负债表取自 SEC 的 XBRL 标准科目，分产品（业务）收入和分地区收入取自每份申报的 XBRL 收入附注。第四季度为全年减去前三季度。",
        "basis": "GAAP 口径",
        "footer": "数据来自{zh}向美国证监会（SEC）提交的 10-Q、10-K（XBRL 财务数据）。",
        "update": "每天检查 SEC 的新申报，核对通过（毛利 = 营收 − 营业成本，净利润 = 税前利润 − 所得税 + 税后单列项目，资产 = 负债 + 夹层权益 + 股东权益，四个季度之和 = 全年，各产品之和 = 营收）才写入。",
        "missing": ["价格、汇率与销量拆分", "分产品的美国与国际拆分", "公司自己公布的非 GAAP 数字"],
    },
    "sec_foreign": {
        "half_why": "这家公司向 SEC 提交的结构化财务数据（XBRL）只有中期报告和年报，一年两期（上半年、下半年）；主报表按半年列示，产品收入按可核实的原始披露期间独立展示",
        "notes": "{zh}向美国证监会（SEC）提交的 20-F 年报和随 6-K 提交的中期报告：利润表、资产负债表和现金流量表取自申报里的 XBRL 标准科目（国际财务报告准则）。下半年为全年减去上半年；按季度申报的公司，第四季度为全年减去前三季度。",
        "basis": "国际财务报告准则口径",
        "footer": "数据来自{zh}向美国证监会（SEC）提交的 20-F 和 6-K（XBRL 财务数据）。",
        "update": "每天检查 SEC 的新申报，核对通过（毛利 = 营收 − 营业成本，净利润 = 税前利润 − 所得税 + 税后单列项目，资产 = 负债 + 夹层权益 + 股东权益，各期之和 = 全年）才写入。",
        "missing": ["分产品、分业务和分地区的收入", "价格、汇率与销量拆分", "公司自己公布的核心（非国际财务报告准则）数字"],
    },
    "sec_release": {
        "notes": "{zh}随 6-K 向美国证监会（SEC）提交的季度业绩公告：程序读出公告里的利润表、资产负债表和现金流量表（年初至今本期与上年同期两列），第二、三、四季度由年初至今相减得出（例如第四季度 = 全年 − 前三季度）。每个全年都和 20-F 年报里的 XBRL 数核对过。",
        "basis": "国际财务报告准则口径",
        "footer": "数据来自{zh}随 6-K 向美国证监会（SEC）提交的季度业绩公告，全年数与 20-F 年报核对。",
        "update": "每天检查 SEC 的新公告，核对通过（毛利 = 营收 − 营业成本，从营收逐行加到税前利润，净利润 = 税前利润 − 所得税 + 税后单列项目，资产 = 负债 + 夹层权益 + 股东权益，同一期间在不同公告里一致，全年 = 20-F）才写入。",
        "missing": ["分产品、分业务和分地区的收入", "价格、汇率与销量拆分", "公司自己公布的核心（非国际财务报告准则）数字"],
    },
    "sec_foreign_us": {
        "notes": "{zh}向美国证监会（SEC）提交的 20-F 年报和随 6-K 提交的中期报告：利润表、资产负债表和现金流量表取自申报里的 XBRL 标准科目（美国公认会计准则）。下半年为全年减去上半年。",
        "basis": "GAAP 口径",
        "footer": "数据来自{zh}向美国证监会（SEC）提交的 20-F 和 6-K（XBRL 财务数据）。",
        "update": "每天检查 SEC 的新申报，核对通过（毛利 = 营收 − 营业成本，净利润 = 税前利润 − 所得税 + 税后单列项目，资产 = 负债 + 夹层权益 + 股东权益，上半年 + 下半年 = 全年）才写入。",
        "missing": ["分产品、分业务和分地区的收入", "价格、汇率与销量拆分", "公司自己公布的非 GAAP 数字"],
    },
    "cninfo": {
        "notes": "{zh}在巨潮资讯发布的一季报、半年报、三季报和年报（PDF）：程序读出合并利润表和合并资产负债表，按财政部统一格式的行名对照。第二、第四季度由累计数相减得出（例如第四季度 = 全年 − 前三季度）。",
        "basis": "中国企业会计准则口径",
        "footer": "数据来自{zh}在巨潮资讯发布的定期报告（PDF）。",
        "update": "每天检查巨潮资讯的新报告，核对通过（小计与合计、净利润 = 利润总额 − 所得税、资产 = 负债 + 权益、各期之和 = 全年）才写入。",
        "missing": ["价格、汇率与销量拆分", "非公认会计准则（经调整）数字"],
    },
    "hkex": {
        "notes": "{zh}在港交所披露易发布的业绩公告、中期报告和年报（PDF）：程序读出综合损益表和综合财务状况表，同一期间的公告和报告必须一致。下半年由全年减去上半年得出。",
        "basis": "国际财务报告准则口径",
        "footer": "数据来自{zh}在港交所披露易发布的业绩公告和定期报告（PDF）。",
        "update": "每天检查港交所披露易的新公告，核对通过（小计与合计、资产 = 负债 + 权益、上半年 + 下半年 = 全年）才写入。",
        "missing": ["价格、汇率与销量拆分", "非国际财务报告准则（经调整）数字"],
    },
}
PRODUCT_NOTE = "产品按公司在收入附注里给出的分组归类（业务分部或治疗领域），同一产品取最近一期的名称和分组，历史期间也按这个归类；没有分组的归入“其他”。有的公司只按业务线或收入类型披露，这里照样列出。年度优先采用年报，未收录全年数字时仅合计连续完整期间。半年或全年数不平摊至季度。"
NO_PRODUCT_NOTE = "暂未收录分产品收入。趋势图展示总营收。"

NOTES = """<summary>数据来源与口径</summary>
    <dl>
      <dt>来源</dt><dd>{source}</dd>
      <dt>口径</dt><dd>金额为{basis}、百万美元；“亿美元”是换算后的显示单位。{fy_note}</dd>
      <dt>分组与产品</dt><dd>{products}</dd>
      <dt>其他营业费用</dt><dd>毛利减去研发、销售管理、外购在研和营业利润后的差额，由营业利润倒算得出，通常包括无形资产摊销、减值和重组费用。其他收支净额为税前利润减营业利润。</dd>
      <dt>年度口径</dt><dd>利润表用公司公布的全年数字；当年未满一年时，把已公布的期间相加得到年初至今，只与上年相同期间之和比较（每股收益只取相同期间原表，不按季度相加）。</dd>
      <dt>资产负债表</dt><dd>非流动资产合计取总资产减流动资产。明细按同一期末、同一币种的财报科目列示，余额按合计扣除已列项计算。长期投资、商誉及无形资产、固定资产在结构图中分别汇总。短期和长期债务需与有息负债合计核对，应付款按原报表口径列示。未能核对的部分保留在对应负债余额内。有息负债取债务合计。{mz_note}</dd>
      <dt>现金流量</dt><dd>经营现金流、资本开支、自由现金流、分红和{purchases}取自统一格式的现金流量表（来源同上），单季（半年）由年初至今相减得出。</dd>
      <dt data-co="fund-dt">现金与资金</dt><dd data-co="fund-dd">资金层（仓库 agent/funding，每个工作日）计算可用资金、月消耗、现金跑道和分级；美股 10-K / 10-Q 申报人另读 SEC 的 XBRL 财务数据和申报正文（公司指引原话、持续经营存疑、报表日后到账的融资、融资申报、股本变化），其余公司的现金与经营现金流取自本看板的报表。分级规则见“现金与资金”卡片。</dd>
      <dt data-co="mk-dt">股价与估值</dt><dd data-co="mk-dd">行情取自腾讯行情（免费第三方，C 级），美股市值用 10-Q / 10-K 封面上的流通股数核对；汇率为欧洲央行参考汇率。</dd>
      <dt>地区</dt><dd>取自收入附注的分地区收入，只显示各地区之和与营收对得上的期间；地区同比为与去年同期相比算出。</dd>
      <dt>自动更新</dt><dd>{update}</dd>
    </dl>
    <p class="ly-notes-sub">尚未包含</p>
    <ul>
      {missing}
      <li data-co="miss-cf">现金流量表</li>
      <li>研发管线进展</li>
      <li data-co="miss-mk">股价与估值</li>
    </ul>"""


MZ_NOTE = "这家公司有夹层权益（可赎回少数股东权益、上市前的可转换优先股等，列在负债和权益之间），单独列示，不计入负债合计和资产负债率。"


def _element_span(s, key):
    """找到带 data-co="key" 的元素：返回 (开始标签起点, 开始标签终点, 结束标签起点, 结束标签终点)。同名标签嵌套时按层数配对。"""
    m = re.search(r'<([a-zA-Z0-9]+)\b[^>]*\bdata-co="%s"[^>]*>' % re.escape(key), s)
    if not m:
        raise KeyError("页面里没有 data-co=%s" % key)
    tag = m.group(1)
    depth, pos = 1, m.end()
    pat = re.compile(r"<(/?)%s\b[^>]*>" % tag)
    while depth:
        t = pat.search(s, pos)
        if not t:
            raise ValueError("data-co=%s 的元素没有闭合" % key)
        depth += -1 if t.group(1) else 1
        pos = t.end()
    return m.start(), m.end(), t.start(), t.end()


# 每张卡片里由 pagedata 替换的元素：卡片整块删掉时这些键先去掉（apply_subs 按顺序处理，找不到元素会报错）
CARD_KEYS = {
    "trend-card": ("tv-seg", "tv-area", "tv-segment", "tv-region", "trend-note", "tg-q"),
    "mix-card": ("mix", "mix-ctrl", "cv-area", "cv-segment", "cv-region", "segments-link"),
    "growth-card": ("growth", "growth-name", "growth-ctrl"),
    "heat-card": ("heat", "heat-ctrl", "hg-q", "product-raw"),
    "tree-card": ("products", "area-word"),
    "product-card": ("product-detail", "p-heading", "p-pill", "p-split", "p-us", "p-intl", "p-chart"),
    "flow-card": (),
}
RND_CARD = ('\n      <p class="ly-kpi-label">研发投入 <span class="ly-en">R&amp;D expense</span></p>\n'
            '      <p class="ly-kpi-value"><span class="ly-kpi-num" data-draw="kpinum" data-k="rnd_yi">—</span><span class="ly-kpi-unit">亿美元</span></p>\n'
            '      <p class="ly-kpi-delta">同比 <span data-draw="kpidelta" data-k="rnd_yoy">—</span></p>\n'
            '      <div class="ly-spark" data-draw="spark" data-k="rnd_yi" data-source="kpi"></div>\n    ')

AREA_WORD = {"group": ('按分组 <span class="ly-en">By group</span>', "分组"),
             "line": ('按业务线 <span class="ly-en">By business line</span>', "业务线"),
             "revenue_type": ('按收入类型 <span class="ly-en">By revenue type</span>', "收入类型")}

# 利润表没有经营利润一行的公司（多数港股）：营业利润率卡换成税前利润率（docs/page-design.md D）
PRETAX_CARD = ('\n      <p class="ly-kpi-label">税前利润率 <span class="ly-en">Pretax margin</span></p>\n'
               '      <p class="ly-kpi-value"><span class="ly-kpi-num" data-draw="kpinum" data-k="pretax_margin">—</span></p>\n'
               '      <p class="ly-kpi-delta">同比 <span data-draw="kpidelta" data-k="pretax_margin_pp">—</span> 个百分点 · 利润表没有经营利润一行，按税前利润算</p>\n'
               '      <div class="ly-spark" data-draw="spark" data-k="pretax_margin" data-source="kpi"></div>\n    ')


def card_subs(has_revenue, has_products, has_mix, has_prv, subs, has_iprd=True, us_quarterly=True, product_tree=None, has_op=True):
    """没有数据的模块整块不生成（不再放“暂未收录”的空卡片，也不在产品模块里塞利润表片段）。返回要追加的替换；会从 subs 里去掉被删卡片内部的键。

    has_iprd：最近 8 期披露过外购在研（营业利润率卡的副行、营收去向的说明）；us_quarterly：向 SEC 交 10-Q / 10-K（估值卡的股本核对说明）；
    product_tree：至少有一期列出三项以上产品（产品版图）；has_op：最近 4 期利润表有经营利润一行（没有时营业利润率卡换成税前利润率）。"""
    product_tree = has_products if product_tree is None else (has_products and product_tree)
    drop = {"growth-card": not has_prv, "heat-card": not has_products, "tree-card": not product_tree,
            "product-card": not has_products, "mix-card": not has_mix, "trend-card": not has_revenue, "flow-card": not has_revenue}
    # 营业利润率卡里的外购在研副行在卡片之前处理（apply_subs 按顺序找元素，卡片整块删掉或换掉以后就找不到了）
    out = {"kpi-iprd": "KEEP" if has_iprd else None, "flow-iprd": "KEEP" if has_iprd else None,
           "mk-shares": "KEEP" if us_quarterly else None}
    if has_prv:
        out.update({"growth": "KEEP", "growth-name": "KEEP", "growth-ctrl": "KEEP"})
    for card, gone in drop.items():
        if gone:
            for k in CARD_KEYS[card]:
                subs.pop(k, None)
                out.pop(k, None)
        out[card] = None if gone else "KEEP"
    if has_revenue and not has_op:
        out["kpi-op"] = PRETAX_CARD
    if not has_revenue:
        # 没有营收的公司：营收、毛利率、营业利润率三张卡没有数，研发费用率换成研发投入金额
        out.update({"kpi-rev": None, "kpi-gross": None, "kpi-op": None, "kpi-rnd": RND_CARD})
    return out


def apply_subs(body, subs):
    """把 page/index.html 里带 data-co 的元素换成这家公司的文字：值为 None 删除整个元素，"KEEP" 原样保留，其余替换元素内部。"""
    for key, val in subs.items():
        a, b, c, d = _element_span(body, key)
        if val is None:
            # 连同前面的缩进和换行一起删掉
            a2 = a
            while a2 > 0 and body[a2 - 1] in " \t":
                a2 -= 1
            if a2 > 0 and body[a2 - 1] == "\n" and body[d:d + 1] == "\n":
                a2 -= 1
            body = body[:a2] + body[d:]
        elif val != "KEEP":
            body = body[:b] + val + body[c:]
    return body
