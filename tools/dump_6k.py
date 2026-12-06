"""临时（不合并）：存下几份业绩 6-K 申报的目录和文件，供本地写读法。"""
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
FILINGS = {"BNTX": ("1776985", ["0001776985-24-000040", "0001776985-24-000038"])}
os.makedirs("tools/k6", exist_ok=True)
for t, (cik, accs) in FILINGS.items():
    for acc in accs:
        folder = "https://www.sec.gov/Archives/edgar/data/%s/%s/" % (cik, acc.replace("-", ""))
        idx = json.loads(get(folder + "index.json"))
        items = [(it["name"], it.get("size")) for it in idx["directory"]["item"]]
        print(t, acc, items)
        for name, size in items:
            if name.lower().endswith((".htm", ".html", ".txt")) and not name.endswith("-index.htm") and int(size or 0) < 8_000_000:
                with gzip.open("tools/k6/%s_%s_%s.gz" % (t, acc, name), "wb") as f:
                    f.write(get(folder + name))
