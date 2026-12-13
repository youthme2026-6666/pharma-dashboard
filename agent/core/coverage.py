"""覆盖情况：每家公司的财报、收入构成（产品 / 分部 / 地区）、管线、揭晓各有没有，没有的写原因。

    python -m agent.core.coverage [--out 文件]      # 写 Markdown（不访问网络）

    python -m agent.core.coverage --gaps-csv gaps.csv  # 另存值得回查原文的空值

仅按已入库数据判断进度。某维度缺失、低营收或检索未命中都无法证明原文未披露。
催化剂的每日任务把它附在“内容巡检”issue 里。
"""
import argparse
import csv
import glob
import json
import os
from decimal import Decimal, InvalidOperation

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AXES = (("product", "产品"), ("segment", "分部"), ("geography", "地区"))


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


def _companies(root):
    reg = _json(os.path.join(root, "companies", "registry.json"), {})
    return reg.get("companies", []) if isinstance(reg, dict) else reg


def _period(r):
    return "%s%s" % (r["fiscal_year"], r["fiscal_period"])


def _cadence(r):
    fp = r["fiscal_period"]
    return {"Q": "季", "H": "半年", "FY": "全年"}.get(fp.rstrip("1234"), fp)


def _present(r, field):
    value = r.get(field)
    return value is not None and str(value).strip() != ""


def _axis_status(xs, inc, cn):
    # 按已见过的报告频率分别比较；仅有年报拆分的公司不因下一年有季报就报缺。
    if xs:
        latest = max(xs, key=lambda r: (r["period_end"], float(r.get("months") or 0)))
        late = []
        for cadence in sorted({_cadence(r) for r in xs}):
            last = max((r for r in xs if _cadence(r) == cadence), key=lambda r: r["period_end"])
            due = max((r for r in inc if _cadence(r) == cadence), key=lambda r: r["period_end"], default=None)
            if due and due["period_end"] > last["period_end"]:
                late.append("%s → %s" % (_period(last), _period(due)))
        if not late:
            return "ok", _period(latest)
        return "stale", "、".join(late) + ("（排队中）" if cn and cn["queued"] else "")
    if cn and cn["queued"]:
        return "gap", "排队等抄表 %d 份" % cn["queued"]
    if not inc:
        return "gap", "无财报数据"
    if cn:
        if not cn["tried"]:
            return "gap", "未提取"
        if cn["none"] == cn["tried"]:
            return "review", "检索未命中（%d 份）" % cn["tried"]
        if not cn["ok"]:
            return "gap", "未通过核对"
    return "review", "未提取"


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
    cos = _companies(root)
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
        fin = (meta.get("latest_period") or _period(max(inc, key=lambda r: r["period_end"]))) if inc else ""
        row = {"id": cid, "name": co.get("name_zh") or cid, "src": co.get("source") or "", "fin": fin,
               "ticker": t.get("id", ""), "pipe": sum((t.get("pipe") or {}).values()) + len(t.get("xa") or []) if pharma else None,
               "events": upcoming.get(t.get("id"), 0) if pharma else None}
        cn = cn_segment_status(root, cid) if co.get("source") in ("hkex", "cninfo") else None
        row["queued"] = cn["queued"] if cn else 0
        for axis, _ in AXES:
            xs = [r for r in seg if r.get("axis") == axis and _present(r, "value")]
            row[axis] = _axis_status(xs, inc, cn)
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
             "- 财报　%d 家已入库，%d 家未入库" % (fin, n - fin)]
    for axis, zh in AXES:
        ok = sum(1 for r in rows if r[axis][0] == "ok")
        stale = sum(1 for r in rows if r[axis][0] == "stale")
        lines.append("- %s拆分　%d 家有，%d 家落后，%d 家未提取或待核" % (zh, ok, stale, n - ok - stale))
    pipe = [r for r in rows if r["pipe"] is not None]
    lines.append("- 管线（药企 %d 家）：%d 家有；%d 家没有" % (len(pipe), sum(1 for r in pipe if r["pipe"]), sum(1 for r in pipe if not r["pipe"])))
    lines.append("- 接下来的临床读出 / 审批（药企）：%d 家有；%d 家没有" % (sum(1 for r in pipe if r["events"]), sum(1 for r in pipe if not r["events"])))
    q = sum(r.get("queued", 0) for r in rows)
    if q:
        lines.append("- 排队等 GPT / Claude 抄表的报告：%d 份" % q)
    lines += ["", "✓ 已提取，↗ 需核对进度（已有期 → 同类最新财报期），? 待核原文，✗ 未提取。仅凭空值无法判断原文是否披露。", "",
              "| 公司 | 来源 | 财报 | 产品 | 分部 | 地区 | 管线 | 读出 / 审批 |", "|---|---|---|---|---|---|---|---|"]
    mark = {"ok": "✓ ", "review": "? ", "gap": "✗ ", "stale": "↗ "}
    order = {"cninfo": 0, "hkex": 1, "sec": 2}
    for r in sorted(rows, key=lambda r: (not r.get("queued"), order.get(r["src"], 3), r["name"])):
        lines.append("| %s%s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["name"], " %s" % r["ticker"] if r["ticker"] else "", r["src"], r["fin"] or "✗ 未入库",
            *[mark[r[a][0]] + r[a][1] for a, _ in AXES],
            "—" if r["pipe"] is None else (r["pipe"] or "✗ 0"), "—" if r["events"] is None else (r["events"] or "✗ 0")))
    return "\n".join(lines) + "\n"


CORE = {
    "income": ("revenue", "gross_profit", "rnd", "sga", "operating_income", "pretax_income", "income_tax",
               "net_income", "eps_diluted"),
    "balance": ("cash", "total_current_assets", "total_assets", "total_current_liabilities", "total_liabilities", "total_equity"),
    "cashflow": ("cfo", "capex"),
}
GAP_COLUMNS = ("priority", "company", "name", "statement", "period", "cadence", "recency", "period_end", "basis",
               "currency", "field", "reason", "source", "prior_period", "prior_source")


def _tax_gap(row):
    try:
        a, b = (Decimal(row.get(k) or "") for k in ("pretax_income", "net_income"))
    except InvalidOperation:
        return False
    return a.is_finite() and b.is_finite() and a != b


def financial_gaps(root=ROOT):
    """只读定位。P1 是表内线索，P2 是上年同一财期有值后中断，不据此推算或写入。"""
    gaps = []
    for co in _companies(root):
        for statement, fields in CORE.items():
            rows = _csv(os.path.join(root, "data", co["id"], statement + ".csv"))
            by_period = {(int(r["fiscal_year"]), r["fiscal_period"]): r for r in rows}
            latest = {}
            for r in rows:
                latest[_cadence(r)] = max(latest.get(_cadence(r), ""), r["period_end"])
            for (year, fp), row in by_period.items():
                prior = by_period.get((year - 1, fp), {})
                for field in fields:
                    if _present(row, field):
                        continue
                    if field == "income_tax" and _tax_gap(row):
                        priority, why = "P1", "税前利润与净利润不同，所得税为空，待核税项和终止经营口径"
                    elif field == "gross_profit" and _present(row, "revenue") and _present(row, "cost_of_sales"):
                        priority, why = "P1", "营收和营业成本有值，毛利为空，待核"
                    elif (_present(prior, field) and field != "income_tax"
                          and not (field == "eps_diluted" and row.get("basis") == "derived")):
                        priority, why = "P2", "上年同一财期有值，本期为空，待核披露或提取变化"
                    else:
                        continue
                    gaps.append(dict(priority=priority, company=co["id"], name=co.get("name_zh") or co["id"],
                                     statement=statement, period=_period(row), cadence=_cadence(row),
                                     recency="最新" if row["period_end"] == latest[_cadence(row)] else "历史",
                                     period_end=row["period_end"], basis=row.get("basis") or ("期末" if statement == "balance" else ""),
                                     currency=row.get("currency") or co.get("currency"), field=field, reason=why,
                                     source=row.get("source", ""), prior_period=_period(prior) if prior else "",
                                     prior_source=prior.get("source", "")))
    return sorted(gaps, key=lambda g: (g["priority"], g["recency"] != "最新", g["company"], g["period_end"], g["field"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description="公司覆盖情况")
    ap.add_argument("--out", help="写到文件（默认打印）")
    ap.add_argument("--gaps-csv", help="按公司、期间和字段导出待核空值，P1 有表内线索，P2 为上年同期有值")
    ap.add_argument("--root", default=ROOT)
    a = ap.parse_args(argv)
    if a.gaps_csv and a.out and os.path.realpath(a.gaps_csv) == os.path.realpath(a.out):
        ap.error("覆盖报告和明细需要不同文件名")
    text = markdown(company_rows(a.root))
    if a.gaps_csv:
        gaps = financial_gaps(a.root)
        with open(a.gaps_csv, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=GAP_COLUMNS)
            writer.writeheader()
            writer.writerows(gaps)
        count = sum(g["priority"] == "P1" for g in gaps)
        text += "\n财务字段待核共 %d 项，表内线索 %d 项，上年同期有值后中断 %d 项。\n" % (len(gaps), count, len(gaps) - count)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
