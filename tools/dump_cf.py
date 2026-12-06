"""临时（不合并）：把外国发行人的 companyfacts 和申报清单存下来，供本地测试。"""
import gzip, json, os, sys, time, urllib.request
UA = os.environ.get("SEC_USER_AGENT") or "PharmaDashboard research@example.com"
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=90) as r:
        b = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            b = gzip.decompress(b)
    time.sleep(0.3)
    return b
os.makedirs("tools/cf", exist_ok=True)
tick = {v["ticker"]: v for v in json.loads(get("https://www.sec.gov/files/company_tickers.json")).values()}
for t in sys.argv[1:]:
    cik = "%010d" % tick[t]["cik_str"]
    for kind, url in (("facts", "https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % cik),
                      ("subs", "https://data.sec.gov/submissions/CIK%s.json" % cik)):
        with gzip.open("tools/cf/%s_%s.json.gz" % (t, kind), "wb") as f:
            f.write(get(url))
    print(t, cik)
