"""减重赛道：已兑现、口径对账、主流口径对照、需求、产能、中国层。

输入
- data/lly/：看板已核对的礼来产品收入（美国 / 美国以外）、地区收入、资本开支；
- data/nvo/cashflow.csv：诺和诺德资本开支；
- agent/market/obesity_inputs.json：手工录入的数（诺和按产品 × 地区的收入、汇率、价格、人口、参照数），每个数带来源。

输出：agent/market/out/obesity/<数据集>.json，每个是 {rows, meta}；meta 里带这个脚本的全文，读者可以核对每一步。

口径
- A 减重品牌：Wegovy（注射、口服）、Saxenda、Zepbound、Foundayo；
- B 全部肠促胰素：A 加 Ozempic、Rybelsus、Victoza、Mounjaro、Trulicity；
- C 减重用途（主估计）：A 加美国以外 Mounjaro 的减重用途、美国 Ozempic / Mounjaro 的超适应证减重用途（比例是假设，给区间）。
金额都是厂家净收入（公司财报口径），百万美元；“目录价”只在对账时换算。

运行：python -m agent.market.obesity
"""
import csv
import json
import math
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "obesity")
REGIONS = ["美国", "欧洲", "中国", "其他"]
LLY_SRC = "看板 data/lly/product_revenue.csv（礼来投资者关系财务数据表与 SEC 申报，已核对）"
OBESITY_BRANDS = {"Wegovy", "Wegovy pill", "Saxenda", "Zepbound", "Foundayo"}
MOLECULE = {"Wegovy": "司美格鲁肽", "Wegovy pill": "司美格鲁肽", "Ozempic": "司美格鲁肽", "Rybelsus": "司美格鲁肽",
            "Saxenda": "利拉鲁肽", "Victoza": "利拉鲁肽", "Zepbound": "替尔泊肽", "Mounjaro": "替尔泊肽",
            "Trulicity": "度拉糖肽", "Foundayo": "奥福格列隆"}
PERIOD = {2021: "FY", 2022: "FY", 2023: "FY", 2024: "FY", 2025: "FY", 2026: "9M"}


def load_inputs():
    with open(os.path.join(HERE, "obesity_inputs.json"), encoding="utf-8") as f:
        return json.load(f)


def _f(x):
    return float(x) if x not in (None, "") else 0.0


# ---------- 礼来（看板数据） ----------
def lilly_quarters():
    """{(年, 季度): {产品: (美国, 美国以外)}}，只取肠促胰素。"""
    q = defaultdict(dict)
    with open(os.path.join(ROOT, "data", "lly", "product_revenue.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["product"] in ("Mounjaro", "Zepbound", "Trulicity", "Foundayo"):
                q[(int(r["quarter"][:4]), int(r["quarter"][-1]))][r["product"]] = (_f(r["us"]), _f(r["intl"]))
    return q


def lilly_geo():
    """{(年, 季度): {地区: 收入}}（全公司，按地区）。"""
    g = defaultdict(dict)
    with open(os.path.join(ROOT, "data", "lly", "segments.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["axis"] == "geography" and r["months"] == "3" and r["fiscal_period"].startswith("Q"):
                g[(int(r["fiscal_year"]), int(r["fiscal_period"][1]))][r["member"]] = _f(r["value"])
    return g


def lilly_alloc_weights(geo, year, quarters):
    """礼来不按地区披露单品收入。美国以外的肠促胰素按“各地区收入比 2022 年同期多出来的部分”分摊
    （这几年礼来美国以外的增长几乎都来自 Mounjaro）；2023Q3 欧洲含一次性的产品权益出售收入，用前后两个季度的平均代替。"""
    def reg(y, qq):
        d = dict(geo.get((y, qq), {}))
        if (y, qq) == (2023, 3):
            d["Europe"] = (geo[(2023, 2)]["Europe"] + geo[(2023, 4)]["Europe"]) / 2
        return {"欧洲": d.get("Europe", 0), "中国": d.get("China", 0), "其他": d.get("Japan", 0) + d.get("ROW", 0)}
    inc = defaultdict(float)
    base = defaultdict(float)
    for qq in quarters:
        now, then = reg(year, qq), reg(2022, qq)
        for k in now:
            inc[k] += max(0.0, now[k] - then[k])
            base[k] += then[k]
    tot = sum(inc.values())
    if tot <= 0:
        tb = sum(base.values())
        return {k: base[k] / tb for k in base}
    return {k: inc[k] / tot for k in inc}


def lilly_base_weights(geo):
    """Trulicity 美国以外（上市多年）按 2022 年礼来美国以外收入的地区结构分摊。"""
    s = defaultdict(float)
    for qq in (1, 2, 3, 4):
        d = geo[(2022, qq)]
        s["欧洲"] += d["Europe"]
        s["中国"] += d["China"]
        s["其他"] += d["Japan"] + d["ROW"]
    t = sum(s.values())
    return {k: v / t for k, v in s.items()}


# ---------- 已兑现 ----------
def realized(inp):
    fx = {int(k): v["v"] for k, v in inp["fx_dkk_per_usd"].items()}
    rows = []

    def add(year, company, product, region, usd, local=None, ccy="USD", how="公司披露", src="", note=""):
        rows.append({"year": year, "period": PERIOD[year], "company": company, "product": product,
                     "molecule": MOLECULE.get(product, ""), "brand_use": "减重品牌" if product in OBESITY_BRANDS else "降糖品牌",
                     "region": region, "usd_m": round(usd, 1), "local_m": local, "ccy": ccy,
                     "fx": fx[year] if ccy == "DKK" else None, "how": how, "src": src, "note": note})

    nv = inp["novo"]
    for y, d in nv["old"].items():
        y = int(y)
        for grp, prods in (("obesity", ("Wegovy", "Saxenda")), ("glp1", ("Ozempic", "Rybelsus", "Victoza"))):
            g = d[grp]
            reg = {"美国": g["us"], "欧洲": g["emea"] + (g["nao"] - g["us"]), "中国": g["china"], "其他": g["row"]}
            tot = sum(d["products"][p] for p in prods)
            for p in prods:                      # 旧结构只有按治疗领域的地区数：按产品全球占比摊到各地区（Wegovy 当年几乎只在美国，单独处理）
                share = d["products"][p] / tot
                for r, v in reg.items():
                    if p == "Wegovy":
                        val = d["products"]["Wegovy"] if r == "美国" else 0.0
                    elif p == "Saxenda":
                        val = v - (d["products"]["Wegovy"] if r == "美国" else 0.0)
                    else:
                        val = v * share
                    add(y, "诺和诺德", p, r, val / fx[y], round(val), "DKK",
                        how="公司披露的减重领域地区数（Wegovy 当年几乎只在美国：2021-06 美国上市，2022-12 丹麦上市）" if grp == "obesity"
                        else "估算：旧地区结构只有按治疗领域的地区数，按产品全球占比分摊",
                        src=d["src"], note="旧结构：欧洲 = 欧洲中东非洲 + 加拿大（北美减美国）" if r == "欧洲" else "")
    cols = nv["new_cols"]
    for y, d in nv["new"].items():
        y = int(y)
        for p, vals in d["rows"].items():
            v = dict(zip(cols, vals))
            reg = {"美国": v["us"], "欧洲": v["eucan"], "中国": v["china"], "其他": v["em"] + v["apac"]}
            for r, val in reg.items():
                add(y, "诺和诺德", p, r, val / fx[y], val, "DKK", src=d["src"],
                    note=("欧洲 = 欧洲和加拿大（EUCAN）" if r == "欧洲" else "其他 = 新兴市场 + 亚太（含日本）" if r == "其他" else "")
                    + ("；前三季度、调整后口径" if d["period"] == "9M" else ""))
    # 礼来
    q, geo = lilly_quarters(), lilly_geo()
    bw = lilly_base_weights(geo)
    for y in range(2021, 2027):
        qs = [qq for qq in (1, 2, 3, 4) if (y, qq) in q and (y < 2026 or qq <= 3)]
        if not qs:
            continue
        w = lilly_alloc_weights(geo, y, qs) if y >= 2023 else bw
        for p in ("Mounjaro", "Zepbound", "Trulicity", "Foundayo"):
            us = sum(q[(y, qq)].get(p, (0, 0))[0] for qq in qs)
            intl = sum(q[(y, qq)].get(p, (0, 0))[1] for qq in qs)
            if us == 0 and intl == 0:
                continue
            add(y, "礼来", p, "美国", us, src=LLY_SRC)
            ww = bw if p == "Trulicity" else w
            for r in ("欧洲", "中国", "其他"):
                add(y, "礼来", p, r, intl * ww[r], how="估算：礼来只披露美国 / 美国以外；美国以外按地区收入增量分摊" if p != "Trulicity"
                    else "估算：礼来只披露美国 / 美国以外；按 2022 年美国以外收入的地区结构分摊", src=LLY_SRC,
                    note="其他含日本" if r == "其他" else "")
    return rows


def scopes(rows, inp, which="v"):
    """按口径 A / B / C 汇总（年 × 地区）。which = v / low / high 取假设的中值或区间。"""
    a = inp["assumptions"]
    s_ex, s_us = a["mounjaro_exus_obesity_share"][which], a["us_offlabel_share"][which]
    out = defaultdict(float)
    for r in rows:
        k = (r["year"], r["region"])
        if r["brand_use"] == "减重品牌":
            out[k + ("A",)] += r["usd_m"]
            out[k + ("C",)] += r["usd_m"]
        out[k + ("B",)] += r["usd_m"]
        if r["product"] == "Mounjaro" and r["region"] != "美国":
            out[k + ("C",)] += r["usd_m"] * s_ex
        if r["product"] in ("Mounjaro", "Ozempic") and r["region"] == "美国":
            out[k + ("C",)] += r["usd_m"] * s_us
    return out


def annualize(v, year):
    return v * 4 / 3 if PERIOD[year] == "9M" else v


# ---------- 对账 ----------
def bridge(rows, inp, year=2025):
    a = inp["assumptions"]
    res = {}
    for which in ("v", "low", "high"):
        sc = scopes(rows, inp, which)
        A = sum(sc[(year, r, "A")] for r in REGIONS)
        C_us = sc[(year, "美国", "C")]
        C_ex = sum(sc[(year, r, "C")] for r in REGIONS if r != "美国")
        mj_ex = sum(r["usd_m"] for r in rows if r["year"] == year and r["product"] == "Mounjaro" and r["region"] != "美国") * a["mounjaro_exus_obesity_share"][which]
        off = sum(r["usd_m"] for r in rows if r["year"] == year and r["product"] in ("Mounjaro", "Ozempic") and r["region"] == "美国") * a["us_offlabel_share"][which]
        us_gap = C_us * (a["us_list_to_net"][which] - 1)
        ex_gap = C_ex * (a["exus_list_to_net"][which] - 1)
        res[which] = {"A": A, "mj_ex": mj_ex, "off": off, "C": A + mj_ex + off, "us_gap": us_gap, "ex_gap": ex_gap,
                      "list": A + mj_ex + off + us_gap + ex_gap, "C_us": C_us, "C_ex": C_ex}
    m = res["v"]
    iq = next(x for x in inp["refs"] if x["id"] == "iqvia%02d" % (year % 100)) if year in (2025, 2026) else None
    bn = lambda x: round(x / 1000, 2)
    steps = [
        {"step": 1, "label": "A 减重品牌，厂家净收入", "kind": "起点", "usd_bn": bn(m["A"]), "low": bn(res["low"]["A"]), "high": bn(res["high"]["A"]),
         "how": "Wegovy（注射、口服）+ Saxenda + Zepbound + Foundayo，公司财报收入加总", "src": "已兑现表"},
        {"step": 2, "label": "+ 美国以外 Mounjaro 的减重用途", "kind": "范围", "usd_bn": bn(m["mj_ex"]), "low": bn(res["low"]["mj_ex"]), "high": bn(res["high"]["mj_ex"]),
         "how": "美国以外 Mounjaro 收入 × 减重用途比例（假设 %d%%，区间 %d–%d%%）" % (a["mounjaro_exus_obesity_share"]["v"] * 100, a["mounjaro_exus_obesity_share"]["low"] * 100, a["mounjaro_exus_obesity_share"]["high"] * 100), "src": "假设表"},
        {"step": 3, "label": "+ 美国超适应证减重用途", "kind": "范围", "usd_bn": bn(m["off"]), "low": bn(res["low"]["off"]), "high": bn(res["high"]["off"]),
         "how": "美国 Ozempic + Mounjaro 收入 × 超适应证比例（假设 %d%%）" % (a["us_offlabel_share"]["v"] * 100), "src": "假设表"},
        {"step": 4, "label": "= C 减重用途，厂家净收入", "kind": "小计", "usd_bn": bn(m["C"]), "low": bn(res["low"]["C"]), "high": bn(res["high"]["C"]),
         "how": "我们的主口径", "src": ""},
        {"step": 5, "label": "+ 美国目录价与净价之差", "kind": "价格", "usd_bn": bn(m["us_gap"]), "low": bn(res["low"]["us_gap"]), "high": bn(res["high"]["us_gap"]),
         "how": "C 的美国部分 × （目录价 / 净价 − 1），比值假设 %.1f（%.1f–%.1f）" % (a["us_list_to_net"]["v"], a["us_list_to_net"]["low"], a["us_list_to_net"]["high"]), "src": "价格表"},
        {"step": 6, "label": "+ 美国以外目录价与净价之差", "kind": "价格", "usd_bn": bn(m["ex_gap"]), "low": bn(res["low"]["ex_gap"]), "high": bn(res["high"]["ex_gap"]),
         "how": "C 的美国以外部分 × （比值 − 1），比值假设 %.2f" % a["exus_list_to_net"]["v"], "src": "假设表"},
        {"step": 7, "label": "= 按目录价估的减重市场", "kind": "合计", "usd_bn": bn(m["list"]), "low": bn(res["low"]["list"]), "high": bn(res["high"]["list"]),
         "how": "可以和 IQVIA 的目录价口径直接比", "src": ""},
    ]
    if iq:
        steps.append({"step": 8, "label": "IQVIA %d 年（目录价）" % year, "kind": "参照", "usd_bn": iq["usd_bn"], "low": None, "high": None,
                      "how": iq["scope"], "src": iq["src"]})
        steps.append({"step": 9, "label": "差额（IQVIA − 我们）", "kind": "差额", "usd_bn": round(iq["usd_bn"] - bn(m["list"]), 2),
                      "low": round(iq["usd_bn"] - bn(res["high"]["list"]), 2), "high": round(iq["usd_bn"] - bn(res["low"]["list"]), 2),
                      "how": "解释不了的部分：IQVIA 可能含其他减重药、仿制药，或按处方用途算范围", "src": ""})
    for s in steps:
        s["year"] = year
    return steps, res


# ---------- 需求 ----------
def demand(rows, inp):
    pop, pm = inp["population"], inp["price_month_2026"]
    sc = {w: scopes(rows, inp, w) for w in ("v", "low", "high")}
    obese = {r: pop[r]["adults_m"] * pop[r]["rate"] for r in ("美国", "欧洲", "中国", "日本")}
    obese["其他"] = pop["全球"]["obese_m"] - sum(obese[r] for r in ("美国", "欧洲", "中国"))   # 含日本，和收入的“其他”对齐
    out, scen = [], []
    for r in REGIONS:
        rev = annualize(sc["v"][(2026, r, "C")], 2026)
        p = pm[r]
        py = rev / (12 * p["v"])                  # 百万人年
        out.append({"region": r if r != "其他" else "其他（含日本）", "adults_m": pop[r]["adults_m"] if r in pop else None,
                    "obese_rate": pop[r]["rate"] if r in pop else None, "obese_m": round(obese[r], 1),
                    "rev_2026_usd_m": round(rev), "rev_low": round(annualize(sc["low"][(2026, r, "C")], 2026)), "rev_high": round(annualize(sc["high"][(2026, r, "C")], 2026)),
                    "price_month": p["v"], "price_low": p["low"], "price_high": p["high"], "price_how": p["how"],
                    "patient_years_m": round(py, 2), "py_low": round(rev / (12 * p["high"]), 2), "py_high": round(rev / (12 * p["low"]), 2),
                    "penetration": round(py / obese[r], 4),
                    "pop_src": pop[r]["rate_src"] if r in pop else pop["全球"]["src"],
                    "pop_note": (pop[r]["rate_note"] + "；" + pop[r]["adults_note"]) if r in pop else "全球 8.9 亿肥胖成人减去美国、欧洲、中国（含日本约 %.1f 百万）" % obese["日本"]})
        s = inp["scenarios_2030"][r]
        for i, name in enumerate(("低", "中", "高")):
            pen, price = s["pen"][i], s["price"][i]
            scen.append({"region": r if r != "其他" else "其他（含日本）", "scenario": name, "penetration": pen, "price_month": price,
                         "patient_years_m": round(obese[r] * pen, 2), "usd_bn": round(obese[r] * pen * price * 12 / 1000, 1), "why": s["why"]})
    return out, scen


# ---------- 参照对照 ----------
def refs(inp, rows, br, scen):
    sc = scopes(rows, inp, "v")
    tot = lambda y, s, regs=REGIONS: sum(sc[(y, r, s)] for r in regs) / 1000
    s30 = defaultdict(float)
    for x in scen:
        s30[x["scenario"]] += x["usd_bn"]
    list26 = None
    _, res26 = bridge(rows, inp, 2026)
    list26 = {k: annualize(v["list"], 2026) / 1000 for k, v in res26.items()}
    cmp = {
        "list2025": (br["v"]["list"] / 1000, br["low"]["list"] / 1000, br["high"]["list"] / 1000, "C 换成目录价（对账表第 7 步）"),
        "list2026": (list26["v"], list26["low"], list26["high"], "2026 年前三季度年化后，C 换成目录价"),
        "s2030": (s30["中"], s30["低"], s30["高"], "我们 2030 年情景（中 / 低 / 高），减重用途净收入"),
        "b2024": (tot(2024, "B"), None, None, "B 全部肠促胰素 2024 年净收入（只含诺和、礼来）"),
        "b2024cn": (tot(2024, "B", ["中国"]), None, None, "B 中国 2024 年（诺和中国区 + 礼来中国估算，不含国产药）"),
        "a2024": (tot(2024, "A"), None, None, "A 减重品牌 2024 年净收入"),
    }
    out = []
    for x in inp["refs"]:
        c = cmp.get(x.get("cmp"))
        o = dict(x)
        o["ours"] = round(c[0], 1) if c else None
        o["ours_low"] = round(c[1], 1) if c and c[1] is not None else None
        o["ours_high"] = round(c[2], 1) if c and c[2] is not None else None
        o["ours_how"] = c[3] if c else "没有可比的数"
        o["diff_pct"] = round((x["usd_bn"] - c[0]) / c[0], 3) if c else None
        out.append(o)
    return out


# ---------- 产能 ----------
def supply(inp, rows):
    s = inp["supply"]
    out = [dict(type="短缺", **x) for x in s["shortage"]]
    q = lilly_quarters()
    inc = lambda keys: sum(sum(q[k].get(p, (0, 0))) for k in keys for p in ("Mounjaro", "Zepbound", "Trulicity", "Foundayo"))
    spans = {"2024 下半年 vs 2023 下半年": ([(2024, 3), (2024, 4)], [(2023, 3), (2023, 4)]),
             "2025 上半年 vs 2024 上半年": ([(2025, 1), (2025, 2)], [(2024, 1), (2024, 2)]),
             "2025 全年 vs 2024 全年": ([(2025, i) for i in (1, 2, 3, 4)], [(2024, i) for i in (1, 2, 3, 4)])}
    for x in s["dose_growth"]:
        now, then = spans[x["period"]]
        rm = inc(now) / inc(then)
        out.append(dict(type="剂量", **x, rev_multiple=round(rm, 2), implied_price_multiple=round(rm / x["multiple"], 2),
                        rev_now=round(inc(now)), rev_then=round(inc(then))))
    for x in s["statements"]:
        out.append(dict(type="说法", **x))
    fx = {int(k): v["v"] for k, v in inp["fx_dkk_per_usd"].items()}
    for co, path, ccy in (("礼来", "lly", "USD"), ("诺和诺德", "nvo", "DKK")):
        agg = defaultdict(float)
        with open(os.path.join(ROOT, "data", path, "cashflow.csv"), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["months"] == "3" and r["capex"]:
                    agg[int(r["fiscal_year"])] += float(r["capex"])
        for y, v in sorted(agg.items()):
            if y < 2021 or y > 2026:
                continue
            usd = v / fx[y] if ccy == "DKK" else v
            out.append({"type": "资本开支", "company": co, "year": y, "period": "9M" if y == 2026 else "FY", "usd_m": round(usd),
                        "local_m": round(v), "ccy": ccy, "src": "看板 data/%s/cashflow.csv（已核对）" % path})
    for (y, qq), d in sorted(q.items()):
        out.append({"type": "季度收入", "company": "礼来", "quarter": "%dQ%d" % (y, qq),
                    "usd_m": round(math.fsum(x for parts in d.values() for x in parts)), "tirzepatide_usd_m": round(sum(sum(d.get(p, (0, 0))) for p in ("Mounjaro", "Zepbound"))),
                    "src": LLY_SRC})
    return out


# ---------- 中国 ----------
def china(inp, rows):
    out = []
    for y in range(2021, 2027):
        for grp, label in (("减重品牌", "减重"), ("降糖品牌", "降糖")):
            for co in ("诺和诺德", "礼来"):
                v = sum(r["usd_m"] for r in rows if r["year"] == y and r["region"] == "中国" and r["company"] == co and r["brand_use"] == grp)
                if v:
                    out.append({"type": "收入", "year": y, "period": PERIOD[y], "company": co, "use": label, "usd_m": round(v, 1),
                                "how": "公司披露（诺和中国区，含港台）" if co == "诺和诺德" else "估算（礼来美国以外按地区收入增量分摊）"})
    geo = lilly_geo()
    for y in range(2021, 2027):
        qs = [qq for qq in (1, 2, 3, 4) if (y, qq) in geo and "China" in geo[(y, qq)] and (y < 2026 or qq <= 3)]
        if qs:
            out.append({"type": "礼来中国总收入", "year": y, "period": PERIOD[y], "usd_m": round(sum(geo[(y, qq)]["China"] for qq in qs)),
                        "src": "看板 data/lly/segments.csv（已核对）"})
    for e in inp["china"]["events"]:
        out.append(dict(type="事件", **e))
    return out


def assumptions(inp):
    a = inp["assumptions"]
    zh = {"mounjaro_exus_obesity_share": "美国以外 Mounjaro 的减重用途比例", "us_offlabel_share": "美国 Ozempic / Mounjaro 超适应证减重比例",
          "us_list_to_net": "美国目录价 / 净价", "exus_list_to_net": "美国以外目录价 / 净价"}
    out = [{"name": zh.get(k, k), "key": k, "value": v["v"], "low": v["low"], "high": v["high"], "why": v["why"]} for k, v in a.items()]
    for r, p in inp["price_month_2026"].items():
        if r.startswith("_"):
            continue
        out.append({"name": "月净价·" + r, "value": p["v"], "low": p["low"], "high": p["high"], "why": p["how"]})
    return out


def build():
    inp = load_inputs()
    rows = realized(inp)
    steps, res = bridge(rows, inp, 2025)
    dem, scen = demand(rows, inp)
    sc = {w: scopes(rows, inp, w) for w in ("v", "low", "high")}
    scope_rows = []
    for y in range(2021, 2027):
        for r in REGIONS:
            for s in "ABC":
                scope_rows.append({"year": y, "period": PERIOD[y], "region": r, "scope": s, "usd_m": round(sc["v"][(y, r, s)], 1),
                                   "low": round(sc["low"][(y, r, s)], 1) if s == "C" else None,
                                   "high": round(sc["high"][(y, r, s)], 1) if s == "C" else None,
                                   "annualized_usd_m": round(annualize(sc["v"][(y, r, s)], y), 1)})
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        code = f.read()
    meta = lambda what: [{"label": "说明", "value": what}, {"label": "obesity.py", "value": code, "type": "code", "lang": "python"},
                         {"label": "输入", "value": "agent/market/obesity_inputs.json、data/lly/、data/nvo/cashflow.csv"}]
    nv = inp["novo"]
    q3 = nv["q3_2026"]
    fx26 = inp["fx_dkk_per_usd"]["2026"]["v"]
    prices = [dict(p) for p in inp["prices_us"]]
    prices.append({"what": "Wegovy 注射剂美国每张处方净收入（反推）", "usd_month": round(q3["wegovy_inj_us_dkk_m"] / fx26 / q3["wegovy_inj_us_rx_m"]),
                   "src": q3["src"], "how": "2026Q3 美国 Wegovy 注射剂收入 %d 百万克朗 ÷ %.1f 百万张处方 ÷ 汇率 %.2f" % (q3["wegovy_inj_us_dkk_m"], q3["wegovy_inj_us_rx_m"], fx26)})
    prices.append({"what": "Wegovy 口服片美国每张处方净收入（反推）", "usd_month": round(q3["wegovy_pill_us_dkk_m"] / fx26 / q3["wegovy_pill_us_rx_m"]),
                   "src": q3["src"], "how": "2026Q3 美国 Wegovy 口服片收入 %d 百万克朗 ÷ %.1f 百万张处方 ÷ 汇率 %.2f" % (q3["wegovy_pill_us_dkk_m"], q3["wegovy_pill_us_rx_m"], fx26)})
    for y, g in nv["gross_to_net"].items():
        if y.startswith("_"):
            continue
        prices.append({"what": "诺和诺德美国全产品：净收入占毛收入（%s）" % y, "ratio": round(g["us_net"] / (g["us_net"] + g["us_adj"]), 3),
                       "src": g["src"], "how": "美国净收入 %d ÷（美国净收入 + 美国让利 %d），百万克朗；含胰岛素等，不只是减重药" % (g["us_net"], g["us_adj"])})
    checks = [dict(s) for s in inp["statements"]]
    us = next(d for d in dem if d["region"] == "美国")
    ex = [d for d in dem if d["region"] != "美国"]
    checks[0]["ours"] = "美国约 %.1f%%，美国以外约 %.1f%%（相当于全年用药人数 ÷ 肥胖成人）" % (
        us["penetration"] * 100, sum(d["patient_years_m"] for d in ex) / sum(d["obese_m"] for d in ex) * 100)
    novo_ob = sum(annualize(r["usd_m"], 2026) for r in rows if r["year"] == 2026 and r["company"] == "诺和诺德" and r["brand_use"] == "减重品牌")
    checks[1]["ours"] = "诺和减重品牌 2026 年化收入 %.1f 十亿美元 ÷ 560 万人 ≈ 每人每月 %d 美元" % (novo_ob / 1000, novo_ob / 5.6 / 12)
    data = {
        "realized": (rows, "诺和诺德、礼来肠促胰素产品的厂家净收入，按年 × 产品 × 地区（百万美元）。2026 年是前三季度。"),
        "scopes": (scope_rows, "按口径 A / B / C 汇总的年 × 地区收入（百万美元）；C 带区间。"),
        "bridge": (steps, "2025 年从“减重品牌净收入”到“目录价口径”的对账，和 IQVIA 比（十亿美元）。"),
        "refs": (refs(inp, rows, res, scen), "主流机构的数，和我们按同口径算的数并排（十亿美元）。"),
        "demand": (dem, "2026 年各地区：肥胖成人、减重用途收入、每月净价、相当于全年用药的人数、渗透。"),
        "scenarios": (scen, "2030 年各地区情景（低 / 中 / 高）。"),
        "supply": (supply(inp, rows), "产能：FDA 短缺期、礼来剂量增速与收入增速、资本开支、礼来季度收入。"),
        "china": (china(inp, rows), "中国：诺和中国区、礼来中国（估算）、价格和政策事件。"),
        "assumptions": (assumptions(inp), "假设和区间。"),
        "prices": (prices, "美国价格刻度：目录价、净价、自费价、按处方反推的净收入。"),
        "checks": (checks, "公司说法和我们的数对照。"),
        "revisions": ([dict(r) for r in inp["revisions"]] + [{"who": "我们（中情景）", "t": 2026.9, "pub": "2026-12", "target": "2030",
                       "usd_bn": round(sum(x["usd_bn"] for x in scen if x["scenario"] == "中"), 1), "src": "本页 2030 年情景"}],
                      "各机构对减重药市场的远期预测，按发布时间排开，看它们怎么改。"),
    }
    os.makedirs(OUT, exist_ok=True)
    for name, (r, what) in data.items():
        with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as f:
            json.dump({"rows": r, "meta": meta(what)}, f, ensure_ascii=False, indent=0)
    return data


if __name__ == "__main__":
    d = build()
    for k, (r, _) in d.items():
        print(k, len(r))
