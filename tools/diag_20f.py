"""临时诊断（不合并）：外国发行人在 SEC 的申报和 XBRL 情况。"""
import collections, json, os, sys, time, urllib.request, gzip
UA = os.environ.get("SEC_USER_AGENT") or "PharmaDashboard research@example.com"
def get(url):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                time.sleep(0.2)
                return b
        except Exception as e:
            err = e; time.sleep(2)
    raise err
tick = {v["ticker"]: v for v in json.loads(get("https://www.sec.gov/files/company_tickers.json")).values()}
KEY = ["Revenue", "RevenueFromContractsWithCustomers", "Revenues", "ProfitLoss", "ProfitLossBeforeTax", "ProfitLossAttributableToOwnersOfParent",
       "Assets", "Equity", "Liabilities", "CashFlowsFromUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivities",
       "CostOfSales", "ResearchAndDevelopmentExpense", "GrossProfit", "ProfitLossFromOperatingActivities", "OperatingIncomeLoss",
       "DilutedEarningsLossPerShare", "IncomeTaxExpenseContinuingOperations"]
for t in sys.argv[1:]:
    v = tick.get(t)
    print("=" * 30, t, v and v["title"])
    if not v:
        continue
    cik = "%010d" % v["cik_str"]
    sub = json.loads(get("https://data.sec.gov/submissions/CIK%s.json" % cik))
    rec = sub["filings"]["recent"]
    rows = list(zip(rec["form"], rec["filingDate"], rec["accessionNumber"], rec["primaryDocument"], rec["primaryDocDescription"], rec.get("isXBRL", [0]*len(rec["form"])), rec.get("reportDate", [""]*len(rec["form"]))))
    rows = [r for r in rows if r[1] >= "2023-01-01"]
    print("cik", cik, "fye", sub.get("fiscalYearEnd"), "forms", dict(collections.Counter(r[0] for r in rows)))
    for r in rows:
        if r[0] in ("20-F", "10-K", "10-Q", "40-F") or (r[0] == "6-K" and r[5]):
            print("  ", r[0], r[1], r[2], r[3], "|", r[4][:60], "| xbrl", r[5], "| rep", r[6])
    # 6-K 描述里像业绩的
    kw = ("result", "quarter", "half", "interim", "q1", "q2", "q3", "q4", "h1", "financial", "report", "annual")
    six = [r for r in rows if r[0] == "6-K"]
    print("  6-K total", len(six))
    for r in six[:400]:
        d = (r[4] + " " + r[3]).lower()
        if any(k in d for k in kw):
            print("   6K", r[1], r[2], r[3], "|", r[4][:80])
    try:
        cf = json.loads(get("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % cik))
    except Exception as e:
        print("  companyfacts error", e); continue
    for tax, facts in cf.get("facts", {}).items():
        forms = collections.Counter(u.get("form") for c in facts.values() for us in c.get("units", {}).values() for u in us)
        print("  taxonomy", tax, "concepts", len(facts), "forms", dict(forms))
        for k in KEY:
            if k in facts:
                pts = []
                for unit, us in facts[k]["units"].items():
                    for u in us:
                        if u.get("end", "") >= "2022-01-01":
                            pts.append((u.get("start", ""), u["end"], u.get("form"), u.get("fp"), unit, u["val"]))
                pts = sorted(set(pts))
                print("   ", k, len(pts), pts[-6:])
