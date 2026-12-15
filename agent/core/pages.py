"""第 2 阶段：横向比较表（/compare/）。公司详情页见 agent/core/pagedata.py（所有公司用礼来的页面）。

页面只放静态文字（中英对照）和全部公司的统一格式数据（嵌在页面里的 JSON）；数字全部由 agent/web/cp.js 算出、画出，
页面代码里不写死任何财务数字。CSS 类 co-（通用部件）、cp-（比较表）；颜色、字号、间距只用 agent/web/theme.css 里的设计变量。
"""
import html
import json
import os

from . import registry as RG
from .store import UnifiedStore
from .segment_names import public_zh, public_en
from .schema import INCOME, BALANCE, CASHFLOW

SOURCES = {"sec": ("美国证券交易委员会（SEC）申报文件", "SEC filings (10-K, 10-Q, 8-K)"),
           "hkex": ("港交所披露易：业绩公告、中期报告、年度报告", "HKEXnews: results announcements, interim and annual reports"),
           "cninfo": ("巨潮资讯：一季报、半年报、三季报、年报", "CNINFO: quarterly, interim and annual reports"),
           "lilly_deep": ("礼来投资者关系网站财务数据表与 SEC 申报", "Lilly IR financial tables and SEC filings")}
ICON = ("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 16 16%27%3E%3Crect x=%271%27 y=%279%27 "
        "width=%273%27 height=%276%27 fill=%27%232a78d6%27/%3E%3Crect x=%276.5%27 y=%275%27 width=%273%27 height=%2710%27 fill=%27%231baf7a%27/%3E"
        "%3Crect x=%2712%27 y=%271%27 width=%273%27 height=%2714%27 fill=%27%23eb6834%27/%3E%3C/svg%3E")


def _n(v):
    if v in (None, ""):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f.is_integer() and abs(f) < 1e15 else round(f, 6)


def _period(r):
    return {"fy": str(r["fiscal_year"]), "fp": r["fiscal_period"], "ps": r.get("period_start", ""), "pe": r["period_end"],
            "m": int(float(r.get("months") or 0)) if r.get("months") not in (None, "") else None, "basis": r.get("basis", ""), "src": r.get("source", "")}


def company_data(data_dir, segments=True, sources=True):
    """统一格式四个文件 → 页面用的紧凑 JSON（数字转成数，空的留 null）。"""
    st = UnifiedStore(data_dir)
    inc, cf, bs, seg = [], [], [], []
    for r in st.rows["income"]:
        d = _period(r)
        d.update({k: _n(r.get(k)) for k in INCOME})
        inc.append(d)
    for r in st.rows["cashflow"]:
        d = _period(r)
        d.update({k: _n(r.get(k)) for k in CASHFLOW})
        cf.append(d)
    for r in st.rows["balance"]:
        d = {"fy": str(r["fiscal_year"]), "fp": r["fiscal_period"], "pe": r["period_end"], "src": r.get("source", "")}
        d.update({k: _n(r.get(k)) for k in BALANCE})
        bs.append(d)
    if segments:
        from .product_sources import merge_segments
        for r in merge_segments(data_dir, st.rows["segments"]):
            seg.append({"fy": str(r["fiscal_year"]), "fp": r["fiscal_period"], "pe": r["period_end"], "axis": r["axis"], "member": r["member"],
                        "en": public_en(r) or r.get("member") or "", "zh": public_zh(r), "v": _n(r.get("value")), "basis": r.get("basis", ""),
                        "group": r.get("group") or "", "src": r.get("source", "") if sources else "", "currency": r.get("currency"),
                        "kind": r.get("kind") or "", "scheme": r.get("scheme") or ""})
    if not sources:
        for rows in (inc, cf, bs):
            for d in rows:
                d.pop("src", None)
    return {"income": inc, "cashflow": cf, "balance": bs, "segments": seg}


def _json_script(i, obj):
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return '<script id="%s" type="application/json">%s</script>' % (i, s)


def _read(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return f.read()


def _term(glossary, k):
    t = glossary["terms"].get(k, {"zh": k, "en": ""})
    return '%s<span class="co-en">%s</span>' % (html.escape(t["zh"]), html.escape(t["en"]))


def has_data(data_dir):
    return os.path.exists(os.path.join(data_dir, "income.csv"))


def render_compare(root, reg, data_root, glossary, updated, currency_yi, pages):
    """横向比较表（HTML 字符串）。pages：已有页面的公司 id → 相对链接。"""
    e = html.escape
    cos = []
    for co in reg["companies"]:
        if co.get("status") not in ("active", "onboarding"):
            continue
        d = os.path.join(data_root, co["id"])
        if not has_data(d):
            continue
        data = company_data(d, segments=False, sources=False)
        inc = [{k: r[k] for k in ("fy", "fp", "ps", "pe", "m", "revenue", "cost_of_sales", "gross_profit", "rnd", "operating_income", "net_income")}
               for r in data["income"]]
        bs = [{k: r[k] for k in ("pe", "cash", "short_term_investments", "cash_and_sti", "total_debt", "total_liabilities", "total_assets")} for r in data["balance"]]
        cos.append({"id": co["id"], "zh": co["name_zh"], "en": co["name_en"], "cats": co["categories"], "cur": co["currency"],
                    "unit_yi": currency_yi(co["currency"]), "href": pages.get(co["id"]), "inc": inc, "bs": bs})
    T = lambda k: _term(glossary, k)  # noqa: E731
    cats = '<button type="button" data-cat="" class="on">全部<span class="co-en">All</span></button>' + "".join(
        '<button type="button" data-cat="%s">%s<span class="co-en">%s</span></button>' % (e(c["id"]), e(c["zh"]), e(c["en"]))
        for c in reg["categories"] if any(c["id"] in x["cats"] for x in cos))
    metrics = "".join('<button type="button" data-metric="%s">%s</button>' % (k, T(k)) for k in ("op_margin", "gross_margin_pct", "rnd_ratio", "net_margin", "yoy"))
    body = COMPARE.format(n=len(cos), cats=cats, metrics=metrics, t_period=T("period_end"), t_ttm=T("ttm"), updated=e(updated))
    css = _read(root, "agent/web/theme.css") + PAGE_CSS
    return PAGE.format(title="横向比较 · 医药行业财务看板", css=css, body=body,
                       data=_json_script("cp-data", {"companies": cos, "terms": glossary["terms"]}), js=_read(root, "agent/web/cp.js"))


PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="icon" href=\"""" + ICON + """\">
<style>
{css}
</style>
</head>
<body>
{body}
<div class="co-tip" data-draw="tip" hidden></div>
{data}
<script>
{js}
</script>
</body>
</html>
"""

COMPARE = """<main class="site-main"><div class="co-wrap">
<nav class="co-nav"><a href="../">← 医药行业财务看板 <span class="co-en">Pharma Financial Dashboard</span></a></nav>
<header class="co-head">
<h1>横向比较 <span class="co-en">Cross-company comparison</span></h1>
<p class="co-meta">{n} 家已有数据的公司，按报告期末日期对齐：每家取离所选期末最近的一期（前后 46 天内；财年不是自然年的公司按自己的期末）。单期可能跨越不同月数。“{t_ttm}”取最近报告期末的连续十二个月（最多向前半年或向后 31 天），实际日期见表。营收缺失时仍列出同期资产负债数据。</p>
</header>
<section class="co-panel">
<div class="cp-ctl">
<label>{t_period} <select data-draw="cp-pe"></select></label>
<span class="co-seg-btns"><button type="button" data-basis="period" class="on">单期 <span class="co-en">Single period</span></button><button type="button" data-basis="ttm">{t_ttm}</button></span>
</div>
<div class="co-seg-btns cp-cats">{cats}</div>
</section>
<section class="co-panel"><div class="co-bar-head"><h2 data-draw="cp-metric-name"></h2><div class="co-seg-btns">{metrics}</div></div>
<div data-draw="cp-chart" class="co-chart"></div>
<p class="co-note">各公司口径不同（美国通用会计准则、国际财务报告准则、中国企业会计准则），研发费用的归类、营业利润的定义也不完全一样；这里只并排看，不代表优劣。</p></section>
<section class="co-panel"><h2>比较表 <span class="co-en">Table</span> · <span data-draw="cp-count"></span></h2>
<div data-draw="cp-table"></div>
<p class="co-note">营收是各自的报告币种（亿），不同币种没有换算，所以营收一列不排序；点比率列的表头排序。</p>
<p class="co-note">未匹配到可比期间的公司　<span data-draw="cp-missing"></span></p></section>
<section class="co-panel co-about"><p>最近更新 {updated}。数据来自各公司向 SEC、港交所、上交所 / 深交所提交的官方文件。非官方看板，仅供参考，不构成投资建议。</p></section>
</div></main>
"""

PAGE_CSS = """
body { margin: 0; }
.co-wrap { max-width: 84rem; margin: 0 auto; display: flex; flex-direction: column; gap: var(--cds-gap-md); }
.co-en { color: var(--color-fg-muted); font-weight: 400; margin-left: 0.35em; font-size: 0.92em; }
.co-nav { font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); }
.co-nav a, .co-link, .co-about a, .cp-table a { color: inherit; }
.co-head h1 { font-size: var(--cds-font-size-title); font-weight: var(--cds-font-weight-medium); margin: 0 0 4px; font-family: var(--font-anthropic-serif); }
.co-meta { margin: 0 0 4px; color: var(--cds-text-secondary); display: flex; flex-wrap: wrap; gap: var(--cds-gap-xs); align-items: baseline; }
.co-code { font-variant-numeric: tabular-nums; color: var(--color-fg-muted); margin-right: var(--cds-gap-sm); }
.co-chip { font-size: var(--cds-font-size-caption); padding: 1px 6px; border-radius: 999px; background: color-mix(in srgb, var(--color-fg) 6%, transparent); }
.co-link { display: inline-block; margin-top: var(--cds-gap-xs); font-size: var(--cds-font-size-caption); }
.co-panel { background: var(--color-panel); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); padding: var(--cds-pad-lg); min-width: 0; }
.co-panel h2 { font-size: var(--cds-font-size-heading); font-weight: var(--cds-font-weight-medium); margin: 0 0 var(--cds-gap-sm); }
.co-bar-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: var(--cds-gap-sm); }
.co-seg-btns { display: inline-flex; flex-wrap: wrap; gap: 2px; }
.co-seg-btns button { font: inherit; font-size: var(--cds-font-size-caption); padding: 2px 8px; border: 1px solid var(--color-border-line); background: transparent; color: var(--cds-text-secondary); border-radius: var(--cds-radius); cursor: pointer; }
.co-seg-btns button.on { background: color-mix(in srgb, var(--color-fg) 8%, transparent); color: var(--color-fg); }
.co-seg-btns button:focus-visible, .co-bar:focus-visible { outline: 2px solid var(--cds-chart-categorical-1); outline-offset: 1px; }
.co-kpis { display: grid; grid-template-columns: repeat(auto-fill, minmax(9.5rem, 1fr)); gap: var(--cds-gap-sm) var(--cds-gap-md); margin: var(--cds-gap-sm) 0; }
.co-kpis div { min-width: 0; }
.co-kpis dt { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); }
.co-kpis dt .co-en { display: block; margin-left: 0; font-size: inherit; }
.co-kpis dd { margin: 0; font-size: var(--cds-font-size-title); font-family: var(--font-anthropic-serif); font-variant-numeric: tabular-nums lining-nums; }
.co-kpis small, .cp-table small { font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); font-family: inherit; }
.co-up { color: var(--color-ok); } .co-down { color: var(--color-bad); }
.co-tag { font-size: var(--cds-font-size-caption); padding: 0 5px; border-radius: 999px; background: color-mix(in srgb, var(--color-fg) 6%, transparent); }
.co-note, .co-unit, .co-legend { margin: var(--cds-gap-xs) 0 0; font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); }
.co-unit { margin: 0; }
.co-legend { display: flex; flex-wrap: wrap; gap: var(--cds-gap-md); color: var(--cds-text-secondary); }
.co-sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; vertical-align: -1px; }
.co-grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(22rem, 1fr)); gap: var(--cds-gap-md); }
.co-chart { min-height: 120px; }
.co-chart svg { display: block; overflow: visible; }
.co-grid { stroke: var(--cds-chart-grid); stroke-width: 1; }
.co-zero { stroke: var(--cds-chart-axis); stroke-width: 1; }
.co-cur { stroke: var(--cds-chart-axis); stroke-dasharray: 3 3; }
.co-ax { fill: var(--color-fg-muted); font-size: var(--cds-font-size-caption); font-variant-numeric: tabular-nums; }
.co-bar rect:first-child { fill: var(--cds-chart-categorical-1); opacity: 0.55; }
.co-bar.on rect:first-child { opacity: 1; }
.co-bar.der rect:first-child { opacity: 0.4; }
.co-bar.der.on rect:first-child { opacity: 0.85; }
.co-bar .hit, .co-hit { fill: transparent; cursor: pointer; }
.co-bar:hover rect:first-child { opacity: 1; }
.co-clip { stroke: var(--color-panel); stroke-width: 2; }
.co-seg { width: 100%; border-collapse: collapse; font-size: var(--cds-font-size-body); }
.co-seg th { text-align: left; font-weight: 400; padding: 3px var(--cds-gap-sm) 3px 0; width: 32%; overflow-wrap: anywhere; }
.co-seg th .co-en { display: block; margin-left: 0; font-size: var(--cds-font-size-caption); }
.co-segbar { width: 34%; }
.co-segbar span { display: block; height: 12px; border-radius: 0 2px 2px 0; background: var(--cds-chart-categorical-1); }
.co-segbar span.rest { background: var(--cds-chart-muted); }
.co-segbar span.neg { background: var(--color-bad); }
.co-num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; padding: 3px 0 3px var(--cds-gap-md); }
.co-scroll { overflow-x: auto; }
.co-stmt { border-collapse: collapse; font-size: var(--cds-font-size-body); min-width: 100%; }
.co-stmt th, .co-stmt td { border-bottom: 1px solid var(--color-border-line); }
.co-stmt tr:first-child th { font-weight: var(--cds-font-weight-medium); color: var(--cds-text-secondary); font-size: var(--cds-font-size-caption); }
.co-stmt th:first-child { text-align: left; font-weight: 400; padding: 4px var(--cds-gap-md) 4px 0; position: sticky; left: 0; background: var(--color-panel); min-width: 12rem; }
.co-stmt th:first-child .co-en { display: block; margin-left: 0; font-size: var(--cds-font-size-caption); }
.co-stmt sup { color: var(--color-fg-muted); }
.co-about p { margin: 0 0 var(--cds-gap-xs); color: var(--cds-text-secondary); font-size: var(--cds-font-size-caption); }
.co-tip { position: fixed; z-index: 10; pointer-events: none; background: var(--cds-surface-popover); box-shadow: var(--cds-shadow-popover); border-radius: var(--cds-radius); padding: var(--cds-pad-md) var(--cds-pad-lg); font-size: var(--cds-font-size-caption); line-height: 1.6; max-width: 20rem; }
.co-tip i { font-style: normal; }
.cp-ctl { display: flex; flex-wrap: wrap; gap: var(--cds-gap-md); align-items: center; margin-bottom: var(--cds-gap-sm); }
.cp-ctl select { font: inherit; font-size: var(--cds-font-size-body); background: var(--color-panel); color: var(--color-fg); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); padding: 2px 6px; }
.cp-cats { margin-top: var(--cds-gap-xs); }
.cp-table td { padding-top: 4px; padding-bottom: 4px; }
.cp-table td:nth-child(2) { padding-left: var(--cds-gap-md); white-space: nowrap; }
.cp-table td:nth-child(2) .co-en { display: block; margin-left: 0; font-size: var(--cds-font-size-caption); }
.cp-sort { cursor: pointer; } .cp-sort.on { color: var(--color-fg) !important; }
.cp-name { fill: var(--color-fg); font-size: var(--cds-font-size-caption); }
.cp-bar { fill: var(--cds-chart-categorical-1); } .cp-bar.neg { fill: var(--cds-chart-categorical-2); }
@media (max-width: 640px) { .co-stmt th:first-child { min-width: 8rem; } .co-kpis dd { font-size: var(--cds-font-size-heading); } }
"""
