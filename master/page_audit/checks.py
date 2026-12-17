"""逐页检查的规则：输入是 render.py 取出的每家公司页内容，输出每项检查查到的公司和原文片段。

每项检查有名字、是否阻断上线（block）和查法。阻断的检查有一家公司不过，这次就不部署；
不阻断的只报告，并和上次上线时的数目对比（见 __main__.py）。规则来自 2026-12 逐页检查公司页时
发现的问题（docs/page-design.md 的计划第 6 步），新的问题类型也加在这里。
"""
import datetime as dt
import re

NOT_PRODUCT = {"residual", "brand_group", "line", "revenue_type", "region"}     # 与 page/calcs.js 的 NOT_PRODUCT 一致（另加地区）
SECTION_ORDER = ["sec-revenue", "sec-profit", "sec-balance", "sec-market", "sec-products", "sec-events"]
CHECKS = []


def check(name, block):
    def deco(fn):
        CHECKS.append({"name": name, "block": block, "fn": fn})
        return fn
    return deco


def B(d, block_id):
    return next((b["text"] for b in d.get("blocks", []) if b["id"] == block_id), "")


def every(d, skip=("events",)):
    return [b for b in d.get("blocks", []) if b["id"] not in skip]


def num(s):
    return float(s.replace(",", ""))


def snip(text, m, before=25, after=10):
    return text[max(0, m.start() - before):m.end() + after].replace("\n", "|")


# ---------- 页面能不能用 ----------

@check("页面没画完（取不到检查结果）", True)
def _probe(cid, d, today):
    return [d["probe_failed"]] if d.get("probe_failed") else []


@check("页面脚本报错", True)
def _js(cid, d, today):
    return [e[:120] for e in (d.get("jsErrors") or [])] + ([d["err"][:120]] if d.get("err") else [])


@check("页面上出现程序值（NaN、undefined、null 等）", True)
def _prog(cid, d, today):
    out = []
    for b in d.get("blocks", []):
        for m in re.finditer(r"NaN|undefined|Infinity|\bnull\b|\[object ", b["text"]):
            out.append("%s：%s" % (b["id"], snip(b["text"], m)))
    return out


# ---------- 数字对得上 ----------

@check("营收去向各项加起来不等于营收", True)
def _flow_sum(cid, d, today):
    fl, k = B(d, "flow"), B(d, "kpis")
    items = re.findall(r"\n([^\n]+)\n(-?[\d,.]+) 亿\n(-?[\d.]+%|—)", fl)
    rev = re.search(r"营收 Revenue\n([\d,.]+)", k)
    if not (items and rev):
        return []
    r = num(rev.group(1))
    # 去向（不带“＋”）合计 − 流入（“＋ ……”）合计 应等于营收
    tot = sum(num(v) for n, v, p in items if not n.startswith("＋")) - sum(num(v) for n, v, p in items if n.startswith("＋"))
    return ["营收 %.1f，去向 − 流入 %.1f" % (r, tot)] if abs(tot - r) > max(0.25, r * 0.01) else []


@check("营收去向里净利润大于营收，也没有流入项", True)
def _flow_ni(cid, d, today):
    fl, k = B(d, "flow"), B(d, "kpis")
    items = re.findall(r"\n([^\n]+)\n(-?[\d,.]+) 亿\n(-?[\d.]+%|—)", fl)
    rev = re.search(r"营收 Revenue\n([\d,.]+)", k)
    if not (items and rev):
        return []
    ni = [num(v) for n, v, p in items if n.startswith("净利润")]
    ins = [n for n, v, p in items if n.startswith("＋")]
    return ["净利润 %.1f > 营收 %s" % (ni[0], rev.group(1))] if ni and ni[0] > num(rev.group(1)) and not ins else []


@check("同一个数两处位数不同（核心指标与利润表）", True)
def _digits(cid, d, today):
    a = re.search(r"净利润 Net income\n(-?[\d,.]+)", B(d, "kpis"))
    b = re.search(r"净利润 Net income\n(-?[\d,.]+)\n", B(d, "statement"))
    return ["%s / %s" % (a.group(1), b.group(1))] if a and b and a.group(1) != b.group(1) and num(a.group(1)) == num(b.group(1)) else []


@check("原始小数（4 位以上）", True)
def _raw_decimal(cid, d, today):
    out = []
    for b in every(d):
        m = re.search(r"(?<![\d.])-?\d+\.\d{4,}(?!\d)", b["text"])
        if m:
            out.append("%s：%s" % (b["id"], m.group(0)))
    return out


@check("现金跑道终点超出封顶（应写“10 年以上”）", True)
def _runway(cid, d, today):
    m = re.search(r"现金跑道 Cash runway\n([^\n]+)\n[^\n]*?到 (\d{4})-(\d\d)", B(d, "funds"))
    return ["%s-%s" % (m.group(2), m.group(3))] if m and int(m.group(2)) > today.year + 10 else []


@check("核心指标主数是“—”", True)
def _kpi_dash(cid, d, today):
    # 主数和副行里的金额（研发投入、外购在研）都算；同比写“—”是没有上年同期，不算
    return [x for x in d.get("dash", []) if x.split(":")[0].startswith("kpi") and x.split(":", 1)[1].startswith("kpinum")]


@check("空值带单位（“— 个百分点”等）", True)
def _dash_unit(cid, d, today):
    return ["%s：%s" % (b["id"], snip(b["text"], m)) for b in every(d) for m in re.finditer(r"— ?个百分点|— 亿", b["text"])][:5]


@check("同一模块负号两种写法（- 和 −）", True)
def _minus_mixed(cid, d, today):
    # 公式里的“A − B”（后面跟空格）不算，只看紧跟数字的负号
    out = []
    for b in every(d):
        t = b["text"]
        u = re.search(r"−\d[\d,.]*", t)
        a = re.search(r"(?<![\w.%)\]])-\d[\d,.]*", t)
        if u and a:
            out.append("%s：%s / %s" % (b["id"], u.group(0), a.group(0)))
    return out[:5]


@check("股价与估值币种混用", True)
def _currency(cid, d, today):
    mk = re.sub(r"行情 [\d,.]+ 亿\S+ · 1 [^（\n]+（欧洲央行[^）]*）", "", B(d, "market"))   # 副行写明了换算前的数和汇率，不算混用
    cur = set(re.findall(r"亿(美元|港元|元|丹麦克朗|欧元|英镑|瑞士法郎|日元)", mk))
    return ["、".join(sorted(cur))] if len(cur) > 1 else []


# ---------- 说明和公司类型相符 ----------

def conds(d):
    return set(d.get("conds") or [])


@check("读者看到 XBRL 科目名", True)
def _xbrl(cid, d, today):
    text = "\n".join(b["text"] for b in d.get("blocks", []))
    m = re.search(r"XBRL|us-gaap:|[a-z]+[A-Z][a-zA-Z]+Member\b|取自 ?([A-Z][a-z]+[A-Z][A-Za-z]+)", text)
    return [m.group(0)] if m else []


@check("不交 10-Q / 10-K 的公司写了美股季报说明", True)
def _us_note(cid, d, today):
    if "美股季报" in conds(d):
        return []
    return [b["id"] for b in d.get("blocks", []) if "10-Q / 10-K" in b["text"]]


@check("半年报公司用了季度说法", True)
def _half(cid, d, today):
    if "半年报告" not in conds(d):
        return []
    out = []
    if "按近四季平均" in B(d, "funds"):
        out.append("现金与资金：按近四季平均")
    if "季度之间" in B(d, "flow"):
        out.append("营收去向：季度之间")
    return out


@check("没有外购在研的公司写了外购在研", True)
def _iprd(cid, d, today):
    if "有外购在研" in conds(d):
        return []
    out = ["核心指标：外购在研"] if "外购在研" in B(d, "kpis") else []
    if "外购在研项目（IPR&D）" in B(d, "flow") and "Acquired IPR&D" not in B(d, "flow"):
        out.append("营收去向：说明讲外购在研，图里没有")
    return out


@check("非药企写了“药名”", True)
def _drugword(cid, d, today):
    if "药企" in conds(d) or d.get("conds") is None:
        return []
    return [b["id"] for b in d.get("blocks", []) if b["id"] in ("heat", "tree", "product", "kpis") and "药名" in b["text"]]


# ---------- 板块和期间 ----------

@check("产品板块里出现非产品", True)
def _nonproduct(cid, d, today):
    return ["%s（%s）" % (p["name"], "、".join(p["kinds"])) for p in d.get("products", [])
            if p["kinds"] and set(p["kinds"]) <= NOT_PRODUCT]


@check("板块顺序不对", True)
def _order(cid, d, today):
    got = [x["id"] for x in d.get("sections", [])]
    want = [x for x in SECTION_ORDER if x in got]
    return [" ".join(got)] if got != want or not got else []


@check("图框是空的（看得见、但什么都没画）", True)
def _empty_chart(cid, d, today):
    return list(d.get("emptyCharts") or [])


@check("空板块还显示着", True)
def _empty_section(cid, d, today):
    return [x["id"] for x in d.get("sections", []) if x["shown"] and not x["cards"]]


@check("模块自己的期间下拉还在（全页只有一个期间）", True)
def _module_period(cid, d, today):
    return [s for s in d.get("selects", []) if any(w in s for w in ("版图期间", "查看报告期", "ly-product-period", "productperiod"))]


@check("期间条没有吸顶", True)
def _sticky(cid, d, today):
    return [] if (d.get("periodbar") or {}).get("pos") == "sticky" else [str(d.get("periodbar"))[:40]]


@check("收入趋势还有“按产品”", True)
def _trend_product(cid, d, today):
    return ["trend"] if re.search(r"按产品\s*By product", B(d, "trend")) else []


@check("还有旧的“与页头期间不同”说法", True)
def _old_period(cid, d, today):
    return [b["id"] for b in d.get("blocks", []) if re.search(r"与页头期间不同|产品图表显示", b["text"])]


@check("资产负债科目趋势还是单独一张卡", True)
def _balance_card(cid, d, today):
    return ["balance-statement"] if any(b["id"] == "balance-statement" for b in d.get("blocks", [])) else []


@check("产品热力图是空的", True)
def _heat_empty(cid, d, today):
    return ["heat"] if "尚无此频率的产品明细" in B(d, "heat") else []


@check("产品详情走势取不到这一产品", True)
def _product_trend(cid, d, today):
    return ["product"] if "这一频率下没有这一产品的收入" in B(d, "product") else []


@check("关键事件标题是证券申报编号", True)
def _ev_filings(cid, d, today):
    # 证券申报合成一行“融资”等中文标题，申报编号只在出处一栏（“证券申报 · 424B5、8-K 共 2 份”）；标题里不该再有编号
    t = B(d, "events")
    bad = [m for m in re.finditer(r"\b(?:424B\d|8-K|6-K|S-3(?:ASR)?|S-8|SC 13\w*|Form 4)\b|Item \d\.\d\d", t)
           if not re.search(r"证券申报 · [^|\n]*$", t[max(0, m.start() - 40):m.start()])]
    return ["%d 处，如 %s" % (len(bad), snip(t, bad[0]))] if bad else []


# ---------- 只报告、不阻断（和上次对比） ----------

@check("资金卡写股权融资 0，但股本在增加", False)
def _equity_zero(cid, d, today):
    fd, cf = B(d, "funds"), B(d, "cashflow")
    dil = re.search(r"一年稀释 Share dilution \(1 year\)\n\+([\d.]+)", fd)
    if "近四季股权融资 0.00" in fd and (dil and float(dil.group(1)) > 5 or "没认出" in cf):
        return ["稀释 +" + (dil.group(1) if dil else "?") + "%"]
    return []


@check("股价与估值没有股价走势（行情日线没取到）", False)
def _no_price_chart(cid, d, today):
    return ["market"] if d.get("priceChart") is False else []


@check("产品详情当期收入显示 0.0", False)
def _product_zero(cid, d, today):
    return ["product"] if re.search(r"当期收入 Revenue\n0\.0\n", B(d, "product")) else []


@check("产品详情默认项是未核对的名称", False)
def _product_unverified(cid, d, today):
    return ["product"] if "按财报原名列示，尚未关联到唯一药品" in B(d, "product") else []


@check("关键事件近两年 0 条", False)
def _ev_none(cid, d, today):
    return ["events"] if "近两年没有" in B(d, "events") else []


@check("超大百分比（1,000% 以上）", False)
def _big_pct(cid, d, today):
    return ["%s：%s" % (b["id"], snip(b["text"], m)) for b in every(d)
            for m in re.finditer(r"(?<![\d.])(\d{1,3}(,\d{3})+|\d{4,})(\.\d)?%", b["text"])][:5]


@check("标点重复或错位", False)
def _punct(cid, d, today):
    return ["%s：%s" % (b["id"], snip(b["text"], m)) for b in every(d) for m in re.finditer(r"。。|，。|：。|，，", b["text"])][:5]


@check("收入构成里有没翻译的英文名", False)
def _mix_en(cid, d, today):
    lines = B(d, "mix").split("\n")
    if "同比" not in lines:
        return []
    rows, names, i = lines[lines.index("同比") + 1:], [], 0
    while i + 3 < len(rows) and not rows[i].startswith("原始拆分"):
        names.append(rows[i])
        i += 4
    return [n for n in names if not re.search(r"[一-鿿]", n)]


@check("板块标题和唯一模块标题重复", False)
def _title_dup(cid, d, today):
    out = []
    for x in d.get("sections", []):
        if x["shown"] and len(x["cards"]) == 1 and x.get("titleShown") and x["title"] and \
                x["title"].split(" ")[0] == B(d, x["cards"][0]).split(" ")[0]:
            out.append(x["id"])
    return out


def run(pages, today=None):
    """{检查名: {"block": 是否阻断, "hits": [(公司, 片段), ...]}}，按 CHECKS 的顺序。"""
    today = today or dt.date.today()
    out = {}
    for c in CHECKS:
        hits = []
        for cid in sorted(pages):
            d = pages[cid]
            if d.get("probe_failed") and c["fn"] is not _probe:
                continue
            hits += [(cid, h) for h in c["fn"](cid, d, today)]
        out[c["name"]] = {"block": c["block"], "hits": hits}
    return out
