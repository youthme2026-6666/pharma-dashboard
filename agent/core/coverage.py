"""覆盖情况：每家公司的财报、收入构成（产品 / 分部 / 地区）、管线、揭晓各有没有，没有的写原因。

    python -m agent.core.coverage [--out 文件]      # 写 Markdown（不访问网络）

原因分几类，用来区分“还没采到”和“来源里本来就没有”：
- 还没有产品上市（营收很少）、公司报告里没有这类拆分（已查过几份）：来源里没有，不算缺；
- 排队等 GPT / Claude 抄表、还没拆、核对没过：还没采到，是要补的。
催化剂的每日任务把它附在“内容巡检”issue 里。
"""
import argparse
import csv
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AXES = (("product", "产品"), ("segment", "分部"), ("geography", "地区"))
SMALL_REVENUE_MUSD = 50
FX = {"USD": 1, "EUR": 0.9, "GBP": 0.8, "CHF": 0.9, "DKK": 6.8, "CNY": 7.2, "HKD": 7.8, "JPY": 150}


def _csv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _json(p, default=None):
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _annual_revenue_musd(inc, ccy):
    """最近四个季度（或最近一年）的营收，折合百万美元；没有营收行返回 0。"""
    q = [r for r in inc if r.get("months") == "3" and r.get("revenue")]
    rows = q[-4:] if len(q) >= 4 else [r for r in inc if r.get("months") == "12" and r.get("revenue")][-1:]
    if not rows:
        return 0.0
    return sum(float(r["revenue"]) for r in rows) / FX.get(ccy or "USD", 1.0)


def cn_segment_status(root, cid):
    """港股、A 股：收入构成按现在的规则拆过几份报告、几份通过、几份报告里没找到拆分表、几份在排队。"""
    from ..adapters import cn_segments as SG
    st = {"tried": 0, "ok": 0, "none": 0, "queued": len(glob.glob(os.path.join(root, "state", cid, "llm", "segments-*.ask.json")))}
    for p in glob.glob(os.path.join(root, "state", cid, "reports", "*.json")):
        sg = (_json(p, {}) or {}).get("segments") or {}
        if not sg or not (sg.get("v") == SG.SEG_VERSION or (sg.get("status") == "ok" and (sg.get("v") or 0) >= SG.MIN_OK_VERSION)):
            continue
        st["tried"] += 1
        if sg.get("status") == "ok":
            st["ok"] += 1
        elif any("没找到收入拆分表" in x for x in sg.get("problems") or []):
            st["none"] += 1
    return st


def company_rows(root=ROOT):
    reg = _json(os.path.join(root, "companies", "registry.json"), {})
    cos = reg.get("companies", reg) if isinstance(reg, dict) else reg
    cat = _json(os.path.join(root, "catalyst", "dist", "site", "catalysts.json"), {}) or {}
    by_dash = {t.get("dash"): t for t in cat.get("tickers") or [] if t.get("dash")}
    rules = _json(os.path.join(root, "catalyst", "config", "inspect_rules.json"), {}) or {}
    needs_pipe = {c for p in (rules.get("profiles") or {}).values() if "pipe" in p.get("need", []) for c in p.get("cats", [])}
    upcoming = {}
    for e in cat.get("events") or []:
        if e.get("past") or e.get("cat") not in ("read", "reg"):      # 只算临床读出和审批（业绩发布日不算）
            continue
        for x in e.get("ex") or []:
            if x.get("k") == "own":
                upcoming[x["t"]] = upcoming.get(x["t"], 0) + 1
    out = []
    seen_t = set()
    for co in cos:
        cid = co["id"]
        d = os.path.join(root, "data", cid)
        meta = _json(os.path.join(d, "meta.json"), {}) or {}
        inc = _csv(os.path.join(d, "income.csv"))
        seg = _csv(os.path.join(d, "segments.csv"))
        t = by_dash.get(cid) or {}
        if t:
            seen_t.add(t["id"])
        pharma = bool(t) and (t.get("cat") or t.get("group")) in needs_pipe
        row = {"id": cid, "name": co.get("name_zh") or cid, "src": co.get("source") or "", "fin": meta.get("latest_period") or "",
               "ticker": t.get("id", ""), "pipe": sum((t.get("pipe") or {}).values()) + len(t.get("xa") or []) if pharma else None,
               "events": upcoming.get(t.get("id"), 0) if pharma else None}
        small = _annual_revenue_musd(inc, meta.get("currency")) < SMALL_REVENUE_MUSD
        cn = cn_segment_status(root, cid) if co.get("source") in ("hkex", "cninfo") else None
        for axis, _ in AXES:
            xs = [r for r in seg if r.get("axis") == axis]
            if xs:
                last = max(xs, key=lambda r: (r["period_end"], r.get("months") or ""))
                row[axis] = ("ok", "%s%s" % (last["fiscal_year"], last["fiscal_period"]))
            elif not inc:
                row[axis] = ("gap", "没有财报")
            elif small:
                row[axis] = ("na", "营收很少")
            elif cn is not None:
                if cn["queued"]:
                    row[axis] = ("gap", "排队等抄表 %d 份" % cn["queued"])
                elif cn["tried"] and cn["none"] == cn["tried"]:
                    row[axis] = ("na", "报告里没有拆分表（查过 %d 份）" % cn["tried"])
                elif cn["tried"]:
                    row[axis] = ("gap" if not cn["ok"] else "na", "没拆出这一方向（%d/%d 份报告有拆分）" % (cn["ok"], cn["tried"]))
                else:
                    row[axis] = ("gap", "还没拆")
            else:
                row[axis] = ("na" if any(r.get("axis") for r in seg) else "gap", "申报里没有" if seg else "申报里没有收入拆分")
        out.append(row)
    for t in cat.get("tickers") or []:            # 催化剂里有、看板里没有的公司
        if t["id"] in seen_t or t.get("dash"):
            continue
        pharma = (t.get("cat") or t.get("group")) in needs_pipe
        out.append({"id": "", "name": t.get("name") or t["id"], "src": "—", "fin": "", "ticker": t["id"],
                    "pipe": sum((t.get("pipe") or {}).values()) + len(t.get("xa") or []) if pharma else None,
                    "events": upcoming.get(t["id"], 0) if pharma else None,
                    **{a: ("gap", "看板里没有这家公司") for a, _ in AXES}})
    return out


def markdown(rows):
    n = len(rows)
    fin = sum(1 for r in rows if r["fin"])
    lines = ["## 覆盖情况（%d 家公司）" % n, "",
             "- 财报：%d 家有，%d 家没有" % (fin, n - fin)]
    for axis, zh in AXES:
        ok = sum(1 for r in rows if r[axis][0] == "ok")
        na = sum(1 for r in rows if r[axis][0] == "na")
        lines.append("- %s拆分：%d 家有；%d 家来源里没有（不算缺）；%d 家缺" % (zh, ok, na, n - ok - na))
    pipe = [r for r in rows if r["pipe"] is not None]
    lines.append("- 管线（药企 %d 家）：%d 家有；%d 家没有" % (len(pipe), sum(1 for r in pipe if r["pipe"]), sum(1 for r in pipe if not r["pipe"])))
    lines.append("- 接下来的临床读出 / 审批（药企）：%d 家有；%d 家没有" % (sum(1 for r in pipe if r["events"]), sum(1 for r in pipe if not r["events"])))
    q = sum(int(r[a][1].split("排队等抄表 ")[1].split(" ")[0]) for r in rows for a, _ in AXES[:1] if "排队等抄表" in r[a][1])
    if q:
        lines.append("- 排队等 GPT / Claude 抄表的报告：%d 份" % q)
    lines += ["", "说明：✓ 有（写最新一期）；— 来源里没有（原因）；✗ 缺（原因，要补）。", "",
              "| 公司 | 来源 | 财报 | 产品 | 分部 | 地区 | 管线 | 读出 / 审批 |", "|---|---|---|---|---|---|---|---|"]
    mark = {"ok": "✓ ", "na": "— ", "gap": "✗ "}
    order = {"cninfo": 0, "hkex": 1, "sec": 2}
    for r in sorted(rows, key=lambda r: (order.get(r["src"], 3), r["name"])):
        lines.append("| %s%s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["name"], " %s" % r["ticker"] if r["ticker"] else "", r["src"], r["fin"] or "✗ 没有",
            *[mark[r[a][0]] + r[a][1] for a, _ in AXES],
            "—" if r["pipe"] is None else (r["pipe"] or "✗ 0"), "—" if r["events"] is None else (r["events"] or "✗ 0")))
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="公司覆盖情况")
    ap.add_argument("--out", help="写到文件（默认打印）")
    ap.add_argument("--root", default=ROOT)
    a = ap.parse_args(argv)
    text = markdown(company_rows(a.root))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
