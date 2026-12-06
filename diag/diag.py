"""临时诊断（不合并）：打印 7 家公司相关的 XBRL 事实。"""
import json, re, sys
sys.path.insert(0, ".")
from agent.pipeline.sec import SEC

sec = SEC(cache_dir="agent/.cache/sec")
tick = sec.json("https://www.sec.gov/files/company_tickers.json", ttl=0)
cik = {v["ticker"]: "%010d" % v["cik_str"] for v in tick.values()}
BAL = re.compile(r"(Equity|Liabilit|Temporary|Redeemable|Minority|Noncontrolling|^Assets$|Mezzanine|Preferred)", re.I)
INC = re.compile(r"(Revenue|CostOf|GrossProfit|CostsAndExpenses|OperatingIncomeLoss$)", re.I)
for t, ends, mode in [("GEHC", ["2022-12-31", "2025-12-31"], "bal"), ("CRL", ["2021-03-27", "2025-12-27"], "bal"),
                      ("RARE", ["2024-09-30", "2025-12-31"], "bal"), ("RXRX", ["2021-03-31"], "bal"), ("TEM", ["2023-12-31"], "bal"),
                      ("IQV", ["2025-09-30"], "inc"), ("ILMN", ["2025-09-28", "2025-09-30", "2024-09-29"], "inc")]:
    facts = sec.json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % cik[t])
    print("=====", t, cik[t])
    for tax, concepts in facts["facts"].items():
        for name, c in concepts.items():
            if not (BAL if mode == "bal" else INC).search(name):
                continue
            for unit, fs in c.get("units", {}).items():
                if unit != "USD":
                    continue
                for f in fs:
                    if f["end"] in ends and (mode == "bal" and "start" not in f or mode == "inc" and "start" in f):
                        print("  %s:%s end=%s start=%s val=%s form=%s accn=%s fp=%s" % (tax, name, f["end"], f.get("start"), f["val"], f["form"], f["accn"], f.get("fp")))
