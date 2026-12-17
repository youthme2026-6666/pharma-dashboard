"""公司页的“现金流量”“现金与资金”“股价与估值”三块：把统一格式的现金流量表和资金层的输出（agent/funding/out/funding.json）
换成页面读的几个数据集。只搬运、按报表日对齐，不另算数；数都写明从哪来。

数据集（都是平的行，和其他 7 个数据集一样嵌进页面）：
- cash_flow：每期一行（季度，港股为半年）：经营现金流、资本开支、自由现金流、分红、回购（统一格式 cashflow.csv），
  美股另有股权融资、借款所得（资金层按 SEC 申报算的单季数，按期末日期对上）。期间名和利润表一致（2026Q3、2026H1）。
- funding：一行，资金层对这家公司的结论（可用资金、消耗、跑道、分级、指引原话、市值……），见 funding.json 的口径。
- funding_series：资金层的季末（半年末）可用资金、有息负债（同一取法，算净现金走势）和单期经营现金流。
- funding_events：融资相关申报（424B、S-3、8-K 1.01 / 2.03 / 3.02 等），最近的在前。
- price_weekly：周收盘价（行情，C 级）。
资金层没有这家公司时，后四个数据集为空，页面上对应的两块整块不出现。
"""
import csv
import json
import os

FUNDING_PATH = os.path.join("agent", "funding", "out", "funding.json")


def load_funding(root):
    """{看板 id: 资金层条目}，加上整份输出的公共部分（截至日期、门槛、汇率）。读不到时返回空。"""
    path = os.path.join(root, FUNDING_PATH)
    if not os.path.exists(path):
        return {}, {}
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    by_dash = {c["dash"]: c for c in doc.get("companies", []) if c.get("dash")}
    common = {"asof": doc.get("asof"), "thresholds": doc.get("thresholds") or {}, "fx": doc.get("fx") or {},
              "by_id": {c["id"]: c for c in doc.get("companies", [])}}
    return by_dash, common


def match(co, by_dash, common):
    """看板公司 → 资金层条目：先按看板 id；资金层还没登记看板 id 时（刚接入的公司），按上市代码对（美股代码、0853.HK、603259.SH）。"""
    if co["id"] in by_dash:
        return by_dash[co["id"]]
    by_id = common.get("by_id") or {}
    for l in co.get("listings") or []:
        ex, code = l.get("exchange"), str(l.get("code") or "")
        key = code.upper() if ex in ("NYSE", "NASDAQ") else "%s.HK" % code.lstrip("0").zfill(4) if ex == "HKEX" else \
            "%s.%s" % (code, {"SSE": "SH", "SZSE": "SZ"}.get(ex, ""))
        f = by_id.get(key)
        if f and not f.get("dash"):
            return f
    return None


def _num(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def cash_flow_rows(data_dir, series=None):
    path = os.path.join(data_dir, "cashflow.csv")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    fps = {r.get("fiscal_period") for r in rows}
    want = ("Q1", "Q2", "Q3", "Q4") if fps & {"Q1", "Q2", "Q3", "Q4"} else ("H1", "H2")
    fin = {s["end"]: s for s in series or []}
    out = []
    for r in rows:
        if r.get("fiscal_period") not in want + ("H1", "FY"):
            continue
        # 期末相同不代表跨度相同，不能把单季融资直接配到全年。
        cumulative = r["fiscal_period"] not in want
        s = {} if cumulative else fin.get(r.get("period_end"), {})
        out.append({"cumulative": 1 if cumulative else 0, "quarter": "%s%s" % (str(r["fiscal_year"]).strip(), r["fiscal_period"]), "period_end": r.get("period_end"),
                    "months": _num(r.get("months")), "cfo": _num(r.get("cfo")), "capex": _num(r.get("capex")), "fcf": _num(r.get("fcf")),
                    "dividends_paid": _num(r.get("dividends_paid")), "buybacks": _num(r.get("buybacks")),
                    "equity_in": _num(s.get("equity_in")), "debt_in": _num(s.get("debt_in")), "basis": r.get("basis"), "source": r.get("source")})
    return sorted(out, key=lambda r: r["period_end"] or "")


def _guide(f):
    g = next((x for x in f.get("guidance") or [] if x.get("until")), None) or ((f.get("guidance") or [None])[0])
    if not g:
        return {}
    u = g.get("until") or {}
    return {"guide_label": u.get("label"), "guide_end": u.get("e"), "guide_kind": u.get("kind"), "guide_text": g.get("text"),
            "guide_url": g.get("url"), "guide_form": "%s %s" % (g.get("form", ""), g.get("date", ""))}


def funding_rows(f, common):
    """资金层条目 → 一行（funding）+ 三张小表。"""
    if not f or not f.get("metrics"):
        return {"funding": [], "funding_series": [], "funding_events": [], "price_weekly": []}
    m, md, rw = f["metrics"], f.get("market_data") or {}, f.get("runway") or {}
    q, y = rw.get("q") or {}, rw.get("4q") or {}
    post, doubt = m.get("post") or {}, (f.get("doubt") or [None])[0] or {}
    past = (f.get("doubt_past") or [None])[0] or {}
    th = common.get("thresholds") or {}
    row = {
        "id": f["id"], "asof": m.get("asof"), "funding_asof": common.get("asof"), "source_kind": f.get("source_kind"), "source": m.get("source"),
        "currency": m.get("currency"), "half": bool(m.get("half_yearly")),
        "liquidity": m.get("liquidity"), "liquidity_book": m.get("liquidity_book", m.get("liquidity")), "cash": m.get("cash"),
        "sti": m.get("sti"), "lti": m.get("lti"), "debt": m.get("debt"), "debt_note": m.get("debt_note"),
        "net_cash": None if m.get("liquidity") is None or m.get("debt") is None else round(m["liquidity"] - m["debt"], 1),
        "burn_q": m.get("burn_q"), "burn_4q": m.get("burn_4q"), "cfo_4q": m.get("cfo_4q"),
        "runway_q": q.get("months"), "runway_q_end": q.get("end"), "runway_4q": y.get("months"), "runway_4q_end": y.get("end"),
        "runway_left": y.get("left") if y.get("left") is not None else q.get("left"),
        "self_funded": bool(y.get("self_funded") and (q.get("self_funded") or not q)),
        "risk": f.get("risk"), "risk_why": f.get("risk_why"), "tier_tight": th.get("tight"), "tier_watch": th.get("watch"),
        "equity_in_4q": m.get("equity_in_4q"), "debt_in_4q": m.get("debt_in_4q"), "dilution_1y": f.get("dilution_1y"),
        "shares_m": m.get("shares_m"),
        "post_amount": post.get("amount"), "post_text": post.get("text"), "post_url": post.get("url"), "post_gross": post.get("gross"),
        "post_form": ("%s %s" % (post.get("form", ""), post.get("report_date", ""))).strip() or None,
        "doubt_text": doubt.get("text"), "doubt_url": doubt.get("url"), "doubt_form": ("%s %s" % (doubt.get("form", ""), doubt.get("date", ""))).strip() or None,
        "doubt_past_form": ("%s %s" % (past.get("form", ""), past.get("date", ""))).strip() or None, "doubt_past_url": past.get("url"),
        "flags": " | ".join(f.get("flags") or []) or None,
        "mcap": md.get("mcap"), "mcap_ccy": md.get("ccy"), "mcap_how": md.get("mcap_how"), "mcap_rc": md.get("mcap_rc"),
        "fx_rate": md.get("fx_rate"), "fx_date": md.get("fx_date"),
        "price": md.get("price"), "price_date": md.get("price_date"), "chg_1y": md.get("chg_1y"), "ev": md.get("ev"),
        "ev_to_rev": md.get("ev_to_rev"), "cash_to_mcap": md.get("cash_to_mcap"), "quote_source": md.get("source"),
        # 企业价值 / 营收的分母：季报公司是近四季；港股、A 股和外国发行人是最近一个财年的全年营收（agent/funding/build.py）
        "rev_fy": bool(m.get("revenue_is_fy")),
        "quote_symbol": md.get("symbol"),
    }
    row.update(_guide(f))
    series = [{"end": s.get("end"), "period": s.get("fp"), "liq": s.get("liq"), "debt": s.get("debt"), "cfo": s.get("cfo")} for s in m.get("series") or []]
    events = [{"date": e.get("date"), "form": e.get("form"), "what": e.get("what") or e.get("type"), "url": e.get("url")}
              for e in (f.get("events") or [])[:20]]
    weekly = [{"date": d, "close": c} for d, c in md.get("weekly") or []]
    return {"funding": [row], "funding_series": series, "funding_events": events, "price_weekly": weekly}


def page_rows(data_dir, f, common):
    """这家公司页面要多嵌的数据集。"""
    out = funding_rows(f, common)
    out["cash_flow"] = cash_flow_rows(data_dir, (f or {}).get("metrics", {}).get("series") if f else None)
    return out


def has_net_debt(f):
    """有息负债多于可用资金、近四季经营现金流为正（page/contents.json 的条件“有净负债”）。"""
    return bool(f) and f.get("net_cash") is not None and f["net_cash"] < 0 and (f.get("cfo_4q") or 0) > 0


def drops(rows):
    """没有数据的块整块删掉（page/index.html 里带 data-co 的元素）；有数据时删掉“尚未包含”里对应的条目。"""
    have_f = bool(rows.get("funding"))
    have_mk = have_f and rows["funding"][0].get("mcap") is not None
    have_cf = bool(rows.get("cash_flow"))
    d = {}
    if have_f:
        # 经营现金流为正（自给）：月消耗、跑道、分级三张卡没有意义，换成一句话；否则去掉那句话
        # 分级在跑道条里，先删里面的再删外面的（apply_subs 按顺序找元素）
        if rows["funding"][0].get("self_funded"):
            d.update({"fd-burn": None, "fd-tier": None, "fd-runway": None})
        else:
            d["fd-self"] = None
        # 净负债 ÷ 近四季经营现金流（几年的经营现金流能还清）：只在有净负债、经营现金流为正时有意义
        if not has_net_debt(rows["funding"][0]):
            d["fd-lev"] = None
        # 只有半年报的公司（港股、A 股）没有“近四季”，平均按最近两个半年
        if rows["funding"][0].get("half"):
            d["fd-avg"] = "按最近两个半年平均"
    if not have_f:
        d["fd-avg"] = None          # 卡片里的元素先删（apply_subs 按顺序找元素，整块删掉以后就找不到了）
        d.update({"funds": None, "fund-dt": None, "fund-dd": None})
    if not have_mk:
        d.update({"market": None, "mk-dt": None, "mk-dd": None})
    else:
        d["miss-mk"] = None
        if rows["funding"][0].get("rev_fy"):
            d["mk-evrev"] = '企业价值 / 最近一个财年营收 <span class="ly-en">EV / revenue (last fiscal year)</span>'
    if not have_cf:
        d.update({"cashflow": None})
    else:
        d["miss-cf"] = None
    return d
