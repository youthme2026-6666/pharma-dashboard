"""临时诊断（不合并）：IQVIA、Illumina 哪些期间毛利对不上，对应期间申报里列了哪些营收/成本/毛利科目。"""
import datetime as dt, json, os, re, sys
sys.path.insert(0, ".")
from agent.adapters.base import Context, Result
from agent.adapters import sec as A
from agent.core import registry as RG
from agent.core.run import load_cfg

root = "."
ctx = Context(root, load_cfg(root), today=dt.date.today(), gpt=None, mode="auto")
sec = A.make_client(ctx)
reg = RG.load(root)
TAG = re.compile(r"^(Revenues?|RevenueFromContractWithCustomer\w*|CostOf\w*|GrossProfit|CostsAndExpenses|OperatingCostsAndExpenses)$")
for cid in ("iqv", "ilmn"):
    co = RG.get(reg, cid)
    res = Result(cid)
    rows = A.build(co, ctx, sec, res, write_state=False, force=True)
    print("=====", cid, "errors:", res.errors()[:3])
    inc = (rows or {}).get("income", [])
    bad = []
    for r in inc:
        try:
            rev, cos, gp = float(r["revenue"]), float(r["cost_of_sales"]), float(r["gross_profit"])
        except (TypeError, ValueError):
            continue
        if abs(rev - cos - gp) > max(2, abs(rev) * 0.002):
            bad.append(r)
            print("BAD", r["fiscal_year"], r["fiscal_period"], r["period_start"], r["period_end"], "rev", rev, "cos", cos, "gp", gp, "diff", round(rev - cos - gp, 1), r.get("source"))
    tick = sec.json("https://www.sec.gov/files/company_tickers.json")
    cik = [("%010d" % v["cik_str"]) for v in tick.values() if v["ticker"] == A.us_ticker(co)][0]
    facts = sec.json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % cik)
    want = {(r["period_start"], r["period_end"]) for r in bad}
    for tax, cs in facts["facts"].items():
        for name, c in cs.items():
            if not TAG.match(name):
                continue
            for f in c.get("units", {}).get("USD", []):
                if (f.get("start"), f["end"]) in want:
                    print("  FACT", f["start"], f["end"], name, f["val"] / 1e6, f["form"], f["accn"])
