"""自免、非小细胞肺癌、乳腺癌、胰腺癌：第一版的已兑现、参照对照、胰腺癌病人流。

输入：agent/market/tracks_inputs.json（每个数带来源）。
输出：agent/market/out/tracks/<数据集>.json（{rows, meta}，meta 带本脚本全文）。

算法
- 产品收入换美元：欧元、瑞郎按 2025 年平均汇率（2024 年同一汇率，即固定汇率）；只给了增速的，2024 = 2025 ÷（1 + 增速）。
- 本赛道收入 = 产品收入 × 本赛道占比（单一适应证 = 1；多适应证药是假设，给低 / 中 / 高）。
- 胰腺癌主口径 = Σ 地区（新发病例 × 接受药物治疗比例 × 每人药费），低 / 中 / 高用同一组假设的低 / 中 / 高。
运行：python -m agent.market.tracks
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "tracks")
TRACKS = ["自免", "非小细胞肺癌", "乳腺癌", "胰腺癌"]


def load():
    with open(os.path.join(HERE, "tracks_inputs.json"), encoding="utf-8") as f:
        return json.load(f)


def products(inp):
    fx = inp["fx"]
    out = []
    for p in inp["products"]:
        how = "公司披露"
        if "local2025" in p:
            rate = fx[p["ccy"]]
            y25 = p["local2025"] / rate
            if "local2024" in p:
                y24 = p["local2024"] / rate
            else:
                y24 = y25 / (1 + p["growth"])
                how = "公司披露 2025 年数；2024 年按公司给的增速反推"
            how += "；%s 按 %.3f / 美元换算" % (p["ccy"], rate)
        else:
            y25 = p["y2025"]
            if "y2024" in p:
                y24 = p["y2024"]
            elif "growth" in p:
                y24 = y25 / (1 + p["growth"])
                how = "公司披露 2025 年数；2024 年按公司给的增速反推"
            else:
                y24 = None
        lo, mid, hi = p["share"]
        out.append({"track": p["track"], "product": p["product"], "company": p["company"],
                    "y2025": round(y25), "y2024": round(y24) if y24 is not None else None,
                    "share": mid, "share_low": lo, "share_high": hi,
                    "trk2025": round(y25 * mid), "trk2025_low": round(y25 * lo), "trk2025_high": round(y25 * hi),
                    "trk2024": round(y24 * mid) if y24 is not None else None,
                    "how": how, "why": p.get("why", "单一赛道产品，全算" if mid == 1 else ""), "note": p.get("note", ""), "src": p["src"]})
    return out


def flow(inp):
    f = inp["flow"]
    out = []
    for r in f["rows"]:
        row = {"region": r["region"], "cases": r["cases"], "why": r["why"], "src": f["cases_src"]}
        for i, k in enumerate(("low", "mid", "high")):
            treated = r["cases"] * r["treated"][i]
            row["treated_" + k] = round(treated)
            row["rate_" + k] = r["treated"][i]
            row["cost_" + k] = r["cost"][i]
            row["usd_m_" + k] = round(treated * r["cost"][i] / 1e6)
        out.append(row)
    return out


def summary(inp, prods, fl):
    out = []
    for t in TRACKS:
        ps = [p for p in prods if p["track"] == t]
        m = inp["tracks"][t]
        row = {"track": t, "title": m["title"], "def": m["def"], "gaps": m["gaps"], "n": len(ps),
               "sum2025": round(sum(p["trk2025"] for p in ps)), "sum2025_low": round(sum(p["trk2025_low"] for p in ps)),
               "sum2025_high": round(sum(p["trk2025_high"] for p in ps)),
               "sum2024": round(sum(p["trk2024"] for p in ps if p["trk2024"] is not None))}
        both = [p for p in ps if p["trk2024"] is not None]
        g24, g25 = sum(p["trk2024"] for p in both), sum(p["trk2025"] for p in both)
        row["growth"] = round((g25 - g24) / g24, 3) if g24 else None
        top = max(ps, key=lambda p: p["trk2025"]) if ps else None
        row["top"] = top["product"] if top else ""
        row["top_share"] = round(top["trk2025"] / row["sum2025"], 3) if top and row["sum2025"] else None
        if t == "胰腺癌":
            for k in ("low", "mid", "high"):
                row["flow_" + k] = sum(r["usd_m_" + k] for r in fl)
            row["main"] = row["flow_mid"]
            row["main_how"] = "病人流"
        else:
            row["main"] = row["sum2025"]
            row["main_how"] = "产品收入加总"
        out.append(row)
    return out


def refs(inp, summ):
    by = {s["track"]: s for s in summ}
    out = []
    for i, r in enumerate(inp["refs"]):
        s = by[r["track"]]
        o = dict(r)
        o["id"] = "r%02d" % (i + 1)
        c = r.get("cmp")
        if c == "back2025":
            implied = r["usd_bn"] / (1 + r["cagr"]) ** (r["year"] - 2025)
            o.update(cmp_year=2025, ref_aligned=round(implied, 1), ours=round(s["sum2025"] / 1000, 1),
                     ours_how="我们 2025 年产品加总（中值）；机构的数按它自己的增速倒推到 2025 年")
        elif c == "y2024":
            o.update(cmp_year=2024, ref_aligned=r["usd_bn"], ours=round(s["sum2024"] / 1000, 1), ours_how="我们 2024 年产品加总（中值）")
        elif c == "flow":
            o.update(cmp_year=2025, ref_aligned=r["usd_bn"], ours=round(s["flow_mid"] / 1000, 1),
                     ours_low=round(s["flow_low"] / 1000, 1), ours_high=round(s["flow_high"] / 1000, 1),
                     ours_how="我们 2025 年病人流估算（中值）；机构的年份不同，只看量级")
        else:
            o.update(cmp_year=None, ref_aligned=None, ours=None, ours_how="年份或范围对不上，只并排看")
        o["diff_pct"] = round((o["ref_aligned"] - o["ours"]) / o["ours"] * 100) if o.get("ours") else None
        out.append(o)
    return out


def build():
    inp = load()
    prods = products(inp)
    fl = flow(inp)
    summ = summary(inp, prods, fl)
    rf = refs(inp, summ)
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        code = f.read()
    meta = lambda what: [{"label": "说明", "value": what}, {"label": "tracks.py", "value": code, "type": "code", "lang": "python"},
                         {"label": "输入", "value": "agent/market/tracks_inputs.json"}]
    notes = [{"track": "胰腺癌", "text": inp["flow"]["new_drug"]["text"], "src": inp["flow"]["new_drug"]["src"]},
             {"track": "全部", "text": inp["fx"]["note"], "src": inp["fx"]["src"]}]
    data = {
        "trk_products": (prods, "四个赛道的主要产品：2025 / 2024 年全球净收入（百万美元）、本赛道占比（假设）和本赛道收入。"),
        "trk_summary": (summ, "每个赛道的合计、增速、最大产品和没计入的部分。"),
        "trk_refs": (rf, "各赛道的主流口径数和我们同口径的数（十亿美元）。"),
        "trk_flow": (fl, "胰腺癌病人流：新发病例 × 接受药物治疗比例 × 每人药费（假设，低 / 中 / 高）。"),
        "trk_notes": (notes, "说明和事件。"),
    }
    os.makedirs(OUT, exist_ok=True)
    for name, (rows, what) in data.items():
        with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as f:
            json.dump({"rows": rows, "meta": meta(what)}, f, ensure_ascii=False, indent=0)
    return data


if __name__ == "__main__":
    d = build()
    for s in d["trk_summary"][0]:
        print(s["track"], s["sum2025"], s["sum2025_low"], s["sum2025_high"], s["sum2024"], s["growth"], s["top"], s["top_share"], s.get("flow_mid"))
    for r in d["trk_refs"][0]:
        print(r["track"], r["who"], r["year"], r["usd_bn"], r.get("ref_aligned"), r.get("ours"), r.get("diff_pct"))
